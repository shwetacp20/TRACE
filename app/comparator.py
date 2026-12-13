from __future__ import annotations

import hashlib

from .cobol_parser import normalize_field_name, parse_output_record, render_numeric

_FIELD_ALIASES = {
    "gross": "gross_pay",
    "net": "net_pay",
    "fee": "origination_fee",
}


def _norm_field(name: str) -> str:
    norm = normalize_field_name(name)
    return _FIELD_ALIASES.get(norm, norm)


def _field_map(functions: list[dict]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for function in functions:
        for field in function.get("output_fields", []):
            norm = normalize_field_name(field)
            mapping.setdefault(norm, function["name"])
            aliased = _FIELD_ALIASES.get(norm)
            if aliased:
                mapping.setdefault(aliased, function["name"])
    return mapping


def _rule_map(rules: dict | None) -> dict[str, str]:
    values: dict[str, str] = {}
    for rule in (rules or {}).get("rules", []):
        for field in rule.get("affected_fields", []):
            norm = normalize_field_name(field)
            values.setdefault(norm, rule["id"])
            aliased = _FIELD_ALIASES.get(norm)
            if aliased:
                values.setdefault(aliased, rule["id"])
    return values


def compare_outputs(
    cobol_text: str,
    python_text: str,
    test_cases: list[dict],
    output_layout: dict,
    functions: list[dict],
    rules: dict | None,
) -> dict:
    cobol_lines = cobol_text.splitlines()
    python_lines = python_text.splitlines()
    fields = output_layout["fields"]
    field_to_function = _field_map(functions)
    field_to_rule = _rule_map(rules)
    mismatches: list[dict] = []
    records: list[dict] = []
    max_records = max(len(cobol_lines), len(python_lines), len(test_cases))

    for index in range(max_records):
        test_case = test_cases[index] if index < len(test_cases) else {}
        cobol_raw = cobol_lines[index] if index < len(cobol_lines) else ""
        python_raw = python_lines[index] if index < len(python_lines) else ""
        cobol_record = parse_output_record(cobol_raw, output_layout)
        python_record = parse_output_record(python_raw, output_layout)
        record_fields = []
        record_mismatch_fields = []
        for field in fields:
            name = field["normalized_name"]
            expected = cobol_record.get(name, "")
            actual = python_record.get(name, "")
            is_match = expected == actual
            if not is_match:
                record_mismatch_fields.append(name)
                mismatches.append(
                    {
                        "index": index + 1,
                        "input_id": test_case.get("input_id", ""),
                        "case_id": test_case.get("id", ""),
                        "case_label": test_case.get("label", ""),
                        "field": name,
                        "pic": field.get("pic"),
                        "cobol_raw": expected,
                        "python_raw": actual,
                        "cobol_display": render_numeric(expected, field),
                        "python_display": render_numeric(actual, field),
                        "function": field_to_function.get(name, "unmapped"),
                        "rule_id": field_to_rule.get(name, ""),
                    }
                )
            record_fields.append(
                {
                    "name": name,
                    "pic": field.get("pic"),
                    "expected": expected,
                    "actual": actual,
                    "expected_display": render_numeric(expected, field),
                    "actual_display": render_numeric(actual, field),
                    "status": "match" if is_match else "mismatch",
                }
            )
        records.append(
            {
                "index": index + 1,
                "input_id": test_case.get("input_id", ""),
                "label": test_case.get("label", f"Record {index + 1}"),
                "source": test_case.get("source", "unknown"),
                "category": test_case.get("category", ""),
                "status": "match" if not record_mismatch_fields else "mismatch",
                "mismatched_fields": record_mismatch_fields,
                "fields": record_fields,
                "cobol_raw": cobol_raw,
                "python_raw": python_raw,
            }
        )

    matched_records = sum(1 for record in records if record["status"] == "match")
    matched_fields = max_records * len(fields) - len(mismatches)
    return {
        "summary": {
            "records_compared": max_records,
            "records_matched": matched_records,
            "records_mismatched": max_records - matched_records,
            "fields_compared": max_records * len(fields),
            "fields_matched": matched_fields,
            "field_mismatches": len(mismatches),
            "pass_rate": round((matched_records / max_records) * 100, 1) if max_records else 0.0,
            "field_pass_rate": round((matched_fields / (max_records * len(fields))) * 100, 1)
            if max_records and fields
            else 0.0,
            "fingerprint": hashlib.sha256(
                ("|".join(item["field"] + item["cobol_raw"] + item["python_raw"] for item in mismatches)).encode()
            ).hexdigest()[:16],
        },
        "mismatches": mismatches,
        "records": records,
    }


def build_verdicts(
    functions: list[dict],
    comparison: dict,
    test_cases: list[dict],
    previous_reviews: dict | None = None,
    repair_cycles: int = 0,
    executed_lines: list[int] | None = None,
) -> tuple[list[dict], dict]:
    reviews = previous_reviews or {}
    mismatches = comparison.get("mismatches", [])
    mismatch_fields = {item["field"] for item in mismatches}
    mismatch_diffs = {}
    for item in mismatches:
        mismatch_diffs.setdefault(
            item["field"],
            f"rec {item['index']} ({item.get('input_id', '')}): expected {item.get('cobol_display')}, got {item.get('python_display')}",
        )

    executed_line_set = set(executed_lines if executed_lines is not None else comparison.get("executed_lines", []))
    has_mismatches = bool(mismatches)
    verdicts = []
    for function in functions:
        name = function["name"]
        output_fields = function.get("output_fields", [])
        if not output_fields:
            function_lines = function.get("python_lines", [])
            if len(function_lines) == 2:
                function_lines = range(function_lines[0], function_lines[1] + 1)
            elif not function_lines:
                start = function.get("start")
                end = function.get("end", start)
                function_lines = range(start, end + 1) if start is not None and end is not None else []
            function_lines_executed = any(line in executed_line_set for line in function_lines)
            if not function_lines_executed:
                verdict = "Untested"
                coverage_count = 0
                reason = "No executed lines from this function were observed."
            elif has_mismatches:
                verdict = "Failed"
                coverage_count = len(test_cases)
                failed_fields = sorted(mismatch_fields)
                diffs = "; ".join(mismatch_diffs[f] for f in failed_fields if f in mismatch_diffs)
                prefix = f"Failed (Unresolved after {repair_cycles} repairs)" if repair_cycles > 0 else "Mismatched field(s)"
                reason = f"{prefix}: {', '.join(failed_fields)} ({diffs})" if diffs else f"{prefix}: {', '.join(failed_fields)}"
            else:
                verdict = "Verified"
                coverage_count = len(test_cases)
                reason = "All records match COBOL and lines from this function were executed."
            review = reviews.get(name, {"status": "pending", "notes": "", "reviewer": "", "edited": False})
            verdicts.append(
                {
                    **function,
                    "verdict": verdict,
                    "reason": reason,
                    "records_covered": coverage_count,
                    "records_total": len(test_cases),
                    "review": review,
                }
            )
            continue

        raw_fields = function.get("verdict_fields") or function.get("output_fields", [])
        verdict_fields = {_norm_field(f) for f in raw_fields} | {normalize_field_name(f) for f in raw_fields}
        if not verdict_fields:
            verdict = "Untested"
            coverage_count = 0
            reason = "No executed batch path reaches this function; it cannot be verified from the supplied input."
        else:
            failed_fields = sorted(verdict_fields & mismatch_fields)
            if failed_fields:
                verdict = "Failed"
                coverage_count = len(test_cases)
                diffs = "; ".join(mismatch_diffs[f] for f in failed_fields if f in mismatch_diffs)
                prefix = f"Failed (Unresolved after {repair_cycles} repairs)" if repair_cycles > 0 else "Mismatched field(s)"
                reason = f"{prefix}: {', '.join(failed_fields)} ({diffs})" if diffs else f"{prefix}: {', '.join(failed_fields)}"
            else:
                verdict = "Verified"
                coverage_count = len(test_cases)
                reason = "All observed fields match COBOL across the test set."
        review = reviews.get(name, {"status": "pending", "notes": "", "reviewer": "", "edited": False})
        verdicts.append(
            {
                **function,
                "verdict": verdict,
                "reason": reason,
                "records_covered": coverage_count,
                "records_total": len(test_cases),
                "review": review,
            }
        )

    total_mismatches = comparison["summary"]["field_mismatches"]
    if total_mismatches > 0 and not any(item["verdict"] == "Failed" for item in verdicts) and verdicts:
        target = next((item for item in verdicts if item["name"] == "process_record"), None) or next(
            (item for item in verdicts if item["verdict"] != "Untested"), verdicts[0]
        )
        diffs = "; ".join(mismatch_diffs[f] for f in sorted(mismatch_fields) if f in mismatch_diffs)
        prefix = f"Failed (Unresolved after {repair_cycles} repairs)" if repair_cycles > 0 else "Mismatched field(s)"
        target["verdict"] = "Failed"
        target["records_covered"] = len(test_cases)
        target["reason"] = f"{prefix}: {', '.join(sorted(mismatch_fields))} ({diffs})"

    verified_count = sum(1 for item in verdicts if item["verdict"] == "Verified")
    failed_count = sum(1 for item in verdicts if item["verdict"] == "Failed")
    has_failures = failed_count > 0 or total_mismatches > 0
    unresolved = has_failures and repair_cycles > 0
    verdict_status = f"Failed (Unresolved after {repair_cycles} repairs)" if unresolved else (
        "Failed" if has_failures else ("Verified" if verified_count else "Untested")
    )
    overall = {
        "verdict": "Failed" if has_failures else ("Verified" if verified_count else "Untested"),
        "verdict_status": verdict_status,
        "unresolved_after_repairs": unresolved,
        "verdict_note": (
            f"{verdict_status} — {total_mismatches} field mismatch(es) remain across {', '.join(sorted(mismatch_fields))}; no replacement should ship."
            if has_failures
            else (
                f"{verified_count} functions verified against COBOL. "
                f"{sum(1 for item in verdicts if item['verdict'] == 'Untested')} untested path(s) need human coverage."
            )
        ),
        "verified": verified_count,
        "failed": failed_count,
        "untested": sum(1 for item in verdicts if item["verdict"] == "Untested"),
        "total": len(verdicts),
        "records_compared": comparison["summary"]["records_compared"],
        "records_matched": comparison["summary"]["records_matched"],
        "field_mismatches": total_mismatches,
        "repair_cycles": repair_cycles,
    }
    return verdicts, overall
