"""Portable live dashboard for COMSOL MPh/Java background solves.

The important data source is COMSOL's headless-safe Java API overload:

    ModelUtil.showProgress(<file name>)

It writes the same solver tables that COMSOL shows interactively, including
transient time, BDF step size, Res/Jac/Sol counters, Tfail/NLfail, and
segregated-group linear residuals.  This module parses that file without
calling the COMSOL Java API from its monitor thread.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import os
import re
import runpy
import sys
import threading
import time
from pathlib import Path
from typing import Any

import psutil


def replace_with_retry(temporary: Path, destination: Path) -> None:
    """Atomically publish an artifact despite short-lived Windows reader locks."""
    for attempt in range(20):
        try:
            temporary.replace(destination)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(min(0.5, 0.05 * (attempt + 1)))


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(
        f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    )
    temporary.write_text(text, encoding="utf-8")
    replace_with_retry(temporary, path)


def file_state(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": None, "exists": False, "size_bytes": 0}
    if not path.exists():
        return {"path": str(path), "exists": False, "size_bytes": 0}
    stat = path.stat()
    return {
        "path": str(path),
        "exists": True,
        "size_bytes": stat.st_size,
        "modified_at": time.strftime(
            "%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime)
        ),
        "age_s": round(max(0.0, time.time() - stat.st_mtime), 1),
    }


def read_log_lines(path: Path) -> list[str]:
    """Read log file with automatic UTF-8 / GBK / CP936 encoding detection."""
    if not path.exists():
        return []
    try:
        raw = path.read_bytes()
    except OSError:
        return []
    for enc in ("utf-8", "gbk", "cp936", "latin-1"):
        try:
            return raw.decode(enc).splitlines()
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace").splitlines()


def tail_text(path: Path, line_count: int = 100) -> str:
    if not path.exists():
        return "COMSOL progress file is not available yet."
    try:
        lines = read_log_lines(path)
        return "\n".join(lines[-line_count:])
    except Exception as error:
        return f"Could not read COMSOL progress file: {error!r}"


def parse_solver_progress(path: Path) -> dict[str, Any]:
    """Parse COMSOL 6.x English or Chinese progress output.

    The parser deliberately distinguishes the outer transient table from
    inner nonlinear iteration tables.  Their numeric rows look similar, and
    mixing them produces a believable but incorrect physical time.
    """
    result: dict[str, Any] = {
        "progress_percent": None,
        "activity": None,
        "solver_section": None,
        "step_number": None,
        "simulation_time_s": None,
        "step_size_s": None,
        "bdf_order": None,
        "time_step_failures": None,
        "nonlinear_failures": None,
        "residual_evaluations": None,
        "jacobian_evaluations": None,
        "linear_solves": None,
        "linear_iterations": None,
        "iteration": None,
        "solution_estimate": None,
        "residual_estimate": None,
        "damping": None,
        "linear_error": None,
        "linear_residual": None,
        "time_table_header": None,
        "time_table_row": None,
        "iteration_table_header": None,
        "iteration_table_row": None,
        "segregated_groups": {},
    }
    if not path.exists():
        return result
    lines = read_log_lines(path)
    if not lines:
        return result

    iteration_header: list[str] | None = None
    for raw_line in lines:
        line = raw_line.strip()

        section = re.match(r"^<----\s*(.*?)\s*-{3,}$", line)
        if section:
            result["solver_section"] = section.group(1).strip()

        progress = re.search(
            r"(?:当前进度|Current progress)\s*:\s*(\d+)\s*%\s*-?\s*(.*)",
            line,
            flags=re.IGNORECASE,
        )
        if progress:
            result["progress_percent"] = int(progress.group(1))
            activity = progress.group(2).strip()
            if activity:
                result["activity"] = activity

        tokens = line.split()
        if "Step" in tokens and "Time" in tokens and "Stepsize" in tokens:
            result["time_table_header"] = line
            continue

        # Header-aware token parsing (handles arbitrary direct/iterative column sets)
        if result.get("time_table_header") and tokens and tokens[0].isdigit() and len(tokens) >= 3:
            h_tokens = result["time_table_header"].split()
            if len(tokens) == len(h_tokens):
                row_dict = dict(zip(h_tokens, tokens))
                def _v(k: str) -> str | None:
                    val = row_dict.get(k)
                    return None if val in (None, "-", "") else val
                try:
                    result["time_table_row"] = line
                    result["step_number"] = int(row_dict["Step"])
                    result["simulation_time_s"] = float(row_dict["Time"])
                    result["step_size_s"] = float(row_dict["Stepsize"]) if _v("Stepsize") else None
                    if _v("Res"): result["residual_evaluations"] = int(float(_v("Res")))
                    if _v("Jac"): result["jacobian_evaluations"] = int(_v("Jac"))
                    if _v("Sol"): result["linear_solves"] = int(_v("Sol"))
                    if _v("Order"): result["bdf_order"] = int(_v("Order"))
                    if _v("Tfail"): result["time_step_failures"] = int(_v("Tfail"))
                    if _v("NLfail"): result["nonlinear_failures"] = int(_v("NLfail"))
                    if _v("LinIt"): result["linear_iterations"] = int(_v("LinIt"))
                    if _v("LinErr"): result["linear_error"] = float(_v("LinErr"))
                    if _v("LinRes"): result["linear_residual"] = float(_v("LinRes"))
                    continue
                except (ValueError, TypeError):
                    pass

        # Outer transient rows regex fallback
        time_row = re.match(
            r"^(\d+)\s+([+\-0-9.eE]+)\s+([+\-0-9.eE]+|-)\s+"
            r"(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)"
            r"(?:\s+(\d+|-)\s+([+\-0-9.eE]+|-)\s+([+\-0-9.eE]+|-))?$",
            line,
        )
        if time_row:
            values = time_row.groups()
            result.update(
                {
                    "time_table_row": line,
                    "step_number": int(values[0]),
                    "simulation_time_s": float(values[1]),
                    "step_size_s": (
                        None if values[2] == "-" else float(values[2])
                    ),
                    "residual_evaluations": int(values[3]),
                    "jacobian_evaluations": int(values[4]),
                    "linear_solves": int(values[5]),
                    "bdf_order": int(values[6]),
                    "time_step_failures": int(values[7]),
                    "nonlinear_failures": int(values[8]),
                }
            )
            if values[9] not in (None, "-"):
                result["linear_iterations"] = int(values[9])
            if values[10] not in (None, "-"):
                result["linear_error"] = float(values[10])
            if values[11] not in (None, "-"):
                result["linear_residual"] = float(values[11])
            continue

        group_row = re.match(
            r"^Group\s+#(\d+):\s+(\d+)\s+(\d+)\s+(\d+)\s+"
            r"(?:(\d+|-)\s+)?([+\-0-9.eE]+|-)\s+([+\-0-9.eE]+|-)$",
            line,
            flags=re.IGNORECASE,
        )
        if group_row:
            group, res, jac, sol, liniter, linerr, linres = group_row.groups()
            result["segregated_groups"][group] = {
                "residual_evaluations": int(res),
                "jacobian_evaluations": int(jac),
                "linear_solves": int(sol),
                "linear_iterations": None if liniter in (None, "-") else int(liniter),
                "linear_error": None if linerr == "-" else float(linerr),
                "linear_residual": None if linres == "-" else float(linres),
            }
            continue

        if "Iter" in tokens and "Stepsize" in tokens:
            iteration_header = tokens
            result["iteration_table_header"] = line
            continue
        if not iteration_header or not tokens:
            continue
        try:
            float(tokens[0])
        except ValueError:
            continue
        if len(tokens) < len(iteration_header):
            continue
        row = dict(zip(iteration_header, tokens))
        result["iteration_table_row"] = line

        def numeric(name: str) -> float | None:
            value = row.get(name)
            if value in (None, "-", ""):
                return None
            try:
                return float(value)
            except ValueError:
                return None

        iteration = numeric("Iter")
        result["iteration"] = int(iteration) if iteration is not None else None
        result["solution_estimate"] = numeric("SolEst")
        result["residual_estimate"] = numeric("ResEst")
        result["damping"] = numeric("Damping")
        if result["linear_error"] is None:
            result["linear_error"] = numeric("LinErr")
        if result["linear_residual"] is None:
            result["linear_residual"] = numeric("LinRes")
    return result


def parse_solver_history_series(path: Path) -> dict[str, Any]:
    """Parse COMSOL progress file to retrieve full time series of steps and residuals."""
    history: dict[str, Any] = {
        "step_number": [],
        "simulation_time_s": [],
        "step_size_s": [],
        "bdf_order": [],
        "time_step_failures": [],
        "nonlinear_failures": [],
        "linear_error": [],
        "linear_residual": [],
        "linear_iterations": [],
        "segregated_groups": {},
        "iterations": {
            "iter": [],
            "sol_est": [],
            "res_est": [],
            "damping": [],
            "linerr": [],
            "linres": [],
        },
    }
    if not path.exists():
        return history
    lines = read_log_lines(path)
    if not lines:
        return history

    current_step = None
    current_time = None
    time_header_tokens = None
    iteration_header = None

    for raw_line in lines:
        line = raw_line.strip()
        tokens = line.split()

        if "Step" in tokens and "Time" in tokens and "Stepsize" in tokens:
            time_header_tokens = tokens
            continue

        matched_time = False
        if time_header_tokens and tokens and tokens[0].isdigit() and len(tokens) >= 3:
            if len(tokens) == len(time_header_tokens):
                row_dict = dict(zip(time_header_tokens, tokens))
                def _gv(k: str) -> str | None:
                    val = row_dict.get(k)
                    return None if val in (None, "-", "") else val
                try:
                    step_num = int(row_dict["Step"])
                    sim_time = float(row_dict["Time"])
                    step_sz = float(row_dict["Stepsize"]) if _gv("Stepsize") else None
                    bdf_ord = int(row_dict["Order"]) if _gv("Order") else 1
                    tfail = int(row_dict["Tfail"]) if _gv("Tfail") else 0
                    nlfail = int(row_dict["NLfail"]) if _gv("NLfail") else 0
                    liniter = int(row_dict["LinIt"]) if _gv("LinIt") else None
                    linerr = float(row_dict["LinErr"]) if _gv("LinErr") else None
                    linres = float(row_dict["LinRes"]) if _gv("LinRes") else None

                    current_step = step_num
                    current_time = sim_time
                    history["step_number"].append(step_num)
                    history["simulation_time_s"].append(sim_time)
                    history["step_size_s"].append(step_sz)
                    history["bdf_order"].append(bdf_ord)
                    history["time_step_failures"].append(tfail)
                    history["nonlinear_failures"].append(nlfail)
                    history["linear_error"].append(linerr)
                    history["linear_residual"].append(linres)
                    history["linear_iterations"].append(liniter)
                    matched_time = True
                except (ValueError, TypeError):
                    pass

        if matched_time:
            continue

        time_row = re.match(
            r"^(\d+)\s+([+\-0-9.eE]+)\s+([+\-0-9.eE]+|-)\s+"
            r"(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)"
            r"(?:\s+(\d+|-)\s+([+\-0-9.eE]+|-)\s+([+\-0-9.eE]+|-))?$",
            line,
        )
        if time_row:
            values = time_row.groups()
            step_num = int(values[0])
            sim_time = float(values[1])
            step_sz = None if values[2] == "-" else float(values[2])
            bdf_ord = int(values[6])
            tfail = int(values[7])
            nlfail = int(values[8])
            liniter = int(values[9]) if values[9] not in (None, "-") else None
            linerr = float(values[10]) if values[10] not in (None, "-") else None
            linres = float(values[11]) if values[11] not in (None, "-") else None

            current_step = step_num
            current_time = sim_time

            history["step_number"].append(step_num)
            history["simulation_time_s"].append(sim_time)
            history["step_size_s"].append(step_sz)
            history["bdf_order"].append(bdf_ord)
            history["time_step_failures"].append(tfail)
            history["nonlinear_failures"].append(nlfail)
            history["linear_error"].append(linerr)
            history["linear_residual"].append(linres)
            history["linear_iterations"].append(liniter)
            continue

        group_row = re.match(
            r"^Group\s+#(\d+):\s+(\d+)\s+(\d+)\s+(\d+)\s+"
            r"(?:(\d+|-)\s+)?([+\-0-9.eE]+|-)\s+([+\-0-9.eE]+|-)$",
            line,
            flags=re.IGNORECASE,
        )
        if group_row:
            group, res, jac, sol, liniter, linerr, linres = group_row.groups()
            if group not in history["segregated_groups"]:
                history["segregated_groups"][group] = {
                    "sample": [],
                    "step": [],
                    "time": [],
                    "linerr": [],
                    "linres": [],
                }
            gdata = history["segregated_groups"][group]
            gdata["sample"].append(len(gdata["sample"]) + 1)
            gdata["step"].append(current_step)
            gdata["time"].append(current_time)
            gdata["linerr"].append(None if linerr == "-" else float(linerr))
            gdata["linres"].append(None if linres == "-" else float(linres))
            continue

        tokens = line.split()
        if "Iter" in tokens and "Stepsize" in tokens:
            iteration_header = tokens
            continue
        if iteration_header and tokens:
            try:
                float(tokens[0])
            except ValueError:
                continue
            if len(tokens) >= len(iteration_header):
                row = dict(zip(iteration_header, tokens))

                def num(k: str) -> float | None:
                    v = row.get(k)
                    if v in (None, "-", ""):
                        return None
                    try:
                        return float(v)
                    except ValueError:
                        return None

                it_num = num("Iter")
                if it_num is not None:
                    history["iterations"]["iter"].append(int(it_num))
                    history["iterations"]["sol_est"].append(num("SolEst"))
                    history["iterations"]["res_est"].append(num("ResEst"))
                    history["iterations"]["damping"].append(num("Damping"))
                    history["iterations"]["linerr"].append(num("LinErr"))
                    history["iterations"]["linres"].append(num("LinRes"))
    return history


def render_residual_plots(
    history: dict[str, Any], output_dir: Path
) -> dict[str, str]:
    """Generate live PNG plots for COMSOL residual convergence and physical step size."""
    import logging
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    # Some Windows CJK font configurations lack U+2212 in the mathtext fallback.
    # The plotted scientific notation remains correct; suppress only that noisy
    # internal font warning so it cannot flood a long-running solver log.
    logging.getLogger("matplotlib.mathtext").setLevel(logging.ERROR)

    output_dir.mkdir(parents=True, exist_ok=True)
    res_plot_path = output_dir / "residual_plot.png"
    step_plot_path = output_dir / "step_size_plot.png"

    plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "DejaVu Sans", "Arial"]
    plt.rcParams["axes.unicode_minus"] = False

    # 1. Residual / Convergence Plot
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=120)
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#1e293b")
    ax.tick_params(colors="#94a3b8")
    for spine in ax.spines.values():
        spine.set_color("#334155")
    ax.grid(True, which="both", linestyle="--", linewidth=0.5, color="#334155", alpha=0.7)

    has_curves = False
    colors = ["#38bdf8", "#4ade80", "#fbbf24", "#f87171", "#a78bfa", "#f472b6"]

    seg_groups = history.get("segregated_groups", {})
    if seg_groups:
        idx = 0
        for group, gdata in sorted(seg_groups.items(), key=lambda item: item[0]):
            residual_points = [
                (sample, value)
                for sample, value in zip(gdata["sample"], gdata["linres"])
                if value is not None and value > 0
            ]
            error_points = [
                (sample, value)
                for sample, value in zip(gdata["sample"], gdata["linerr"])
                if value is not None and value > 0
            ]
            c = colors[idx % len(colors)]
            if residual_points:
                x_values, y_values = zip(*residual_points)
                ax.plot(x_values, y_values, label=f"Group #{group} LinRes", color=c, linewidth=1.8, marker="o", markersize=3)
                has_curves = True
            if error_points:
                x_values, y_values = zip(*error_points)
                ax.plot(x_values, y_values, label=f"Group #{group} LinErr", color=c, linestyle="--", linewidth=1.2, alpha=0.8)
                has_curves = True
            idx += 1

    if not seg_groups:
        steps = history.get("step_number", [])
        transient_points = [
            (step, value)
            for step, value in zip(steps, history.get("linear_residual", []))
            if step is not None and value is not None and value > 0
        ]
        if transient_points:
            x_values, y_values = zip(*transient_points)
            ax.plot(x_values, y_values, label="Linear Residual (LinRes)", color="#38bdf8", linewidth=1.8, marker="o", markersize=3)
            has_curves = True
        transient_error_points = [
            (step, value)
            for step, value in zip(steps, history.get("linear_error", []))
            if step is not None and value is not None and value > 0
        ]
        if transient_error_points:
            x_values, y_values = zip(*transient_error_points)
            ax.plot(x_values, y_values, label="Linear Error (LinErr)", color="#f97316", linewidth=1.6, marker="o", markersize=3)
            has_curves = True

    res_est = [
        value
        for value in history.get("iterations", {}).get("res_est", [])
        if value is not None and value > 0
    ]
    if res_est:
        it_x = list(range(1, len(res_est) + 1))
        ax.plot(it_x, res_est, label="Iteration ResEst", color="#fbbf24", linewidth=1.5, linestyle="-.")
        has_curves = True

    if has_curves:
        ax.set_yscale("log")
        ax.set_xlim(left=0)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.0e}"))
        ax.set_title("COMSOL 求解器残差与误差收敛曲线", color="#f8fafc", fontsize=13, pad=12, fontweight="bold")
        ax.set_xlabel("残差采样 / 迭代序号 (Residual sample / Iteration)", color="#cbd5e1", fontsize=10)
        ax.set_ylabel("残差 / 相对误差 (Residual / Error)", color="#cbd5e1", fontsize=10)
        ax.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f1f5f9", fontsize=9, loc="upper right")
    else:
        ax.text(0.5, 0.5, "等待 COMSOL 求解器收敛残差数据...\n(Waiting for solver residual data)",
                ha="center", va="center", color="#94a3b8", fontsize=12, transform=ax.transAxes)
        ax.set_title("COMSOL 求解器残差收敛曲线", color="#f8fafc", fontsize=13, pad=12)

    fig.tight_layout()
    tmp_res = res_plot_path.with_name(
        f".{res_plot_path.stem}.{os.getpid()}.{threading.get_ident()}.tmp.png"
    )
    fig.savefig(tmp_res, format="png", facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)
    replace_with_retry(tmp_res, res_plot_path)

    # 2. Step Size & Physical Time Plot
    fig, ax1 = plt.subplots(figsize=(8, 4.5), dpi=120)
    fig.patch.set_facecolor("#0f172a")
    ax1.set_facecolor("#1e293b")
    ax1.tick_params(colors="#94a3b8")
    for spine in ax1.spines.values():
        spine.set_color("#334155")
    ax1.grid(True, which="both", linestyle="--", linewidth=0.5, color="#334155", alpha=0.7)

    times = history.get("simulation_time_s", [])
    step_sizes = history.get("step_size_s", [])
    nlfails = history.get("nonlinear_failures", [])

    valid_pts = [(t, s) for t, s in zip(times, step_sizes) if t is not None and s is not None and s > 0]
    if valid_pts:
        x_t, y_s = zip(*valid_pts)
        ax1.plot(x_t, y_s, label="BDF 物理步长 Δt (s)", color="#22d3ee", linewidth=1.8, marker="s", markersize=3)
        ax1.set_yscale("log")
        ax1.set_xlim(left=0)
        ax1.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.0e}"))
        ax1.set_xlabel("瞬态物理时间 t (s)", color="#cbd5e1", fontsize=10)
        ax1.set_ylabel("时间步长 Δt (s)", color="#22d3ee", fontsize=10)

        if any(nl is not None and nl > 0 for nl in nlfails):
            ax2 = ax1.twinx()
            ax2.tick_params(colors="#f87171")
            valid_nl = [(t, nl) for t, nl in zip(times, nlfails) if t is not None and nl is not None]
            if valid_nl:
                nx_t, ny_nl = zip(*valid_nl)
                ax2.plot(nx_t, ny_nl, label="非线性收敛失败 (NLfail)", color="#f87171", linewidth=1.2, linestyle="--")
                ax2.set_ylabel("失败次数 (NLfail)", color="#f87171", fontsize=10)
                for spine in ax2.spines.values():
                    spine.set_color("#334155")

        ax1.set_title("瞬态物理时间与 BDF 步长演进曲线", color="#f8fafc", fontsize=13, pad=12, fontweight="bold")
        lines1, labels1 = ax1.get_legend_handles_labels()
        ax1.legend(lines1, labels1, facecolor="#1e293b", edgecolor="#334155", labelcolor="#f1f5f9", fontsize=9, loc="upper right")
    else:
        ax1.text(0.5, 0.5, "等待 COMSOL 瞬态时间步数据...\n(Waiting for simulation time step data)",
                 ha="center", va="center", color="#94a3b8", fontsize=12, transform=ax1.transAxes)
        ax1.set_title("瞬态物理时间与 BDF 步长演进曲线", color="#f8fafc", fontsize=13, pad=12)

    fig.tight_layout()
    tmp_step = step_plot_path.with_name(
        f".{step_plot_path.stem}.{os.getpid()}.{threading.get_ident()}.tmp.png"
    )
    fig.savefig(tmp_step, format="png", facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)
    replace_with_retry(tmp_step, step_plot_path)


    return {
        "residual_plot": str(res_plot_path),
        "step_size_plot": str(step_plot_path),
    }


def enable_comsol_progress(progress_file: Path) -> None:

    """Enable headless-safe native COMSOL progress output.

    Call only after ``mph.Client(...)`` has started the JVM.  Do not replace
    the string argument with ``True``: the boolean overload requests a Swing
    progress window and can fail in headless mode.
    """
    progress_file = progress_file.resolve()
    progress_file.parent.mkdir(parents=True, exist_ok=True)
    from com.comsol.model.util import ModelUtil

    ModelUtil.showProgress(str(progress_file))


def configure_time_solver(time_solver: Any) -> dict[str, str]:
    """Keep the time-solver log in the model without assuming se1.log exists."""
    settings: dict[str, str] = {}
    try:
        time_solver.set("keeplog", "on")
        settings["keeplog"] = str(time_solver.getString("keeplog"))
    except Exception as error:  # COMSOL exposes Java exception types.
        settings["keeplog_error"] = repr(error)
    settings["segregated_log"] = (
        "Read from ModelUtil.showProgress(String). Do not set se1.log unless "
        "'log' is present in se1.properties()."
    )
    return settings


def process_snapshot(pid: int) -> dict[str, Any]:
    try:
        root = psutil.Process(pid)
        processes = [root, *root.children(recursive=True)]
    except (psutil.Error, OSError):
        return {"alive": False, "count": 0, "rss_gb": 0.0, "processes": []}
    rows = []
    rss_bytes = 0
    for process in processes:
        try:
            rss = process.memory_info().rss
            rss_bytes += rss
            rows.append(
                {
                    "pid": process.pid,
                    "name": process.name(),
                    "rss_gb": round(rss / 1024**3, 3),
                    "cpu_percent": round(process.cpu_percent(interval=None), 1),
                }
            )
        except (psutil.Error, OSError):
            continue
    try:
        alive = root.is_running()
    except (psutil.Error, OSError):
        alive = False
    return {
        "alive": alive,
        "count": len(rows),
        "rss_gb": round(rss_bytes / 1024**3, 3),
        "processes": rows,
    }


def shown(value: Any, suffix: str = "") -> str:
    if value is None:
        return "--"
    if isinstance(value, float):
        return f"{value:g}{suffix}"
    return f"{value}{suffix}"


def render_dashboard(snapshot: dict[str, Any], destination: Path) -> None:
    solver = snapshot["solver_progress"]
    system = snapshot["system"]
    process_tree = snapshot["process_tree"]
    health = html.escape(snapshot["health"])
    color = "#16a34a"
    if "LOW_MEMORY" in health or "STALE" in health:
        color = "#d97706"
    if any(word in health for word in ("CRITICAL", "FAILED", "EXITED")):
        color = "#dc2626"
    process_rows = "".join(
        "<tr>"
        f"<td>{row['pid']}</td><td>{html.escape(row['name'])}</td>"
        f"<td>{row['rss_gb']:.3f}</td><td>{row['cpu_percent']:.1f}</td>"
        "</tr>"
        for row in process_tree["processes"]
    )
    group_rows = "".join(
        "<tr>"
        f"<td>Group #{html.escape(group)}</td>"
        f"<td>{values['residual_evaluations']}</td>"
        f"<td>{values['jacobian_evaluations']}</td>"
        f"<td>{values['linear_solves']}</td>"
        f"<td>{shown(values.get('linear_iterations'))}</td>"
        f"<td>{shown(values['linear_error'])}</td>"
        f"<td>{shown(values['linear_residual'])}</td>"
        "</tr>"
        for group, values in solver["segregated_groups"].items()
    )
    artifact_rows = "".join(
        "<tr>"
        f"<td>{html.escape(name)}</td>"
        f"<td>{html.escape(str(info.get('exists', False)))}</td>"
        f"<td>{info.get('size_bytes', 0):,}</td>"
        f"<td>{html.escape(str(info.get('age_s', '--')))}</td>"
        f"<td class='path'>{html.escape(str(info.get('path')))}</td>"
        "</tr>"
        for name, info in snapshot["artifacts"].items()
    )
    raw_tail = html.escape(snapshot["progress_tail"])
    message = html.escape(str(snapshot.get("message") or ""))
    progress_age = snapshot["artifacts"]["comsol_progress"].get("age_s")
    now_ts = int(time.time())
    document = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="{snapshot['refresh_s']}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(snapshot['title'])}</title>
<style>
body{{font-family:Segoe UI,sans-serif;margin:0;background:#f3f4f6;color:#111827}}
main{{max-width:1240px;margin:1.4rem auto;padding:0 1.1rem}}h1{{margin-bottom:.25rem}}
.muted{{color:#6b7280}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:18px 0}}
.card{{background:#fff;border-radius:10px;padding:15px;box-shadow:0 1px 4px #0002}}
.value{{font-size:25px;font-weight:700;margin-top:7px}}.health{{color:{color}}}
table{{width:100%;border-collapse:collapse;background:#fff;margin-bottom:18px}}
th,td{{border-bottom:1px solid #e5e7eb;padding:9px;text-align:left}}th{{background:#e5e7eb}}
.path{{font-family:Consolas,monospace;font-size:12px;word-break:break-all}}
pre{{background:#111827;color:#d1fae5;padding:14px;border-radius:8px;overflow:auto;max-height:500px}}
figure{{margin:0}}figcaption{{color:#475569;font-size:.9rem;margin-top:.5rem}}
</style></head><body><main>
<h1>{html.escape(snapshot['title'])}</h1>
<div class="muted">刷新：{html.escape(snapshot['timestamp'])}；每 {snapshot['refresh_s']} 秒自动刷新</div>
<div class="grid">
<div class="card"><div>健康状态</div><div class="value health" aria-live="polite" aria-atomic="true">{health}</div></div>
<div class="card"><div>COMSOL 进度</div><div class="value">{shown(solver['progress_percent'],'%')}</div></div>
<div class="card"><div>物理时间</div><div class="value">{shown(solver['simulation_time_s'],' s')}</div></div>
<div class="card"><div>BDF 步长</div><div class="value">{shown(solver['step_size_s'],' s')}</div></div>
<div class="card"><div>Step / Order</div><div class="value">{shown(solver['step_number'])} / {shown(solver['bdf_order'])}</div></div>
<div class="card"><div>Tfail / NLfail</div><div class="value">{shown(solver['time_step_failures'])} / {shown(solver['nonlinear_failures'])}</div></div>
<div class="card"><div>Res / Jac / Sol</div><div class="value">{shown(solver['residual_evaluations'])} / {shown(solver['jacobian_evaluations'])} / {shown(solver['linear_solves'])}</div></div>
<div class="card"><div>系统 CPU</div><div class="value">{system.get('cpu_percent', 0.0):.1f}%</div></div>
<div class="card"><div>可用内存</div><div class="value">{system['memory_available_gb']:.2f} GB</div></div>
<div class="card"><div>进程树内存</div><div class="value">{process_tree['rss_gb']:.2f} GB</div></div>
<div class="card"><div>运行时长</div><div class="value">{snapshot.get('elapsed_s', 0.0)/60:.1f} min</div></div>
<div class="card"><div>原生日志距今</div><div class="value">{shown(progress_age,' s')}</div></div>
</div>
{f'<div class="card"><b>状态消息：</b>{message}</div>' if message else ''}
<div class="card"><b>求解器：</b>{html.escape(str(solver['solver_section'] or '--'))}<br>
<b>活动：</b>{html.escape(str(solver['activity'] or '--'))}<br>
<b>时间步行：</b><span class="path">{html.escape(str(solver['time_table_row'] or '--'))}</span><br>
<b>组内迭代：</b><span class="path">{html.escape(str(solver['iteration_table_row'] or '--'))}</span></div>
<h2>残差与收敛动态可视化曲线</h2>
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(450px,1fr));gap:14px;margin-bottom:18px;">
<figure class="card" style="padding:10px;"><img src="residual_plot.png?t={now_ts}" alt="各分离组线性残差、线性误差和非线性残差估计的对数收敛曲线" style="width:100%;height:auto;border-radius:6px;display:block;"><figcaption>稳态和瞬态阶段的分组残差/误差；纵轴为对数尺度。</figcaption></figure>
<figure class="card" style="padding:10px;"><img src="step_size_plot.png?t={now_ts}" alt="瞬态物理时间对应的 BDF 时间步长及非线性失败次数曲线" style="width:100%;height:auto;border-radius:6px;display:block;"><figcaption>瞬态 BDF 步长与 NLfail 演化；步长纵轴为对数尺度。</figcaption></figure>
</div>
<h2>Segregated 分组残差</h2>
<table><tr><th>组</th><th>Res</th><th>Jac</th><th>Sol</th><th>LinIt</th><th>LinErr</th><th>LinRes</th></tr>{group_rows}</table>
<h2>进程树</h2><table><tr><th>PID</th><th>进程</th><th>RSS GB</th><th>CPU %</th></tr>{process_rows}</table>
<h2>日志文件</h2><table><tr><th>项目</th><th>存在</th><th>字节</th><th>距今秒数</th><th>路径</th></tr>{artifact_rows}</table>
<h2>COMSOL 原始进度末尾</h2><pre>{raw_tail}</pre>
</main></body></html>"""
    atomic_write_text(destination, document)



class LiveMonitor:
    def __init__(
        self,
        output_dir: Path,
        progress_file: Path,
        target_pid: int,
        title: str = "COMSOL 后台求解器监控",
        interval_s: float = 5.0,
        stdout_log: Path | None = None,
        stderr_log: Path | None = None,
        warning_free_gb: float = 4.0,
        critical_free_gb: float = 2.0,
        stale_after_s: float = 300.0,
    ) -> None:
        self.output_dir = output_dir.resolve()
        self.progress_file = progress_file.resolve()
        self.target_pid = target_pid
        self.title = title
        self.interval_s = interval_s
        self.stdout_log = stdout_log.resolve() if stdout_log else None
        self.stderr_log = stderr_log.resolve() if stderr_log else None
        self.warning_free_gb = warning_free_gb
        self.critical_free_gb = critical_free_gb
        self.stale_after_s = stale_after_s
        self.status_file = self.output_dir / "solver_status.json"
        self.history_file = self.output_dir / "solver_history.csv"
        self.series_file = self.output_dir / "solver_series.json"
        self.dashboard_file = self.output_dir / "solver_dashboard.html"
        self.started_at = time.time()
        self.stop_event = threading.Event()
        self._publish_lock = threading.Lock()
        self.final_status: str | None = None
        self.final_message: str | None = None
        self._plot_signature: tuple[int, int] | None = None
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.thread.start()

    def finish(self, status: str, message: str = "") -> None:
        self.final_status = status
        self.final_message = message
        try:
            self._publish()
        except Exception as error:
            print(f"Final monitor publication failed: {error!r}", file=sys.stderr, flush=True)
        self.stop_event.set()
        if self.thread is not threading.current_thread():
            self.thread.join(timeout=self.interval_s + 2.0)

    def run_forever(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        while True:
            snapshot = self._publish()
            if not snapshot["process_tree"]["alive"]:
                break
            time.sleep(self.interval_s)

    def _run(self) -> None:
        while not self.stop_event.is_set():
            try:
                self._publish()
            except Exception as error:
                print(f"Monitor publication failed; retrying: {error!r}", file=sys.stderr, flush=True)
            self.stop_event.wait(self.interval_s)

    def _snapshot(self) -> dict[str, Any]:
        try:
            memory = psutil.virtual_memory()
            free_gb = memory.available / 1024**3
            mem_total_gb = round(memory.total / 1024**3, 2)
            mem_free_gb = round(free_gb, 2)
            mem_pct = memory.percent
        except (psutil.Error, OSError):
            free_gb = 999.0
            mem_total_gb = 0.0
            mem_free_gb = 0.0
            mem_pct = 0.0

        try:
            sys_cpu = psutil.cpu_percent(interval=None)
        except (psutil.Error, OSError):
            sys_cpu = 0.0

        process_tree = process_snapshot(self.target_pid)
        progress_state = file_state(self.progress_file)
        health = "HEALTHY"
        if free_gb < self.critical_free_gb:
            health = "CRITICAL_LOW_MEMORY"
        elif free_gb < self.warning_free_gb:
            health = "LOW_MEMORY"
        if (
            health == "HEALTHY"
            and process_tree["alive"]
            and progress_state.get("exists")
            and progress_state.get("age_s", 0) > self.stale_after_s
        ):
            health = "STALE_PROGRESS"
        if (
            health == "HEALTHY"
            and process_tree["alive"]
            and not progress_state.get("exists")
            and time.time() - self.started_at > self.stale_after_s
        ):
            health = "NO_PROGRESS_LOG"
        if not process_tree["alive"]:
            health = "PROCESS_EXITED"
        if self.final_status:
            health = self.final_status
        return {
            "title": self.title,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "refresh_s": self.interval_s,
            "target_pid": self.target_pid,
            "health": health,
            "message": self.final_message,
            "elapsed_s": round(time.time() - self.started_at, 1),
            "solver_progress": parse_solver_progress(self.progress_file),
            "system": {
                "cpu_percent": sys_cpu,
                "memory_total_gb": mem_total_gb,
                "memory_available_gb": mem_free_gb,
                "memory_used_percent": mem_pct,
            },
            "process_tree": process_tree,
            "artifacts": {
                "comsol_progress": progress_state,
                "stdout": file_state(self.stdout_log),
                "stderr": file_state(self.stderr_log),
            },
            "progress_tail": tail_text(self.progress_file),
        }

    def _publish(self) -> dict[str, Any]:
        with self._publish_lock:
            return self._publish_unlocked()

    def _publish_unlocked(self) -> dict[str, Any]:
        try:
            stat = self.progress_file.stat()
            signature = (stat.st_size, stat.st_mtime_ns)
        except OSError:
            signature = None
        plots_missing = not all(
            path.exists()
            for path in (
                self.output_dir / "residual_plot.png",
                self.output_dir / "step_size_plot.png",
                self.series_file,
            )
        )
        if signature != self._plot_signature or plots_missing:
            history_series = parse_solver_history_series(self.progress_file)
            render_residual_plots(history_series, self.output_dir)
            atomic_write_text(
                self.series_file,
                json.dumps(history_series, ensure_ascii=False, indent=2),
            )
            self._plot_signature = signature
        snapshot = self._snapshot()
        snapshot["artifacts"]["solver_series"] = file_state(self.series_file)
        snapshot["artifacts"]["residual_plot"] = file_state(self.output_dir / "residual_plot.png")
        snapshot["artifacts"]["step_size_plot"] = file_state(self.output_dir / "step_size_plot.png")
        atomic_write_text(
            self.status_file,
            json.dumps(snapshot, ensure_ascii=False, indent=2),
        )

        new_history = not self.history_file.exists()
        solver = snapshot["solver_progress"]
        with self.history_file.open("a", encoding="utf-8", newline="") as stream:
            fields = [
                "timestamp", "elapsed_s", "health", "progress_percent",
                "step_number", "simulation_time_s", "step_size_s", "bdf_order",
                "time_step_failures", "nonlinear_failures", "residual_evaluations",
                "jacobian_evaluations", "linear_solves", "memory_available_gb",
                "process_rss_gb",
            ]
            writer = csv.DictWriter(stream, fieldnames=fields)
            if new_history:
                writer.writeheader()
            writer.writerow(
                {
                    "timestamp": snapshot["timestamp"],
                    "elapsed_s": snapshot["elapsed_s"],
                    "health": snapshot["health"],
                    "progress_percent": solver["progress_percent"],
                    "step_number": solver["step_number"],
                    "simulation_time_s": solver["simulation_time_s"],
                    "step_size_s": solver["step_size_s"],
                    "bdf_order": solver["bdf_order"],
                    "time_step_failures": solver["time_step_failures"],
                    "nonlinear_failures": solver["nonlinear_failures"],
                    "residual_evaluations": solver["residual_evaluations"],
                    "jacobian_evaluations": solver["jacobian_evaluations"],
                    "linear_solves": solver["linear_solves"],
                    "memory_available_gb": snapshot["system"]["memory_available_gb"],
                    "process_rss_gb": snapshot["process_tree"]["rss_gb"],
                }
            )
        render_dashboard(snapshot, self.dashboard_file)
        return snapshot


def run_wrapped_script(args: argparse.Namespace) -> None:
    script = Path(args.script).resolve()
    output_dir = Path(args.output_dir).resolve()
    progress_file = output_dir / "comsol_progress.log"
    stdout_log = Path(args.stdout_log).resolve() if args.stdout_log else None
    stderr_log = Path(args.stderr_log).resolve() if args.stderr_log else None
    monitor = LiveMonitor(
        output_dir=output_dir,
        progress_file=progress_file,
        target_pid=os.getpid(),
        title=args.title,
        interval_s=args.interval,
        stdout_log=stdout_log,
        stderr_log=stderr_log,
        warning_free_gb=args.warning_free_gb,
        critical_free_gb=args.critical_free_gb,
        stale_after_s=args.stale_after,
    )

    import mph

    original_client = mph.Client

    def monitored_client(*client_args: Any, **client_kwargs: Any):
        client = original_client(*client_args, **client_kwargs)
        enable_comsol_progress(progress_file)
        return client

    mph.Client = monitored_client
    monitor.start()
    old_argv = sys.argv
    script_args = list(args.script_args)
    if script_args and script_args[0] == "--":
        script_args = script_args[1:]
    sys.argv = [str(script), *script_args]
    try:
        runpy.run_path(str(script), run_name="__main__")
    except SystemExit as error:
        # A conventional ``raise SystemExit(main())`` reports successful
        # completion with code 0.  Treat only nonzero/string exit codes as
        # failures; otherwise the dashboard would falsely show
        # FAILED/SystemExit(0) for a successful solve.
        if error.code is None or error.code == 0:
            monitor.finish("COMPLETED", "Wrapped solve script exited with status 0")
            return
        monitor.finish("FAILED", repr(error))
        raise
    except BaseException as error:
        monitor.finish("FAILED", repr(error))
        raise
    else:
        monitor.finish("COMPLETED", "Wrapped solve script completed")
    finally:
        mph.Client = original_client
        sys.argv = old_argv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser(
        "run", help="run an MPh script and inject native COMSOL progress output"
    )
    run_parser.add_argument("script")
    run_parser.add_argument("script_args", nargs=argparse.REMAINDER)
    run_parser.add_argument("--output-dir", default="comsol_monitor")
    run_parser.add_argument("--title", default="COMSOL 后台求解器监控")
    run_parser.add_argument("--interval", type=float, default=5.0)
    run_parser.add_argument("--stdout-log")
    run_parser.add_argument("--stderr-log")
    run_parser.add_argument("--warning-free-gb", type=float, default=4.0)
    run_parser.add_argument("--critical-free-gb", type=float, default=2.0)
    run_parser.add_argument("--stale-after", type=float, default=300.0)

    watch_parser = subparsers.add_parser(
        "watch", help="watch an existing ModelUtil progress file and process"
    )
    watch_parser.add_argument("--progress", required=True)
    watch_parser.add_argument("--pid", required=True, type=int)
    watch_parser.add_argument("--output-dir", default="comsol_monitor")
    watch_parser.add_argument("--title", default="COMSOL 后台求解器监控")
    watch_parser.add_argument("--interval", type=float, default=5.0)
    watch_parser.add_argument("--stdout-log")
    watch_parser.add_argument("--stderr-log")
    watch_parser.add_argument("--warning-free-gb", type=float, default=4.0)
    watch_parser.add_argument("--critical-free-gb", type=float, default=2.0)
    watch_parser.add_argument("--stale-after", type=float, default=300.0)

    parse_parser = subparsers.add_parser(
        "parse", help="print one parsed progress snapshot as JSON"
    )
    parse_parser.add_argument("progress")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "run":
        run_wrapped_script(args)
        return
    if args.command == "parse":
        print(
            json.dumps(
                parse_solver_progress(Path(args.progress)),
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    monitor = LiveMonitor(
        output_dir=Path(args.output_dir),
        progress_file=Path(args.progress),
        target_pid=args.pid,
        title=args.title,
        interval_s=args.interval,
        stdout_log=Path(args.stdout_log) if args.stdout_log else None,
        stderr_log=Path(args.stderr_log) if args.stderr_log else None,
        warning_free_gb=args.warning_free_gb,
        critical_free_gb=args.critical_free_gb,
        stale_after_s=args.stale_after,
    )
    monitor.run_forever()


if __name__ == "__main__":
    main()
