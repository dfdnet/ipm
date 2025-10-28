# case1 — Selenium + Google Sheets

Selenium-based collector using undetected-chromedriver. It reads the public counter from https://iranopasmigirim.com/fa, handles Cloudflare with temporary Chrome profiles, and writes results to Google Sheets. The polling interval is read from cell A1.

## What it does

- Rotates a temporary Chrome user-data directory every attempt to avoid detection and prevent disk bloat (auto-cleans old profiles).
- Tries to bypass Cloudflare/Turnstile automatically with short waits and optional refresh.
- Extracts the counter text via XPath and converts Persian/Arabic digits when writing.
- Appends rows to Google Sheets: timestamp in column H and value in column I, after a starting row.
- Optionally saves the last page HTML snapshot for troubleshooting.

## Files

- `src/extractor.py` — main script.
- `src/analysis.ipynb` — notebook for exploration.
- `data/ipm2.xlsx`, `data/ipm1-simplified.xlsx`, `data/ipm2-simplified.xlsx` — sample spreadsheets.

## Requirements

- Python 3.10+
- Google Chrome/Chromium installed
- A Google Cloud service account JSON with access to your target spreadsheet

Python packages:

```bash
pip install undetected-chromedriver selenium gspread google-auth arabic-reshaper python-bidi
```

## Configure

Open `src/extractor.py` and set:

- `SERVICE_ACCOUNT_JSON` — absolute path to your service account credentials JSON
- `SPREADSHEET_NAME` — target spreadsheet name
- `WORKSHEET_NAME` — target worksheet/tab name
- `URL` and `SPAN1_XPATH` — change only if the site structure changes
- `START_AFTER_ROW` — first data row; new rows are appended after this

Behavioral settings you can tweak:

- `DEFAULT_INTERVAL_SEC` — used when sheet connectivity fails
- `PAGELOAD_TIMEOUT_SEC`, `SPAN_TIMEOUT_SEC` — timeouts
- `SAVE_SNAPSHOT` and `SNAPSHOT_FILE` — save HTML of the last page load

Notes about Google Sheets integration:

- Polling interval is read from cell A1. Put a number in seconds there (min 10, max 3600). Non-numeric content is ignored and the default interval is used.
- The script writes timestamp to column `H` and the numeric value to column `I`.

## Run

```bash
cd src
python extractor.py
```

Tips:

- If you need headless mode, uncomment `options.headless = True` in the code.
- If Chrome launches but the page remains on a verify screen, the script will retry with a new temporary profile automatically.
- On Windows, ensure long paths to `SERVICE_ACCOUNT_JSON` are valid (escape backslashes or use raw strings as in the code).
