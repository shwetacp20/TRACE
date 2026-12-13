from app.comparator import build_verdicts
from app.python_runtime import run_python_module


def _comparison(mismatches=None):
    mismatches = mismatches or []
    return {
        "mismatches": mismatches,
        "summary": {
            "field_mismatches": len(mismatches),
            "records_compared": 1,
            "records_matched": 0 if mismatches else 1,
        },
    }


def test_empty_output_fields_with_executed_lines_and_matches_is_verified():
    functions = [{"name": "calculate", "start": 1, "end": 3, "output_fields": []}]

    verdicts, _ = build_verdicts(
        functions,
        _comparison(),
        [{"id": "case-1"}],
        executed_lines=[2],
    )

    assert verdicts[0]["verdict"] == "Verified"
    assert verdicts[0]["records_covered"] == 1


def test_description_does_not_hide_failure_when_function_lines_ran():
    functions = [
        {
            "name": "calculate",
            "start": 1,
            "end": 3,
            "output_fields": [],
            "description": "never invoked",
        }
    ]
    mismatch = {"index": 1, "field": "amount", "cobol_display": "10", "python_display": "9"}

    verdicts, _ = build_verdicts(
        functions,
        _comparison([mismatch]),
        [{"id": "case-1"}],
        executed_lines=[2],
    )

    assert verdicts[0]["verdict"] == "Failed"


def test_empty_output_fields_without_executed_lines_is_untested():
    functions = [{"name": "calculate", "start": 1, "end": 3, "output_fields": []}]

    verdicts, _ = build_verdicts(
        functions,
        _comparison(),
        [{"id": "case-1"}],
        executed_lines=[],
    )

    assert verdicts[0]["verdict"] == "Untested"


def test_python_runner_returns_executed_module_lines(tmp_path):
    result = run_python_module(
        "def process_record(line):\n    value = line.strip()\n    return value\n",
        "record\n",
        tmp_path,
    )

    assert result["ok"]
    assert 2 in result["executed_lines"]
    assert 3 in result["executed_lines"]
