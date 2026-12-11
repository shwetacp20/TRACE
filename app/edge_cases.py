from __future__ import annotations

from decimal import Decimal

from .cobol_parser import layouts_or_defaults, update_field


def _field_map(layout: dict) -> dict:
    return {field["normalized_name"]: field for field in layout["fields"]}


def _build_record(base: str, layout: dict, values: dict) -> str:
    record = base.rstrip("\r\n").ljust(layout["size"])[: layout["size"]]
    fields = _field_map(layout)
    for name, value in values.items():
        if name in fields:
            record = update_field(record, fields[name], value)
    if len(record) < layout["size"]:
        record = record.ljust(layout["size"])
    elif len(record) > layout["size"]:
        record = record[: layout["size"]]
    return record


def _sample_cases(input_text: str, layout: dict) -> list[dict]:
    records = input_text.splitlines()
    cases = []
    for index, record in enumerate(records, start=1):
        padded = record.ljust(layout["size"])[: layout["size"]]
        acct = padded[0:8].strip() or "(blank)"
        cases.append(
            {
                "id": f"sample-{index:02d}",
                "label": f"Sample {index:02d} · {acct}",
                "input_id": acct,
                "source": "sample",
                "category": "seed",
                "record": padded,
                "rationale": "Uploaded sample record. Seeds baseline behavior and error paths.",
                "derived_from": [],
            }
        )
    return cases


def _payroll_specs(fields: dict, pic_ref) -> list[dict]:
    hours_f = fields.get("hours", {})
    rate_f = fields.get("rate", {})
    bonus_f = fields.get("bonus_pct", {})
    adj_f = fields.get("adjustment", {})
    id_f = fields.get("emp_id", {})
    return [
        {
            "id": "edge-truncation-gross",
            "label": "Non-ROUNDED gross truncation",
            "category": "rounding",
            "values": {"emp_id": "EDGE0001", "emp_name": "GROSS TRUNCATE", "hours": "10.33", "rate": "15.33", "bonus_pct": "3.33", "adjustment": "0.00"},
            "rationale": "10.33 * 15.33 = 158.3589 must truncate to 158.35 without ROUNDED.",
            "derived_from": [pic_ref(hours_f), pic_ref(rate_f)],
        },
        {
            "id": "edge-half-cent-truncate",
            "label": "Half-cent non-ROUNDED tie",
            "category": "rounding",
            "values": {"emp_id": "EDGE0002", "emp_name": "HALF CENT TRUNC", "hours": "1.00", "rate": "10.05", "bonus_pct": "5.00", "adjustment": "0.00"},
            "rationale": "10.05 * 5% = 0.5025 and 10.10 * 5% = 0.505; non-ROUNDED COMPUTE must truncate rather than round half-up.",
            "derived_from": [pic_ref(rate_f), pic_ref(bonus_f)],
        },
        {
            "id": "edge-signed-neg-net",
            "label": "Negative net pay (S9(5)V99)",
            "category": "boundary",
            "values": {"emp_id": "EDGE0003", "emp_name": "NEGATIVE NET", "hours": "10.00", "rate": "10.00", "bonus_pct": "0.00", "adjustment": "-500.00"},
            "rationale": "Signed adjustment -500.00 exceeds 100.00 gross, producing negative OUT-NET-PAY (-400.00).",
            "derived_from": [pic_ref(adj_f)],
        },
        {
            "id": "edge-signed-fraction",
            "label": "Signed deduction with cents",
            "category": "boundary",
            "values": {"emp_id": "EDGE0004", "emp_name": "SIGNED CENTS", "hours": "40.00", "rate": "25.00", "bonus_pct": "2.50", "adjustment": "-123.45"},
            "rationale": "Exercises negative PIC S9(5)V99 overpunch with non-zero cents.",
            "derived_from": [pic_ref(adj_f)],
        },
        {
            "id": "edge-gross-overflow",
            "label": "PIC 9(5)V99 gross overflow",
            "category": "boundary",
            "values": {"emp_id": "EDGE0005", "emp_name": "GROSS OVERFLOW", "hours": "250.00", "rate": "500.00", "bonus_pct": "10.00", "adjustment": "0.00"},
            "rationale": "250.00 * 500.00 = 125000.00 exceeds PIC 9(5)V99 (99999.99) and truncates high-order digit to 25000.00.",
            "derived_from": [pic_ref(hours_f), pic_ref(rate_f)],
        },
        {
            "id": "edge-zero-hours",
            "label": "Zero hours boundary",
            "category": "boundary",
            "values": {"emp_id": "EDGE0006", "emp_name": "ZERO HOURS", "hours": "0.00", "rate": "50.00", "bonus_pct": "5.00", "adjustment": "25.00"},
            "rationale": "Zero hours yields zero gross/bonus and net equal to positive signed adjustment.",
            "derived_from": [pic_ref(hours_f), pic_ref(adj_f)],
        },
        {
            "id": "edge-hours-over-limit",
            "label": "Hours > 300 rejected",
            "category": "error",
            "values": {"emp_id": "EDGE0007", "emp_name": "OVER HOURS", "hours": "300.01", "rate": "20.00", "bonus_pct": "5.00", "adjustment": "0.00"},
            "rationale": "300.01 exceeds maximum 300.00 hours and must emit ER with error code 2.",
            "derived_from": [pic_ref(hours_f)],
        },
        {
            "id": "edge-blank-emp-id",
            "label": "Blank employee ID rejected",
            "category": "error",
            "values": {"emp_id": "", "emp_name": "BLANK EMP", "hours": "40.00", "rate": "20.00", "bonus_pct": "0.00", "adjustment": "0.00"},
            "rationale": "Blank IN-EMP-ID must emit ER with error code 1.",
            "derived_from": [pic_ref(id_f)],
        },
    ]


def _loan_specs(fields: dict, pic_ref) -> list[dict]:
    principal_f = fields.get("principal", {})
    rate_f = fields.get("annual_rate", {})
    term_f = fields.get("term_months", {})
    date_f = fields.get("start_date", {})
    fee_f = fields.get("fee_code", {})
    return [
        {
            "id": "edge-half-cent-rounded",
            "label": "ROUNDED vs truncated fee",
            "category": "rounding",
            "values": {"loan_id": "EDGE0001", "borrower": "ROUNDED VS TRUNC", "principal": "101.00", "annual_rate": "4.5000", "term_months": "12", "start_date": "20240115", "fee_code": "1"},
            "rationale": "Monthly interest 0.37875 rounds half-up to 0.38; 1.25% fee 1.2625 truncates to 1.26.",
            "derived_from": [pic_ref(principal_f), pic_ref(rate_f), pic_ref(fee_f)],
        },
        {
            "id": "edge-half-cent-tie",
            "label": "Exact half-cent interest tie",
            "category": "rounding",
            "values": {"loan_id": "EDGE0002", "borrower": "HALF CENT TIE", "principal": "100.00", "annual_rate": "0.0600", "term_months": "1", "start_date": "20240115", "fee_code": "0"},
            "rationale": "100.00 * 0.06% / 12 = 0.005 rounds half-up to 0.01.",
            "derived_from": [pic_ref(principal_f), pic_ref(rate_f)],
        },
        {
            "id": "edge-leap-jan-clamp",
            "label": "Leap-year Jan 31 clamp",
            "category": "date",
            "values": {"loan_id": "EDGE0003", "borrower": "LEAP JAN CLAMP", "principal": "1000.00", "annual_rate": "5.0000", "term_months": "12", "start_date": "20240131", "fee_code": "1"},
            "rationale": "2024-01-31 + 1 month must clamp to 2024-02-29 (leap year).",
            "derived_from": [pic_ref(date_f)],
        },
        {
            "id": "edge-nonleap-jan-clamp",
            "label": "Non-leap Jan 31 clamp",
            "category": "date",
            "values": {"loan_id": "EDGE0004", "borrower": "NONLEAP CLAMP", "principal": "1000.00", "annual_rate": "5.0000", "term_months": "12", "start_date": "20230131", "fee_code": "1"},
            "rationale": "2023-01-31 + 1 month must clamp to 2023-02-28.",
            "derived_from": [pic_ref(date_f)],
        },
        {
            "id": "edge-leap-day-maturity",
            "label": "Leap day + 12 months",
            "category": "date",
            "values": {"loan_id": "EDGE0005", "borrower": "LEAP DAY MAT", "principal": "5000.00", "annual_rate": "5.2500", "term_months": "12", "start_date": "20240229", "fee_code": "2"},
            "rationale": "2024-02-29 + 12 months must clamp to 2025-02-28.",
            "derived_from": [pic_ref(date_f), pic_ref(term_f)],
        },
        {
            "id": "edge-invalid-leap-day",
            "label": "Invalid leap day rejected",
            "category": "error",
            "values": {"loan_id": "EDGE0006", "borrower": "BAD LEAP DAY", "principal": "1000.00", "annual_rate": "4.0000", "term_months": "12", "start_date": "20230229", "fee_code": "0"},
            "rationale": "2023 is not a leap year; must emit ER with error code 3.",
            "derived_from": [pic_ref(date_f)],
        },
        {
            "id": "edge-zero-term",
            "label": "Zero term rejected",
            "category": "error",
            "values": {"loan_id": "EDGE0007", "borrower": "ZERO TERM", "principal": "1000.00", "annual_rate": "5.0000", "term_months": "0", "start_date": "20240615", "fee_code": "0"},
            "rationale": "Term 0 is outside 1..360; must emit ER with error code 2.",
            "derived_from": [pic_ref(term_f)],
        },
        {
            "id": "edge-invalid-fee-code",
            "label": "Invalid fee code rejected",
            "category": "error",
            "values": {"loan_id": "EDGE0008", "borrower": "BAD FEE CODE", "principal": "1000.00", "annual_rate": "5.0000", "term_months": "12", "start_date": "20240615", "fee_code": "9"},
            "rationale": "Fee code 9 is outside 0..2; must emit ER with error code 4.",
            "derived_from": [pic_ref(fee_f)],
        },
        {
            "id": "edge-max-term-clamp",
            "label": "360-month maturity clamp",
            "category": "boundary",
            "values": {"loan_id": "EDGE0009", "borrower": "MAX TERM CLAMP", "principal": "25000.00", "annual_rate": "6.0000", "term_months": "360", "start_date": "20240131", "fee_code": "2"},
            "rationale": "30-year term from 2024-01-31 clamps first due to 2024-02-29 and maturity to 2054-01-31.",
            "derived_from": [pic_ref(term_f), pic_ref(date_f)],
        },
    ]


def generate_edge_cases(cobol: str, input_text: str) -> dict:
    """Derive additional records from PIC widths and the COBOL rules.

    These are deterministic and auditable: each edge case records the PIC
    clause and boundary it came from. Gemini is not trusted to invent the
    test oracle.
    """
    layouts = layouts_or_defaults(cobol)
    input_layout = layouts["input"]
    fields = _field_map(input_layout)
    sample_records = input_text.splitlines()
    if sample_records:
        base = sample_records[0].rstrip("\r\n").ljust(input_layout["size"])[: input_layout["size"]]
    else:
        base = " " * input_layout["size"]

    principal_field = fields.get("principal", {})
    rate_field = fields.get("rate", {})
    term_field = fields.get("term_months", {})
    date_field = fields.get("start_date", {})
    tax_field = fields.get("tax_code", {})
    acct_field = fields.get("acct_id", {})
    name_field = fields.get("customer", {})

    def pic_ref(field: dict) -> str:
        if not field:
            return "input layout"
        return f"{field['name']} PIC {field['pic']} (bytes {field['offset'] + 1}-{field['end']})"

    specifications = [
        {
            "id": "edge-half-cent-interest",
            "label": "Half-cent interest tie",
            "category": "rounding",
            "values": {"acct_id": "EDGE0001", "customer": "HALF CENT INTEREST", "principal": "100.00", "rate": "0.0600", "term_months": "1", "start_date": "20240115", "tax_code": "0"},
            "rationale": "100.00 × 0.06% × 1/12 = 0.005 exactly. COBOL ROUNDED goes half-up to 0.01; Python banker's rounding would produce 0.00.",
            "derived_from": [pic_ref(principal_field), pic_ref(rate_field), "R3 rounding rule"],
        },
        {
            "id": "edge-half-cent-tax",
            "label": "Half-cent tax tie",
            "category": "rounding",
            "values": {"acct_id": "EDGE0002", "customer": "HALF CENT TAX", "principal": "2000.00", "rate": "0.3000", "term_months": "1", "start_date": "20240115", "tax_code": "1"},
            "rationale": "Interest is exactly 0.50 and 5% withholding is 0.025. Half-up yields 0.03; half-even yields 0.02.",
            "derived_from": [pic_ref(principal_field), pic_ref(rate_field), pic_ref(tax_field), "R4 rounding rule"],
        },
        {
            "id": "edge-leap-valid",
            "label": "Leap day maturity",
            "category": "date",
            "values": {"acct_id": "EDGE0003", "customer": "LEAP DAY VALID", "principal": "5000.00", "rate": "4.0000", "term_months": "12", "start_date": "20240229", "tax_code": "2"},
            "rationale": "29 Feb 2024 is valid and adding 12 months must clamp to 28 Feb 2025.",
            "derived_from": [pic_ref(date_field), "R2 leap-year rule", "R5 month clamp"],
        },
        {
            "id": "edge-leap-invalid",
            "label": "Invalid leap day",
            "category": "date",
            "values": {"acct_id": "EDGE0004", "customer": "INVALID LEAP DAY", "principal": "5000.00", "rate": "4.0000", "term_months": "12", "start_date": "20230229", "tax_code": "1"},
            "rationale": "2023 is not a leap year. The legacy program must emit ER with error code 2.",
            "derived_from": [pic_ref(date_field), "R2 leap-year rule"],
        },
        {
            "id": "edge-jan-clamp",
            "label": "January month-end clamp",
            "category": "date",
            "values": {"acct_id": "EDGE0005", "customer": "JAN MONTH END", "principal": "8800.00", "rate": "2.7500", "term_months": "1", "start_date": "20240131", "tax_code": "1"},
            "rationale": "31 Jan + 1 month has no 31 Feb, so maturity must clamp to 29 Feb 2024.",
            "derived_from": [pic_ref(date_field), "R5 destination month end"],
        },
        {
            "id": "edge-aug-clamp",
            "label": "August to September clamp",
            "category": "date",
            "values": {"acct_id": "EDGE0006", "customer": "AUG MONTH END", "principal": "12000.00", "rate": "3.0000", "term_months": "1", "start_date": "20240831", "tax_code": "3"},
            "rationale": "31 Aug + 1 month must clamp to 30 Sep, a 30-day destination month.",
            "derived_from": [pic_ref(date_field), "R5 destination month end"],
        },
        {
            "id": "edge-year-clamp",
            "label": "Year-end + 2 months",
            "category": "date",
            "values": {"acct_id": "EDGE0007", "customer": "YEAR END CLAMP", "principal": "15000.00", "rate": "1.9900", "term_months": "2", "start_date": "20231231", "tax_code": "2"},
            "rationale": "31 Dec + 2 months must land on 29 Feb 2024, not 2 Mar or 31 Feb.",
            "derived_from": [pic_ref(date_field), "R2 leap-year rule", "R5 month clamp"],
        },
        {
            "id": "edge-zero-principal",
            "label": "Zero principal",
            "category": "boundary",
            "values": {"acct_id": "EDGE0008", "customer": "ZERO PRINCIPAL", "principal": "0.00", "rate": "5.0000", "term_months": "12", "start_date": "20240101", "tax_code": "0"},
            "rationale": "Zero is the lower bound of PIC 9(7)V99. It must still produce a valid OK row with zero money.",
            "derived_from": [pic_ref(principal_field)],
        },
        {
            "id": "edge-max-principal",
            "label": "Maximum principal & term",
            "category": "boundary",
            "values": {"acct_id": "EDGE0009", "customer": "MAX PRINCIPAL", "principal": "9999999.99", "rate": "50.0000", "term_months": "360", "start_date": "20241231", "tax_code": "2"},
            "rationale": "Upper bounds of PIC 9(7)V99 and business term 360 exercise output width near 9(9)V99 capacity.",
            "derived_from": [pic_ref(principal_field), pic_ref(term_field), "R1 term limit", "R3"],
        },
        {
            "id": "edge-min-rate",
            "label": "Minimum non-zero rate",
            "category": "boundary",
            "values": {"acct_id": "EDGE0010", "customer": "MIN RATE", "principal": "9999999.99", "rate": "0.0001", "term_months": "1", "start_date": "20240101", "tax_code": "0"},
            "rationale": "Smallest positive rate representable by PIC 9(3)V9999 rounds to zero cents.",
            "derived_from": [pic_ref(rate_field), "R3"],
        },
        {
            "id": "edge-max-rate",
            "label": "Maximum allowed rate",
            "category": "boundary",
            "values": {"acct_id": "EDGE0011", "customer": "MAX RATE", "principal": "1.00", "rate": "500.0000", "term_months": "1", "start_date": "20240101", "tax_code": "1"},
            "rationale": "Rate exactly 500 is accepted by R1; 500.0001 is rejected. This pins the inclusive boundary.",
            "derived_from": [pic_ref(rate_field), "R1 rate limit"],
        },
        {
            "id": "edge-term-zero",
            "label": "Zero term rejected",
            "category": "error",
            "values": {"acct_id": "EDGE0012", "customer": "ZERO TERM", "principal": "1000.00", "rate": "5.0000", "term_months": "0", "start_date": "20240101", "tax_code": "1"},
            "rationale": "R1 accepts only 1..360 months. Zero must produce ER / error code 3.",
            "derived_from": [pic_ref(term_field), "R1 term limit"],
        },
        {
            "id": "edge-rate-over",
            "label": "Rate just over limit",
            "category": "error",
            "values": {"acct_id": "EDGE0013", "customer": "RATE OVER LIMIT", "principal": "1000.00", "rate": "500.0001", "term_months": "12", "start_date": "20240101", "tax_code": "1"},
            "rationale": "A single unit in the fourth decimal must trip the >500 rejection.",
            "derived_from": [pic_ref(rate_field), "R1 rate limit"],
        },
        {
            "id": "edge-invalid-date",
            "label": "Month 13 rejected",
            "category": "error",
            "values": {"acct_id": "EDGE0014", "customer": "INVALID MONTH", "principal": "1000.00", "rate": "5.0000", "term_months": "12", "start_date": "20241301", "tax_code": "1"},
            "rationale": "The PIC 9(8) field contains only digits, so month 13 must be caught semantically as error code 2.",
            "derived_from": [pic_ref(date_field), "R2 month range"],
        },
        {
            "id": "edge-invalid-tax",
            "label": "Unknown tax code",
            "category": "error",
            "values": {"acct_id": "EDGE0015", "customer": "UNKNOWN TAX CODE", "principal": "1000.00", "rate": "5.0000", "term_months": "12", "start_date": "20240101", "tax_code": "9"},
            "rationale": "Code 9 is outside the 0..3 schedule. Legacy computes interest first, zeroes tax/net, and preserves the computed interest in the ER row.",
            "derived_from": [pic_ref(tax_field), "R4 tax schedule"],
        },
        {
            "id": "edge-term-max",
            "label": "Maximum 360-month term",
            "category": "boundary",
            "values": {"acct_id": "EDGE0016", "customer": "MAX TERM", "principal": "25000.00", "rate": "8.0000", "term_months": "360", "start_date": "20240131", "tax_code": "2"},
            "rationale": "Thirty-year maturity crosses ten Februarys and must retain the month-end clamp.",
            "derived_from": [pic_ref(term_field), "R5"],
        },
        {
            "id": "edge-april-clamp",
            "label": "30-day destination clamp",
            "category": "date",
            "values": {"acct_id": "EDGE0017", "customer": "APRIL CLAMP", "principal": "3000.00", "rate": "6.5000", "term_months": "1", "start_date": "20240331", "tax_code": "3"},
            "rationale": "31 Mar + 1 month must clamp to 30 Apr.",
            "derived_from": [pic_ref(date_field), "R5 destination month end"],
        },
        {
            "id": "edge-tiny-interest",
            "label": "Sub-cent interest",
            "category": "rounding",
            "values": {"acct_id": "EDGE0018", "customer": "TINY INTEREST", "principal": "1.00", "rate": "0.0100", "term_months": "1", "start_date": "20240101", "tax_code": "0"},
            "rationale": "0.0000083 interest must round down to 0.00, verifying nearby tie behavior.",
            "derived_from": [pic_ref(principal_field), pic_ref(rate_field), "R3"],
        },
    ]

    if "emp_id" in fields and "adjustment" in fields:
        specifications = _payroll_specs(fields, pic_ref)
    elif "loan_id" in fields and "fee_code" in fields:
        specifications = _loan_specs(fields, pic_ref)

    sample_cases = _sample_cases(input_text, input_layout)
    edge_cases = []
    for spec in specifications:
        record = _build_record(base, input_layout, spec["values"])
        input_id = (
            spec["values"].get("acct_id")
            or spec["values"].get("emp_id")
            or spec["values"].get("loan_id")
            or ""
        )
        edge_cases.append(
            {
                "id": spec["id"],
                "label": spec["label"],
                "input_id": input_id,
                "source": "edge",
                "category": spec["category"],
                "record": record,
                "rationale": spec["rationale"],
                "derived_from": spec["derived_from"],
            }
        )

    return {
        "layouts": layouts,
        "sample_cases": sample_cases,
        "edge_cases": edge_cases,
        "all_cases": sample_cases + edge_cases,
        "edge_count": len(edge_cases),
        "summary": {
            "rounding": sum(1 for item in edge_cases if item["category"] == "rounding"),
            "date": sum(1 for item in edge_cases if item["category"] == "date"),
            "boundary": sum(1 for item in edge_cases if item["category"] == "boundary"),
            "error": sum(1 for item in edge_cases if item["category"] == "error"),
        },
    }
