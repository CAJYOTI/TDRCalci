# TDS Calculator — Income-tax Act, 2025 (Tax Year 2026–27)

**Developed by CA Jyoti Asrani (MRN 079966)** · Licensed under the [MIT License](LICENSE).

In-house TDS calculator, compliance engine, bulk Excel processor, and live official rule-sync built on the **Income-tax Act, 2025** (effective 1 April 2026) and **Income-tax Rules, 2026**.

## Features
- **Non-Salary TDS (Section 393)**: Covers `393(1)` Residents, `393(2)` Non-Residents, `393(3)` Winnings, with legacy `1961 Act` cross-references (`194C`, `194J`, `194I`, `194Q`, `194S`, etc.), single & annual thresholds, GST exclusion, senior citizen thresholds, and `Section 397` (no-PAN) rates.
- **Basic Salary TDS Estimator (Section 392)**: New & Old Tax Regimes for TY 2026–27 (₹75,000 standard deduction, ₹12L rebate limit under New Regime, 4% Health & Education Cess).
- **Compliance, Interest & Late Fee**: `Section 398(3)` interest (1% / 1.5% per month or part thereof), `Section 427` (legacy `234E`) ₹200/day late fee capped at TDS, `Rule 218` deposit due dates, and March–April 2026 transition detection.
- **Bulk Excel (`.xlsx`)**: Downloadable template and batch TDS calculation export.
- **Validators**: PAN (with entity-type decoding), TAN, and GSTIN (with mod-36 checksum).
- **Live Web Rule-Sync**: Fetches `incometax.gov.in` & `incometaxindia.gov.in`, diffs against `tds_calci/rules/ty_2026_27.json`, stages changes, and applies only after 1-click approval.

## Quick Start

Double-click `run.bat` (Windows) or run `./run.sh` (macOS/Linux) and press Enter on **Run**.
The launcher sets up whatever is missing: it creates `.venv`, installs the pinned dependencies,
rebuilds a broken environment and moves to a free port if 8000 is taken. If Python 3.12+ is not
installed, `run.bat` asks before installing it with winget for your user account.

```powershell
.
run.bat run        # start the Web UI
.
run.bat test       # offline tests
.
run.bat diagnose   # check the setup
.
run.bat repair     # reinstall dependencies
```

### Optional AI settings

Calculations need no key and work offline. For the AI circular analyzer, either connect a model on
the Rule sync screen, or put these in a `.env` file (git-ignored; read by `run.bat` / `run.sh`):

```
LLM_API_KEY=your-key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

Manual use:

```powershell
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Start the Web UI & FastAPI server
python -m tds_calci.cli serve

# Or use the CLI directly
python -m tds_calci.cli tds --section 393(1)-6(i) --amount 100000
python -m tds_calci.cli salary --gross 1500000 --regime new
python -m tds_calci.cli sync

# Run tests
python -m pytest -v
```

## Licence

Proprietary — Internal use.
