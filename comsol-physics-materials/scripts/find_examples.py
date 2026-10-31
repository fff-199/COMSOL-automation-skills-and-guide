from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

try:
    import winreg
except ImportError:  # pragma: no cover
    winreg = None  # type: ignore


DEFAULT_MODULES = [
    "Electrochemistry_Module",
    "Fuel_Cell_and_Electrolyzer_Module",
    "Electrodeposition_Module",
    "Corrosion_Module",
    "Battery_Design_Module",
    "CFD_Module",
    "Heat_Transfer_Module",
    "Chemical_Reaction_Engineering_Module",
    "Structural_Mechanics_Module",
    "Acoustics_Module",
    "ACDC_Module",
    "Microfluidics_Module",
    "Porous_Media_Flow_Module",
    "Pipe_Flow_Module",
    "COMSOL_Multiphysics",
]


@dataclass
class ExampleRecord:
    module: str
    category: str
    name: str
    path: Path

    def as_dict(self) -> dict[str, str]:
        return {
            "module": self.module,
            "category": self.category,
            "name": self.name,
            "path": str(self.path),
        }


def _coerce_root(path: Path) -> Path | None:
    candidates = [path]
    candidates.extend(path.parents)
    for candidate in candidates:
        if (candidate / "Multiphysics" / "applications").exists():
            return candidate / "Multiphysics"
        if (candidate / "applications").exists() and (candidate / "bin" / "win64").exists():
            return candidate
        if (candidate / "applications").exists():
            return candidate
    return None


def discover_comsol_root() -> Path:
    env_value = None
    for key in ("COMSOL_ROOT", "COMSOL_HOME"):
        value = os.environ.get(key)
        if value:
            env_value = Path(value)
            break
    if env_value and (env_value / "applications").exists():
        return env_value
    root = _registry_root()
    if root:
        return root
    for candidate in _common_roots():
        if (candidate / "applications").exists():
            return candidate
    raise SystemExit("Could not locate COMSOL Multiphysics root. Set COMSOL_ROOT first.")


def _registry_root() -> Path | None:
    if winreg is None:
        return None
    # Check known versions first in descending order, then scan all Uninstall keys
    versions = ["COMSOL65", "COMSOL64", "COMSOL63", "COMSOL62", "COMSOL61", "COMSOL60"]
    locations = []
    for ver in versions:
        locations.append((winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{ver}"))
        locations.append((winreg.HKEY_CURRENT_USER, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{ver}"))

    for hive, subkey in locations:
        try:
            with winreg.OpenKey(hive, subkey) as key:
                uninstall, _ = winreg.QueryValueEx(key, "UninstallString")
        except OSError:
            continue
        match = re.search(r"([A-Za-z]:\\[^\"\r\n]+?\\bin\\win64\\setup\.exe)", str(uninstall))
        if match:
            candidate = _coerce_root(Path(match.group(1)).parents[2])
            if candidate and (candidate / "applications").exists():
                return candidate

    # Fallback: scan all uninstall entries for COMSOL
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for base in (
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
            r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
        ):
            try:
                with winreg.OpenKey(hive, base) as root_key:
                    count, _, _ = winreg.QueryInfoKey(root_key)
                    for i in range(count):
                        sub_name = winreg.EnumKey(root_key, i)
                        if "COMSOL" not in sub_name.upper():
                            continue
                        try:
                            with winreg.OpenKey(root_key, sub_name) as sub:
                                for val_name in ("InstallLocation", "UninstallString"):
                                    try:
                                        val, _ = winreg.QueryValueEx(sub, val_name)
                                        cand = _coerce_root(Path(str(val).strip('"')))
                                        if cand and (cand / "applications").exists():
                                            return cand
                                    except OSError:
                                        continue
                        except OSError:
                            continue
            except OSError:
                continue
    return None


def _common_roots() -> list[Path]:
    candidates: list[Path] = []
    for drive in ("C", "D", "E", "F", "G"):
        root = Path(f"{drive}:\\")
        if not root.exists():
            continue
        for base in (root / "Program Files", root):
            candidates.extend(_scan_for_comsol(base))
    return candidates


def _scan_for_comsol(base: Path) -> list[Path]:
    roots: list[Path] = []
    try:
        children = list(base.iterdir())
    except OSError:
        return roots

    for child in children:
        if not child.is_dir() or "COMSOL" not in child.name.upper():
            continue
        cand = _coerce_root(child)
        if cand is not None:
            roots.append(cand)
        try:
            grandchildren = list(child.iterdir())
        except OSError:
            continue
        for grandchild in grandchildren:
            if not grandchild.is_dir():
                continue
            cand = _coerce_root(grandchild)
            if cand is not None:
                roots.append(cand)
    return roots


def collect_examples(root: Path, modules: list[str], include_geom: bool) -> list[ExampleRecord]:
    records: list[ExampleRecord] = []
    applications = root / "applications"
    for module in modules:
        module_dir = applications / module
        if not module_dir.exists():
            continue
        for path in sorted(module_dir.rglob("*.mph")):
            if not include_geom and path.stem.endswith("_geom_sequence"):
                continue
            rel = path.relative_to(applications)
            parts = rel.parts
            category = parts[1] if len(parts) > 2 else "root"
            records.append(
                ExampleRecord(
                    module=parts[0],
                    category=category,
                    name=path.stem,
                    path=path,
                )
            )
    return records


def filter_examples(records: list[ExampleRecord], keywords: list[str]) -> list[ExampleRecord]:
    if not keywords:
        return records
    lowered = [keyword.lower() for keyword in keywords]
    filtered: list[ExampleRecord] = []
    for record in records:
        haystack = f"{record.module} {record.category} {record.name} {record.path}".lower()
        if all(keyword in haystack for keyword in lowered):
            filtered.append(record)
    return filtered


def print_table(records: list[ExampleRecord], limit: int) -> None:
    records = records[:limit]
    if not records:
        print("No matching examples found.")
        return
    module_w = max(len("module"), *(len(r.module) for r in records))
    category_w = max(len("category"), *(len(r.category) for r in records))
    name_w = max(len("name"), *(len(r.name) for r in records))
    print(f"{'module':<{module_w}}  {'category':<{category_w}}  {'name':<{name_w}}  path")
    print(f"{'-' * module_w}  {'-' * category_w}  {'-' * name_w}  ----")
    for record in records:
        print(
            f"{record.module:<{module_w}}  {record.category:<{category_w}}  {record.name:<{name_w}}  {record.path}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Find local COMSOL electrochemistry, flow, and multiphysics examples.")
    parser.add_argument("--root", type=Path, default=None, help="Override COMSOL Multiphysics root")
    parser.add_argument(
        "--module",
        action="append",
        default=[],
        help="Module folder under applications/. Repeatable. Default is the multiphysics core set.",
    )
    parser.add_argument(
        "--keyword",
        action="append",
        default=[],
        help="Case-insensitive keyword filter applied to module/category/name/path. Repeatable.",
    )
    parser.add_argument("--include-geom-sequence", action="store_true", help="Include *_geom_sequence.mph")
    parser.add_argument("--limit", type=int, default=80, help="Maximum rows to print")
    parser.add_argument("--json", action="store_true", help="Print JSON")
    args = parser.parse_args()

    root = args.root.resolve() if args.root else discover_comsol_root()
    modules = args.module or DEFAULT_MODULES
    records = collect_examples(root, modules, include_geom=args.include_geom_sequence)
    records = filter_examples(records, args.keyword)
    if args.json:
        print(json.dumps([record.as_dict() for record in records[: args.limit]], ensure_ascii=False, indent=2))
    else:
        print(f"COMSOL root: {root}")
        print_table(records, args.limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
