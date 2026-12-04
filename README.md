# TDSCalci: TDS Calculator for the Income-tax Act, 2025 (TY 2026–27)

**Developed by CA Jyoti Asrani (MRN 079966)** · Licensed under the [MIT License](LICENSE).

An in-house TDS calculator, compliance engine, bulk Excel processor and official rule-sync, built on
the **Income-tax Act, 2025** (effective 1 April 2026) and the **Income-tax Rules, 2026**.

## Demo video

[](https://youtu.be/5rR3XJkzeS4)

▶ **[Watch the demo on YouTube](https://youtu.be/5rR3XJkzeS4)**

## Screenshots

|     |     |
| --- | --- |
| ![Nonsalary TDS with split chart](<img width="1280" height="1120" alt="01-payment" src="https://github.com/user-attachments/assets/f97a1559-a785-436e-9c9b-5f1fad323072" />
) | ![Section search](<img width="1280" height="900" alt="02-search" src="https://github.com/user-attachments/assets/b6bb7390-001b-48ee-9327-b5431f689236" />
) |
| **TDS on a payment.** The chart splits one payment into the payee's share, the tax and GST. | **Find any section.** Press `Ctrl K` and type a name or an old section number. |
| ![Salary regimes](<img width="1280" height="1160" alt="06-salary" src="https://github.com/user-attachments/assets/18533a17-56cc-4602-8434-d0ebd8d2ffda" />
) | ![Interest and late fee](<img width="1280" height="959" alt="07-interest" src="https://github.com/user-attachments/assets/f894f13c-fc43-400b-95da-ef17d1299ceb" />
) |
| **Salary TDS.** New and old regimes side by side, with the cheaper one flagged. | **Interest and late fee.** Timeline of due dates and the cost of each delay. |
| ![Bulk Excel result](<img width="1280" height="724" alt="09-bulk-result" src="https://github.com/user-attachments/assets/1157692e-db74-47e2-97f2-7ed22e138c77" />
) | ![PAN and GSTIN check](<img width="1280" height="790" alt="10-id-check" src="https://github.com/user-attachments/assets/723e053a-f6a8-41fc-a0bd-072d788c8210" />
) |
| **Bulk Excel.** Calculates a whole register and downloads the workbook. | **PAN, TAN and GSTIN.** Checks format, state and checksum as you type. |
| ![Rate chart](<img width="1280" height="748" alt="11-rate-chart" src="https://github.com/user-attachments/assets/d2b43e41-819c-4228-8746-4793d98e7073" />
) | ![Rule sync with AI](<img width="1280" height="1377" alt="14-ai-result" src="https://github.com/user-attachments/assets/1c4ad359-652c-4511-9aed-9bd711e30ab7" />
) |
| **Rate chart.** Every rate and threshold, with its official source. | **Rule sync.** Official portal check; AI proposals wait for your approval. |

## Features

- **Non-salary TDS (Section 393):** residents, non-residents and winnings, with legacy 1961 Act codes
  (194C, 194J, 194I, 194Q and others), single and annual thresholds, GST exclusion, senior-citizen
  thresholds and no-PAN rates (Section 397).
- **Salary TDS (Section 392):** new and old regimes for TY 2026–27, including the ₹75,000 and
  ₹50,000 standard deductions, the rebate and 4% health and education cess.
- **Interest, late fee and due dates:** Section 398(3) interest (1% for deduction, 1.5% for deposit),
  Section 427 late fee of ₹200 a day capped at the TDS, Rule 218 deposit deadlines, and detection of
  the 1 April 2026 transition.
- **Bulk Excel:** a downloadable template, batch calculation with automatic catch-up of the annual
  threshold, and a summary sheet per party and section.
- **Identifier checks:** PAN (with holder type), TAN and GSTIN (with state and checksum).
- **Official rule sync:** checks the Income Tax Department pages and stages any change. Nothing
  changes until you approve it.
- **Optional AI analyzer:** reads a circular you paste and proposes rate changes, using any
  OpenAI-compatible service or a local model.
- **Explainable results:** every calculation lists the steps behind it.
- **Works offline:** calculations need no internet and no key.

## Quick start

**Windows:** double-click `run.bat` and press Enter on **Run**.
**macOS / Linux:** run `./run.sh` and press Enter on **Run**.

The launcher sets everything up on first use: it creates an isolated `.venv`, installs the pinned
dependencies, rebuilds a broken environment and uses a free port if 8000 is taken. If Python 3.12 or
newer is missing, `run.bat` asks before installing it with winget, for your user account only.

```powershell
.\run.bat run        # start the web app
.\run.bat test       # offline tests
.\run.bat diagnose   # check the setup
.\run.bat repair     # reinstall dependencies
```

### Command line

```powershell
.\.venv\Scripts\python.exe -m tds_calci.cli tds --section 194C --amount 100000
.\.venv\Scripts\python.exe -m tds_calci.cli salary --gross 1500000 --regime new
.\.venv\Scripts\python.exe -m tds_calci.cli compliance --tds 50000 --deductible-date 2026-04-10 --deduction-date 2026-05-12 --deposit-date 2026-08-20
.\.venv\Scripts\python.exe -m tds_calci.cli validate GSTIN 27AAPFU0939F1ZV
.\.venv\Scripts\python.exe -m tds_calci.cli sync
```

### Optional: AI analyzer settings

Calculations never need a key. To use the AI analyzer, copy `.env.example` to `.env` (git-ignored) and
fill in:

```
LLM_API_KEY=your-key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

Leave `LLM_MODEL` blank and the app picks a model. At every start the app fetches the model list and
tests the connection; the result shows on the Rule sync screen. The key is sent only to `LLM_BASE_URL`.

For a local model, use `LLM_BASE_URL=http://localhost:11434/v1` (Ollama) or
`http://localhost:1234/v1` (LM Studio), with `LLM_API_KEY` left blank.

## Using it as an AI tool

The same engine is available over the [Model Context Protocol](https://modelcontextprotocol.io):

```powershell
.\.venv\Scripts\python.exe -m tds_calci.cli mcp
```

It exposes calculation, identifier-check and rule-sync tools over stdio.

## Testing

```powershell
.\run.bat test
```

The suite covers the engines, the API, the bulk processor, the rule-sync safety checks and the MCP
server. It runs offline. The live portal and AI checks were run by hand and are not yet automated.

## Project layout

| Path | What it is |
| --- | --- |
| `tds_calci/engine/` | Deterministic TDS, salary, compliance and identifier logic |
| `tds_calci/rules/ty_2026_27.json` | The rule table: every rate, threshold and due date, with its section and source |
| `tds_calci/bulk/` | Excel template and batch processing |
| `tds_calci/sync/` | Official portal check, staged updates and AI analyzer |
| `tds_calci/api/` | FastAPI server and the web interface (`static/`) |
| `tds_calci/mcp_server.py` | MCP server for AI agents |
| `docs/demo/` | Demo guide, sample data and screenshot tools |
| `DECISION.md` | Why things are built the way they are |

## Important

This is a prototype. Check every result against the Act and the Rules, and have a qualified
professional review it before filing. Rates and thresholds come from the rule table, which is only as
current as its last verified date. Rule changes found on the official portals are never applied
automatically.

## Licence

Released under the [MIT License](LICENSE). Copyright CA Jyoti Asrani.
