from __future__ import annotations

import hashlib
import html
from pathlib import Path


def _file_sha256(path: Path, fallback: str = "") -> str:
    if path.exists():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    return fallback


def _esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def build_report_data(run_id: str, state: dict, workdir: Path) -> dict:
    """Build a structured verification report strictly from persisted run data."""
    source = state.get("source") or {}
    config = state.get("config") or {}
    runtime = state.get("runtime") or {}
    overall = state.get("overall") or {}
    review = state.get("review") or {}
    baseline = state.get("baseline") or {}
    evaluation = state.get("evaluation") or {}
    attempts = state.get("attempts") or []
    verdicts = state.get("verdicts") or []

    cobol_sha256 = _file_sha256(workdir / "input.cob", source.get("cobol_hash", ""))
    input_sha256 = _file_sha256(workdir / "input.dat", source.get("input_hash", ""))

    func_lines = {
        fn.get("name"): fn.get("source_lines") or []
        for fn in (state.get("translation") or {}).get("functions", [])
        if isinstance(fn, dict) and fn.get("name")
    }

    function_verdicts = []
    untested_caveats = []
    for item in verdicts:
        name = item.get("name", "")
        lines = item.get("source_lines") or func_lines.get(name) or []
        entry = {
            "name": name,
            "display_name": item.get("display_name") or name,
            "verdict": item.get("verdict", "Untested"),
            "cobol_lines": lines,
            "python_lines": item.get("python_lines") or [],
            "rule_ids": item.get("rule_ids") or [],
            "records_exercised": item.get("records_exercised", 0),
            "mismatches": item.get("mismatches", 0),
            "review_decision": (review.get("decisions") or {}).get(name),
            "coverage": item.get("coverage", ""),
        }
        function_verdicts.append(entry)
        if entry["verdict"] == "Untested":
            untested_caveats.append(
                {
                    "function": name,
                    "cobol_lines": lines,
                    "reason": item.get("reason")
                    or "Not exercised by any sample or generated edge record; requires manual review.",
                }
            )

    final_mismatches = {
        (m.get("index"), m.get("field"))
        for m in ((state.get("comparison") or {}).get("mismatches") or [])
    }

    mismatches_log = []
    repair_attempts = []
    for att in attempts:
        att_mismatches = ((att.get("comparison") or {}).get("mismatches")) or []
        repair_attempts.append(
            {
                "number": att.get("number"),
                "kind": att.get("kind"),
                "python_ok": att.get("python_ok"),
                "matched_records": att.get("matched_records", 0),
                "mismatched_records": att.get("mismatched_records", 0),
                "field_mismatches": att.get("field_mismatches", 0),
                "fault_injected": att.get("fault_injected", False),
                "fault_note": att.get("fault_note"),
                "change_summary": att.get("change_summary", ""),
                "origin": att.get("origin", ""),
                "cache_hit": att.get("cache_hit", False),
            }
        )
        for m in att_mismatches:
            key = (m.get("index"), m.get("field"))
            mismatches_log.append(
                {
                    "attempt": att.get("number"),
                    "record": m.get("index"),
                    "input_id": m.get("input_id", ""),
                    "field": m.get("field", ""),
                    "expected": m.get("cobol_display", ""),
                    "actual": m.get("python_display", ""),
                    "function": m.get("function", ""),
                    "repaired": key not in final_mismatches,
                }
            )

    baseline_summary = baseline.get("summary") or {}
    return {
        "run_id": run_id,
        "status": state.get("status"),
        "created_at": state.get("created_at"),
        "started_at": state.get("started_at"),
        "updated_at": state.get("updated_at"),
        "source": {
            "cobol_name": source.get("cobol_name", ""),
            "input_name": source.get("input_name", ""),
            "cobol_lines": source.get("cobol_lines", 0),
            "input_records": source.get("input_records", 0),
            "cobol_sha256": cobol_sha256,
            "input_sha256": input_sha256,
        },
        "runtime": {
            "label": runtime.get("label") or config.get("cobol_runtime", ""),
            "actual": runtime.get("actual") or runtime.get("selected", ""),
            "version": runtime.get("version") or "",
            "detail": runtime.get("detail") or "",
        },
        "gemini": {
            "mode": config.get("gemini_mode", ""),
            "model": config.get("model", ""),
            "calls": [
                {
                    "kind": c.get("kind"),
                    "origin": c.get("origin"),
                    "cache_hit": c.get("cache_hit", False),
                    "model": c.get("model"),
                }
                for c in ((state.get("gemini") or {}).get("calls") or [])
            ],
        },
        "records_tested": len(state.get("test_cases") or []) or overall.get("records_compared", 0),
        "overall": overall,
        "verdicts": function_verdicts,
        "untested_caveats": untested_caveats,
        "repair_attempts": repair_attempts,
        "mismatches": mismatches_log,
        "review": {
            "status": review.get("status", "pending"),
            "reviewer": review.get("reviewer", ""),
            "notes": review.get("notes", ""),
            "updated_at": review.get("updated_at"),
            "decisions": review.get("decisions") or {},
        },
        "baseline": {
            "verdict": baseline.get("verdict"),
            "records_matched": baseline_summary.get("records_matched"),
            "records_compared": baseline_summary.get("records_compared"),
            "field_pass_rate": baseline_summary.get("field_pass_rate"),
            "field_mismatches": baseline_summary.get("field_mismatches"),
            "float_violations": len((baseline.get("inspection") or {}).get("float_violations") or []),
            "delta_pts": evaluation.get("delta"),
            "error": baseline.get("error"),
        },
        "warning": state.get("warning"),
    }


def render_report_html(report: dict) -> str:
    """Render a self-contained printable HTML verification report with no external assets."""
    src = report["source"]
    rt = report["runtime"]
    gem = report["gemini"]
    ov = report["overall"]
    rev = report["review"]
    base = report["baseline"]

    verdict_rows = "\n".join(
        f"<tr>"
        f"<td><strong>{_esc(v['name'])}</strong></td>"
        f"<td><span class='badge badge-{_esc(v['verdict'].lower())}'>{_esc(v['verdict'])}</span></td>"
        f"<td class='mono'>{_esc('-'.join(str(x) for x in v['cobol_lines']) if v['cobol_lines'] else '—')}</td>"
        f"<td>{_esc(v['records_exercised'])}</td>"
        f"<td>{_esc(v['mismatches'])}</td>"
        f"<td>{_esc((v.get('review_decision') or {}).get('action', 'pending'))}</td>"
        f"</tr>"
        for v in report["verdicts"]
    ) or "<tr><td colspan='6'>No function verdicts recorded.</td></tr>"

    attempt_rows = "\n".join(
        f"<tr>"
        f"<td>#{_esc(a['number'])} ({_esc(a['kind'])})</td>"
        f"<td>{_esc('OK' if a['python_ok'] else 'Error')}</td>"
        f"<td>{_esc(a['matched_records'])}/{_esc(report['records_tested'])}</td>"
        f"<td>{_esc(a['field_mismatches'])}</td>"
        f"<td>{_esc(a.get('fault_note') or a.get('change_summary') or '—')}</td>"
        f"</tr>"
        for a in report["repair_attempts"]
    ) or "<tr><td colspan='5'>No execution attempts recorded.</td></tr>"

    mismatch_rows = "\n".join(
        f"<tr>"
        f"<td>#{_esc(m['attempt'])}</td>"
        f"<td>{_esc(m['record'])} ({_esc(m['input_id'])})</td>"
        f"<td class='mono'>{_esc(m['field'])}</td>"
        f"<td class='mono'>{_esc(m['expected'])}</td>"
        f"<td class='mono'>{_esc(m['actual'])}</td>"
        f"<td>{_esc('Repaired' if m['repaired'] else 'Open')}</td>"
        f"</tr>"
        for m in report["mismatches"][:120]
    ) or "<tr><td colspan='6'>No field mismatches observed.</td></tr>"

    caveat_items = "\n".join(
        f"<li><strong>{_esc(c['function'])}</strong> "
        f"(COBOL lines {_esc('-'.join(str(x) for x in c['cobol_lines']) if c['cobol_lines'] else '—')}): "
        f"{_esc(c['reason'])}</li>"
        for c in report["untested_caveats"]
    ) or "<li>None — all translated functions were exercised.</li>"

    decision_items = "\n".join(
        f"<li><strong>{_esc(fn)}</strong>: {_esc(dec.get('action'))} "
        f"by {_esc(dec.get('reviewer', 'Reviewer'))}"
        f"{' — ' + _esc(dec.get('notes')) if dec.get('notes') else ''}</li>"
        for fn, dec in (rev.get("decisions") or {}).items()
    ) or "<li>No per-function human decisions recorded yet.</li>"

    base_text = (
        f"{base['records_matched']}/{base['records_compared']} records matched "
        f"({base['field_pass_rate']}% field pass rate, {base['float_violations']} float violations)"
        if base.get("records_compared")
        else (base.get("error") or base.get("verdict") or "Unavailable")
    )

    warning_html = (
        f"<div class='warn'><strong>Notice:</strong> {_esc(report['warning'])}</div>"
        if report.get("warning")
        else ""
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>TRACE Verification Report · {_esc(report['run_id'])}</title>
<style>
  body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; color: #0f172a; margin: 28px auto; max-width: 960px; padding: 0 18px; line-height: 1.45; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  h2 {{ font-size: 15px; margin: 22px 0 8px; border-bottom: 1px solid #cbd5e1; padding-bottom: 4px; text-transform: uppercase; letter-spacing: .04em; color: #334155; }}
  .sub {{ color: #475569; font-size: 13px; margin-bottom: 16px; }}
  .grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 18px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px 14px; font-size: 13px; }}
  .kv strong {{ display: block; font-size: 11px; text-transform: uppercase; color: #64748b; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; word-break: break-all; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 6px; }}
  th, td {{ text-align: left; padding: 6px 8px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }}
  th {{ font-size: 11px; text-transform: uppercase; color: #475569; background: #f8fafc; }}
  .badge {{ display: inline-block; padding: 1px 7px; border-radius: 999px; font-size: 11px; font-weight: 600; }}
  .badge-verified {{ background: #dcfce7; color: #166534; }}
  .badge-failed {{ background: #fee2e2; color: #991b1b; }}
  .badge-untested {{ background: #fef3c7; color: #92400e; }}
  .warn {{ background: #fffbeb; border: 1px solid #fcd34d; color: #92400e; padding: 10px 12px; border-radius: 6px; font-size: 13px; margin: 12px 0; }}
  ul {{ margin: 6px 0 0 18px; padding: 0; font-size: 13px; }}
  @media print {{ body {{ margin: 0; max-width: none; }} .grid {{ break-inside: avoid; }} tr {{ break-inside: avoid; }} }}
</style>
</head>
<body>
  <h1>TRACE Verification Report</h1>
  <div class="sub">Run <strong>{_esc(report['run_id'])}</strong> · Status: {_esc(report['status'])} · Created: {_esc(report['created_at'])} · Updated: {_esc(report['updated_at'])}</div>
  {warning_html}
  <div class="grid">
    <div class="kv"><strong>COBOL Source</strong>{_esc(src['cobol_name'])} ({_esc(src['cobol_lines'])} lines)<div class="mono">SHA-256: {_esc(src['cobol_sha256'])}</div></div>
    <div class="kv"><strong>Input Feed</strong>{_esc(src['input_name'])} ({_esc(src['input_records'])} seed rows · {_esc(report['records_tested'])} total tested)<div class="mono">SHA-256: {_esc(src['input_sha256'])}</div></div>
    <div class="kv"><strong>COBOL Runtime</strong>{_esc(rt['label'])}<div class="mono">{_esc(rt['version'] or rt['detail'])}</div></div>
    <div class="kv"><strong>Gemini</strong>Mode: {_esc(gem['mode'])} · Model: {_esc(gem['model'])}</div>
    <div class="kv"><strong>Overall Verdict</strong>{_esc(ov.get('verdict_status') or ov.get('verdict', 'Untested'))} ({_esc(ov.get('verified', 0))}V / {_esc(ov.get('failed', 0))}F / {_esc(ov.get('untested', 0))}U · {_esc(ov.get('records_matched', 0))}/{_esc(ov.get('records_compared', 0))} records matched)</div>
    <div class="kv"><strong>Baseline Comparison</strong>Verdict: {_esc(base.get('verdict', 'N/A'))} · {_esc(base_text)}</div>
  </div>

  <h2>Per-Function Verdicts</h2>
  <table>
    <thead><tr><th>Function</th><th>Verdict</th><th>COBOL Lines</th><th>Records</th><th>Mismatches</th><th>Human Review</th></tr></thead>
    <tbody>{verdict_rows}</tbody>
  </table>

  <h2>Untested Function Caveats</h2>
  <ul>{caveat_items}</ul>

  <h2>Repair Attempts</h2>
  <table>
    <thead><tr><th>Attempt</th><th>Execution</th><th>Matched</th><th>Field Mismatches</th><th>Notes</th></tr></thead>
    <tbody>{attempt_rows}</tbody>
  </table>

  <h2>Mismatches Found &amp; Repaired</h2>
  <table>
    <thead><tr><th>Attempt</th><th>Record</th><th>Field</th><th>Expected (COBOL)</th><th>Actual (Python)</th><th>Status</th></tr></thead>
    <tbody>{mismatch_rows}</tbody>
  </table>

  <h2>Human Review Decisions</h2>
  <div class="sub">Overall status: <strong>{_esc(rev.get('status', 'pending'))}</strong> · Reviewer: {_esc(rev.get('reviewer') or '—')}</div>
  <ul>{decision_items}</ul>
</body>
</html>
"""
