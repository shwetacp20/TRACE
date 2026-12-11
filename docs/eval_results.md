# TRACE Evaluation Results

Reproducible evaluation runs executed against real native GnuCOBOL (`cobc (GnuCOBOL) 3.2.0`, Windows MSYS2 UCRT64) and live Gemini (`gemini-3.5-flash-lite`).

- **Runtime**: `GnuCOBOL 3.2 · native` (`C:\msys64\ucrt64\bin\cobc.EXE`)
- **Model**: `gemini-3.5-flash-lite` (live mode; repeated prompts served from `cache/gemini_cache.json` with `origin: gemini-live`)
- **Baseline prompt**: Same I/O contract (`process_record`, `process_text`) and COBOL record layouts, without `Decimal` or rounding guidance.
- **Verified pipeline**: Rule extraction with COBOL line refs + `Decimal`-only translation + PIC-derived edge records + GnuCOBOL oracle + bounded repair loop (max 3).

## With Demo Fault Injection (`python scripts/evaluate.py`)

| Sample | Baseline Records | Baseline Field Pass Rate | Verified Records | Verified Field Pass Rate | Repair Cycles | Functions (V / F / U) | Runtime |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `interest_tax` | `0/34 records` | `45.0%` | `34/34 records` | `100.0%` | `1` | `6V / 0F / 1U` | `GnuCOBOL 3.2 · native` |
| `payroll` | `11/16 records` | `93.8%` | `16/16 records` | `100.0%` | `1` | `6V / 0F / 0U` | `GnuCOBOL 3.2 · native` |
| `loan_schedule` | `17/17 records` | `100.0%` | `17/17 records` | `100.0%` | `2` | `0V / 0F / 7U` | `GnuCOBOL 3.2 · native` |

## Without Fault Injection (`python scripts/evaluate.py --no-injection`)

| Sample | Baseline Records | Baseline Field Pass Rate | Verified Records | Verified Field Pass Rate | Repair Cycles | Functions (V / F / U) | Runtime |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `interest_tax` | `0/34 records` | `45.0%` | `28/34 records` | `98.2%` | `3` | `5V / 1F / 0U` | `GnuCOBOL 3.2 · native` |
| `payroll` | `11/16 records` | `93.8%` | `16/16 records` | `100.0%` | `3` | `6V / 0F / 0U` | `GnuCOBOL 3.2 · native` |
| `loan_schedule` | `17/17 records` | `100.0%` | `17/17 records` | `100.0%` | `2` | `9V / 0F / 2U` | `GnuCOBOL 3.2 · native` |

> **Unresolved mismatch note:** In the `--no-injection` run on `interest_tax`, 6 field mismatches remained after 3 repair cycles (`interest` on `ER` rows where COBOL retains intermediate interest), so the run is explicitly marked `Failed (Unresolved after 3 repairs)` (`5V / 1F / 0U`).
