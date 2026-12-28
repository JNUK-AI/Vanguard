"""Capture frozen test expectations independently of Warspite code generation."""

import json
from types import ModuleType
from unittest.mock import patch
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/migration/v1"


def scores(records):
    """Use the original task grouper and renderer. @satisfies REQ-VG-035-01"""
    from benchmarks.scorer import aggregate_metrics, format_summary_table
    tasks = {(row["task_id"], row.get("target", "ws")) for row in records}
    return format_summary_table(aggregate_metrics(records, len(tasks)))


def ratios(samples):
    """Convert cycles per operation to dimensionless ratios. @satisfies REQ-VG-035-02"""
    from bench_core_os_report import compute_derived_ratios
    return compute_derived_ratios({key: {"cycles_per_op": n} for key, n in samples.items()})


def rims(features):
    """Load only the edge sampler without the unrelated raster stack. @satisfies REQ-VG-035-03"""
    import shapely
    # Exclude raster I/O. A call to the unavailable dependency must fail.
    windows = ModuleType("rasterio.windows")
    windows.Window = None
    with patch.dict(sys.modules, {"rasterio": ModuleType("rasterio"), "rasterio.windows": windows}):
        from orion_geography import edge_points
    return [{"id": row["id"], "points": [list(p) for p in edge_points(shapely.LineString(row["points"]))]}
            for row in features]


def totals(suites):
    """Compare independent dashboard totals and inputs. @satisfies REQ-VG-035-04"""
    archive = ROOT.parent / "Centurion/docs/dashboard/conformance.json"
    data = json.loads(archive.read_text())
    for name, counts in suites.items():
        if any(data["suites"][name][key] != value for key, value in counts.items()):
            raise ValueError("Changed suite data")
    record = data["totals"]
    return {"passed": record["passed"], "failed": record["evaluated"] - record["passed"],
            "crashes": record["crashes"], "regressions": record["regressions"]}


def main():
    """Write the reference on standard output. @satisfies REQ-VG-035-01"""
    sys.path[:0] = [str(ROOT.parent / "Warspite"), str(ROOT.parent / "Orion/tools"), str(ROOT.parent / "victorios/tools"), str(ROOT)]
    from vanguard.workbench_evidence import classify
    inputs = json.loads((DATA / "inputs.json").read_text())
    result = {"scores": [scores(rows) for rows in inputs["scores"]],
              "ratios": [ratios(row) for row in inputs["ratios"]],
              "rims": rims(inputs["rims"]), "totals": totals(inputs["totals"]),
              "decision": [classify(**row) == "pass" for row in inputs["decision"]]}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
