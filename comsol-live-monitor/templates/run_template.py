# -*- coding: utf-8 -*-
"""COMSOL 后台求解 worker 脚本模板（配合 comsol-live-monitor 技能使用）。

使用方法：
1. 复制本文件到模型或工作目录，改名为如 _run_<主题>.py
2. 修改下方 ===== 配置区 ===== 各项参数
3. 后台运行求解 worker：
    python _run_<主题>.py > monitor_<主题>/run_stdout.log 2>&1
4. 获取 comsolmphserver 内核 PID 并挂载实时监控看板：
    python "<skills_root>/comsol-live-monitor/scripts/comsol_live_monitor.py" watch \
      --progress "<监控目录>/progress_<TS>.log" \
      --pid <comsolmphserver PID> \
      --output-dir "<监控目录>" \
      --title "<仿真描述>" \
      --interval 3 \
      --stdout-log "<监控目录>/run_stdout.log"
"""
import os
import sys
import time
import traceback

# ===== 1. 运行环境配置（推荐设置独立临时目录，避免系统盘空间耗尽）=====
import tempfile
_default_temp = os.environ.get("COMSOL_TEMP") or os.path.join(tempfile.gettempdir(), "comsol_temp")
os.makedirs(_default_temp, exist_ok=True)
os.environ.setdefault("COMSOL_TEMP", _default_temp)
os.environ.setdefault("TMP", _default_temp)
os.environ.setdefault("TEMP", _default_temp)
os.environ["PYTHONIOENCODING"] = "utf-8"

import mph

# ===== 2. 仿真配置区（按实际任务修改）=====
IN_MODEL = r"<project_dir>\input_model.mph"
OUT_PREFIX = r"<project_dir>\output_case"
MONITOR_DIR = r"<project_dir>\monitor_run"
CORES = 16  # 分配给 COMSOL 内核的 CPU 核心数
STUDIES = ["std1", "std2"]  # 依序求解的研究列表（如预求解 + 瞬态求解）
FIELD_GATES = ["phil", "cCu", "cH"]  # 求解完成后执行 NaN/极值质量门检查的物理场表达式
# ========================================

TS = time.strftime("%Y%m%d_%H%M%S")
OK_PATH = f"{OUT_PREFIX}_solved_{TS}.mph"
BAD_PATH = f"{OUT_PREFIX}_failed_{TS}.mph"
PROGRESS_LOG = os.path.join(MONITOR_DIR, f"progress_{TS}.log")
os.makedirs(MONITOR_DIR, exist_ok=True)


def stamp() -> str:
    return time.strftime("%H:%M:%S")


print(f"[{stamp()}] starting COMSOL client ({CORES} cores)...", flush=True)
# 注意：mph.start() 不要传 version 参数（如 version='6.4'），避免 LookupError
client = mph.start(cores=CORES)

print(f"[{stamp()}] loading model: {IN_MODEL}", flush=True)
model = client.load(IN_MODEL)
java = model.java

# 挂载原生 progress 日志流（必须在求解之前调用，且必须传入 str 绝对路径）
from com.comsol.model.util import ModelUtil
try:
    ModelUtil.showProgress(str(os.path.abspath(PROGRESS_LOG)))
    print(f"[{stamp()}] progress stream mounted -> {PROGRESS_LOG}", flush=True)
except Exception as e:
    print(f"[{stamp()}] WARNING: showProgress failed: {e}", flush=True)

# 依序执行各个研究（分阶段 try-except，遇失败立即保存快照）
for idx, study in enumerate(STUDIES, 1):
    print(f"[{stamp()}] === Stage {idx}/{len(STUDIES)}: Study '{study}' ===", flush=True)
    t0 = time.time()
    try:
        java.study(study).run()
        print(f"[{stamp()}] Study '{study}' completed in {time.time() - t0:.1f}s", flush=True)
    except Exception:
        print(f"[{stamp()}] Study '{study}' FAILED after {time.time() - t0:.1f}s", flush=True)
        traceback.print_exc()
        try:
            model.save(BAD_PATH)
            print(f"[{stamp()}] Saved failure snapshot: {BAD_PATH}", flush=True)
        except Exception as save_err:
            print(f"[{stamp()}] Failed to save failure snapshot: {save_err}", flush=True)
        print("RESULT: FAILED", flush=True)
        sys.exit(1)

# 所有研究成功：保存成功模型
try:
    model.save(OK_PATH)
    print(f"[{stamp()}] Model saved successfully: {OK_PATH}", flush=True)
except Exception:
    traceback.print_exc()
    print("RESULT: FAILED (save error)", flush=True)
    sys.exit(1)

# 字段数值质量门检查（min / max / NaN 统计）
import numpy as np

gate_passed = True
print(f"[{stamp()}] === Evaluating Field Quality Gates ===", flush=True)
for expr in FIELD_GATES:
    try:
        val = np.asarray(model.evaluate(expr), dtype=float).ravel()
        nan_count = int(np.isnan(val).sum())
        inf_count = int(np.isinf(val).sum())
        print(
            f"  [GATE] {expr}: min={np.nanmin(val):.5g}, max={np.nanmax(val):.5g}, "
            f"NaN={nan_count}/{val.size}, Inf={inf_count}/{val.size}",
            flush=True,
        )
        if nan_count > 0 or inf_count > 0:
            gate_passed = False
    except Exception as e:
        print(f"  [GATE] {expr}: evaluation failed: {e}", flush=True)
        gate_passed = False

if gate_passed:
    print("RESULT: SUCCESS", flush=True)
else:
    print("RESULT: FAILED (field gate contains NaN/Inf or evaluation error)", flush=True)
    sys.exit(1)
