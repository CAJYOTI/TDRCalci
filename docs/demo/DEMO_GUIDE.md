# TDSCalci demo guide

How to start fresh and present TDSCalci to someone, in about 10 minutes. Every screenshot was taken
from the running app with the demo data below. Pink numbers on a screenshot match the table under it.

> All parties and PANs in the demo files are made up. The test circular is **not** a real
> notification.

## 1. Start from a clean state

### On your own computer

1. Close any TDSCalci window that is still running.
2. Check the setup and run the tests:

   ```powershell
   .\run.bat diagnose
   ```

   ```powershell
   .\run.bat test
   ```

3. Present in a **private window** (`Ctrl+Shift+N` in Chrome or Edge). The saved register, theme and
   last chosen section start empty there.

For a completely fresh install, this deletes `.venv` and rebuilds it. It needs internet, so do it
the day before:

```powershell
.\run.bat --rebuild
```

### On another computer

Copy the project without your environment, logs or `.env` (which may hold your API key):

```powershell
robocopy . "$env:TEMP\TDSCalci-demo" /E /XD .venv logs .git __pycache__ .pytest_cache /XF .env
```

```powershell
Compress-Archive -Path "$env:TEMP\TDSCalci-demo\*" -DestinationPath "$env:USERPROFILE\Desktop\TDSCalci-demo.zip" -Force
```

Unzip it there and double-click `run.bat`. It creates `.venv` and installs everything. The first run
needs internet. If Python 3.12 or newer is missing, it asks before installing it with winget.

## 2. Start the app

Double-click `run.bat`. When the menu appears, press `Enter`.

```text
+- TDSCalci -------------------------------------------------------------+
| > 1  Run         serve at http://127.0.0.1:8000                        |
|   2  Test        offline test suite                                    |
|   3  Test all    offline + live tests (network, keys)                  |
|   4  Diagnose    preflight: python, packages, port, folders, .env      |
|   5  Repair      reinstall dependencies                                |
|   6  Ports       who is using port 8000                                |
|   7  Logs        recent launcher runs and the latest log               |
+- Up/Down move - Enter run - 1-9 jump - q quit -------------------------+
```

The browser opens by itself. If port 8000 is taken, the window shows which port is used instead.

## 3. Optional: connect an AI model

Only the circular analyzer needs this. Everything else works without a key.

1. Open the `.env` file in the project folder (`run.bat` creates it if missing):

   ```powershell
   notepad .env
   ```

2. Fill in three lines:

   | Line | What to put |
   |---|---|
   | `LLM_API_KEY=` | Your key |
   | `LLM_BASE_URL=` | The service address, for example `https://integrate.api.nvidia.com/v1` |
   | `LLM_MODEL=` | A model name, or blank to let the app choose |

3. Save, then start the app again.

At every start the app fetches the model list from `LLM_BASE_URL`, selects `LLM_MODEL` and sends it a
short test message. The result is printed in the launcher window and shown on the **Rule sync**
screen, with the fetched models in the drop-down:

| Message | Meaning |
|---|---|
| `AI startup check: ok` | Ready. The screen says "Tested at startup". |
| `AI startup check: failed` | The reason follows, for example a rejected key. Calculations still work. |
| `AI startup check: not_configured` | `.env` is blank. Nothing is sent anywhere. |

The saved key is sent only to the address in `LLM_BASE_URL`. With a cloud service, the text you
analyze leaves your computer. Never show `.env` on screen while presenting, and never send it to
anyone.

## 4. The walkthrough

### 4.1 A contractor payment with GST

Choose **194C**, date `15-04-2026`, gross `118000`, GST `18000`.

![Payment screen with the split chart](screenshots/01-payment.png)

| # | What it is | What to say |
|---|---|---|
| 1 | Nature of payment | "Click here, or press Ctrl K, and type the old or new section." |
| 2 | Gross amount | "The result updates as I type. There is no calculate button." |
| 3 | GST shown separately | "TDS is not charged on this part." |
| 4 | TDS to deduct | "₹2,000: 2% of the ₹1,00,000 taxable value." |
| 5 | Split chart (a Sankey diagram) | "One payment splits into the payee's share, the tax and GST." |
| 6 | Amount cards | "₹1,16,000 to the payee and ₹2,000 to the government." |
| 7 | Threshold bars | "How far past the legal threshold this payment is." |
| 8 | Save, copy, print | "Keep it, paste it into a mail, or print the working." |

Ribbon thickness follows the amount, but very small strands have a minimum width so they stay visible.

### 4.2 Find any section

Press `Ctrl K` and type `rent`.

![Section search](screenshots/02-search.png)

| # | What it is |
|---|---|
| 1 | Search by words, new code or old number |
| 2 | Matching sections with their rates; arrow keys and Enter select |

### 4.3 Below the threshold

Keep 194C, set GST to `0` and gross to `20000`.

![Below threshold](screenshots/03-below-threshold.png)

| # | What it is |
|---|---|
| 1 | "No deduction needed" |
| 2 | How much room is left before TDS applies |

### 4.4 Payee without PAN

Set gross to `50000` and switch off **Valid PAN available**.

![No PAN](screenshots/04-no-pan.png)

| # | What it is |
|---|---|
| 1 | The PAN switch |
| 2 | The higher rate is flagged: 20% |
| 3 | TDS becomes ₹10,000 |

Switch PAN back on before you continue.

### 4.5 Keep a register

Set gross `118000`, GST `18000`, then press **Save to register**.

![Register](screenshots/05-register.png)

| # | What it is |
|---|---|
| 1 | Saves the current calculation |
| 2 | The register, kept only in this browser |
| 3 | Download it as CSV |

### 4.6 Salary: compare both regimes

Open **Salary** and enter `1500000`.

![Salary comparison](screenshots/06-salary.png)

| # | What it is | Expected |
|---|---|---|
| 1 | Annual gross salary | ₹15,00,000 |
| 2 | Slider, to show it live | |
| 3 | Both regimes | New ₹8,125 a month, old ₹21,450; the new one saves ₹1,59,900 a year |
| 4 | Salary to tax, step by step | |

### 4.7 Late deduction and late deposit

Open **Interest and fee**: TDS `50000`, deductible `10-04-2026`, deducted `12-05-2026`, deposited
`20-08-2026`, return due `31-07-2026`, filed `25-08-2026`.

![Interest and late fee](screenshots/07-interest.png)

| # | What it is | Expected |
|---|---|---|
| 1 | The dates | |
| 2 | Total to pay | ₹59,000 |
| 3 | Timeline of what happened and what was due | Deposit was due 7 June 2026 |
| 4 | Cost of each delay | ₹1,000 deduction, ₹3,000 deposit, ₹5,000 return fee |

### 4.8 A whole register at once

Open **Bulk Excel** and drop in [`data/demo_register.xlsx`](data/demo_register.xlsx).

![Bulk file chosen](screenshots/08-bulk-ready.png)

| # | What it is |
|---|---|
| 1 | Drop zone with the chosen file |
| 2 | Calculate and download |
| 3 | Blank template for real work |

![Bulk result](screenshots/09-bulk-result.png)

| # | What it is | Expected |
|---|---|---|
| 1 | Total TDS | ₹27,070 |
| 2 | Totals | ₹4,15,000 gross, 8 rows calculated, 1 error (intentional) |

Open the downloaded workbook and show these rows:

| Party | Section | Rate | TDS | Why it matters |
|---|---|---|---|---|
| DEMO Contractor Pvt Ltd | 194C | 2% | 2,000 | GST left out of the taxable value |
| DEMO Painter (April to June) | 194C | 0% | 0 | Each payment below the limits |
| DEMO Painter (July) | 194C | 1% | 1,070 | Annual limit crossed, earlier payments caught up |
| DEMO Consultant | 194J(b) | 10% | 8,000 | Professional fees |
| DEMO Landlord | 194I(b) | 10% | 6,000 | Monthly rent above the limit |
| DEMO Vendor Without PAN | 194C | 20% | 10,000 | Higher rate without PAN |
| DEMO Wrong Section Row | 194Z | | | Marked `ERROR`, not silently skipped |

The second sheet, `Party_Section_Summary`, totals tax by party and section.

### 4.9 PAN, TAN and GSTIN

Open **ID check** and type `27AAPFU0939F1ZV`. For a PAN, try `AABCA1234C`.

![GSTIN check](screenshots/10-id-check.png)

| # | What it is |
|---|---|
| 1 | Detects the type, or choose it |
| 2 | Type or paste the number |
| 3 | Each group of characters, colour coded |
| 4 | Valid, holder type, state and embedded PAN |

This checks format and checksum. It does not confirm that the number is registered.

### 4.10 Rate chart

Open **Rate chart** and type `rent`.

![Rate chart](screenshots/11-rate-chart.png)

| # | What it is |
|---|---|
| 1 | Search |
| 2 | Rate, threshold and return form from the active rule table |
| 3 | Jump to the calculator with this section |

### 4.11 Rule sync

Open **Rule sync** and press **Check portals now**. This needs internet.

![Rule sync](screenshots/12-rule-sync.png)

| # | What it is |
|---|---|
| 1 | Reads the official Income Tax Department pages |
| 2 | Result for each source |
| 3 | AI connection |
| 4 | Paste a circular for analysis |

To show the analyzer, paste [`data/demo_circular_TEST.txt`](data/demo_circular_TEST.txt).

> **Do not press "Approve and apply changes" for the test circular.** It would write a false rate
> into your rule table.

Then press **Analyze and stage**.

![AI proposal waiting for approval](screenshots/14-ai-result.png)

| # | What it is |
|---|---|
| 1 | Changes were detected |
| 2 | The rule, its current value and the proposed value, with the model's reason |
| 3 | The approval button. **Leave it alone in a demo** |

Models differ: another one may word its reason differently, or its proposal may be rejected as
malformed. Nothing changes without approval.

### 4.12 On a phone-sized screen

In the browser, press `F12`, then `Ctrl+Shift+M`.

![Phone view](screenshots/13-phone.png)

| # | What it is |
|---|---|
| 1 | The TDS amount stays visible while typing |
| 2 | Bottom navigation |

The server listens only on your own computer, so a real phone cannot open it.

## 5. Show the command line (optional)

```powershell
.\.venv\Scripts\python.exe -m tds_calci.cli tds --section 194C --amount 100000
```

```powershell
.\.venv\Scripts\python.exe -m tds_calci.cli salary --gross 1500000 --regime new
```

```powershell
.\.venv\Scripts\python.exe -m tds_calci.cli validate GSTIN 27AAPFU0939F1ZV
```

AI agents can use the same engine through the MCP server: `-m tds_calci.cli mcp`.

## 6. Say these honestly if asked

- It is a prototype. A qualified professional should check results before filing.
- Without AI, the portal check compares only the two interest rates. "Up to date" does not confirm
  section rates or thresholds.
- The salary figure is an estimate from the inputs shown.
- Fonts load from Google; offline, the app uses system fonts.
- Not yet tried: macOS, Linux, Firefox, Safari and real phones.

## 7. If something goes wrong

| Problem | Fix |
|---|---|
| App does not start | `.\run.bat diagnose`, then `.\run.bat repair` |
| Page looks old | `Ctrl+F5` |
| "Server is not reachable" | The launcher window was closed; start `run.bat` again |
| Portal check fails | No internet, or the portal is down. Calculations still work |
| AI startup check fails | Check the key and base URL in `.env`, then restart |
| Local model is slow the first time | It is loading; allow a few minutes |

## 8. After the demo

1. Close the private window. The register and settings go with it.
2. Close the launcher window to stop the server.
3. If you analyzed the test circular, press **Check portals now** once so the test result is replaced.

## Rebuilding this guide's files

```powershell
.\.venv\Scripts\python.exe docs/demo/make_demo_data.py
```

```powershell
.\.venv\Scripts\python.exe docs/demo/capture_screenshots.py
```

The second command needs Chrome or Edge and internet, and uses ports 8770 and 9333.
