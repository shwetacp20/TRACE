"""Reproducible one-command evaluation: generic baseline vs verified pipeline.

Usage:
    python scripts/evaluate.py [--no-injection] [--keep]

Writes eval/runs.jsonl and prints a comparison table across all samples.
The script uses the same pipeline as the web UI and records COBOL/input hashes,
runtime mode, prompts, and repair attempts in runs/<id>/.
"""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("DEMO_STEP_DELAY_MS", "0")

from app.config import SAMPLE_DIR, settings  # noqa: E402
from app.pipeline import run_pipeline  # noqa: E402
from app.store import store  # noqa: E402


SAMPLES = [
    ("interest_tax", "interest_tax.cob", "sample_input.dat"),
    ("payroll", "payroll.cob", "payroll_input.dat"),
    ("loan_schedule", "loan_schedule.cob", "loan_schedule_input.dat"),
]


def _evaluate_sample(name: str, cobol_file: str, input_file: str, inject_mismatch: bool) -> dict:
    run_id = f"eval_{name}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:5]}"
    state = store.create(
        run_id,
        (SAMPLE_DIR / cobol_file).read_bytes(),
        (SAMPLE_DIR / input_file).read_bytes(),
        cobol_file,
        input_file,
    )
    state["config"]["inject_mismatch"] = inject_mismatch
    store.save(state)
    run_pipeline(run_id)
    final = store.get(run_id)
    if not final:
        return {"name": name, "run_id": run_id, "status": "error", "error": "run vanished"}
    return {"name": name, "run_id": run_id, "state": final, "status": final["status"], "error": final.get("error")}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-injection", action="store_true", help="Skip the explicit banker's-rounding fault injection.")
    parser.add_argument("--keep", action="store_true", help="Keep the generated run directory.")
    args = parser.parse_args()

    print(f"model: {settings.gemini_model} ({'live' if settings.gemini_live else 'offline fixture cache'})")
    results = [
        _evaluate_sample(name, cobol_file, input_file, not args.no_injection)
        for name, cobol_file, input_file in SAMPLES
    ]

    print("\n=== evaluation summary (baseline vs verified) ===")
    header = (
        f"{'sample':<15} | {'baseline':<18} | {'verified':<18} | "
        f"{'repairs':<7} | {'functions':<22} | {'runtime'}"
    )
    print(header)
    print("-" * len(header))

    failed_count = 0
    for item in results:
        name = item["name"]
        if item["status"] != "complete":
            failed_count += 1
            raw_err = item.get("error") or "failed"
            err_msg = raw_err.get("message", str(raw_err)) if isinstance(raw_err, dict) else str(raw_err)
            print(f"{name:<15} | {'ERR':<18} | {'ERR':<18} | {'-':<7} | {'-':<22} | {err_msg[:60]}")
            continue
        final = item["state"]
        baseline = final.get("baseline") or {}
        if baseline.get("summary"):
            b_str = (
                f"{baseline['summary']['records_matched']}/{baseline['summary']['records_compared']} "
                f"({baseline['summary']['field_pass_rate']}%)"
            )
        else:
            b_str = str(baseline.get("verdict") or "N/A")[:18]
        verified = final["comparison"]["summary"]
        v_str = f"{verified['records_matched']}/{verified['records_compared']} ({verified['field_pass_rate']}%)"
        repairs = str(final["overall"]["repair_cycles"])
        funcs = f"{final['overall']['verified']}V / {final['overall']['failed']}F / {final['overall']['untested']}U"
        runtime_label = final["runtime"].get("label", "")
        print(f"{name:<15} | {b_str:<18} | {v_str:<18} | {repairs:<7} | {funcs:<22} | {runtime_label}")

    print("\nruns:")
    for item in results:
        print(f"  - {item['name']:<15} {item['run_id']} -> {store.directory(item['run_id'])}")
    print("eval log : eval/runs.jsonl")
    if not args.keep:
        print("(run directories retained for audit; use --keep to suppress this note)")
    return 1 if failed_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
