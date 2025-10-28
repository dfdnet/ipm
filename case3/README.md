# case3 — Simple CSV logger (Selenium)

A streamlined Selenium collector that logs the public counter to a local CSV file. It creates and removes a temporary Chrome profile each cycle to help with Cloudflare, and stores the last fetched HTML page for debugging.

## What it does

- Opens https://iranopasmigirim.com/en and extracts the counter via XPath.
- Handles Cloudflare/Turnstile with short waits and retries; rotates a fresh Chrome profile per attempt.
- Appends `UTC_Time,Counter` rows to `data/ipm_logs.csv`.
- Saves the last page HTML to `data/last_page_snapshot.html` when a timeout occurs.

## Files

- `src/collector.py` — main script
- `src/analysis.ipynb` — optional notebook for downstream analysis
- `data/ipm_logs.csv` — created/updated at runtime
- `data/last_page_snapshot.html` — last retrieved HTML for troubleshooting

## Requirements

- Python 3.10+
- Google Chrome/Chromium installed

Python packages:

```bash
pip install undetected-chromedriver selenium
```

## Configure (optional)

Open `src/collector.py` and tweak if needed:

- `URL` and `SPAN1_XPATH` — the target page and the XPath of the counter element
- `DEFAULT_INTERVAL_SEC` — polling interval (default 60s)
- `SAVE_SNAPSHOT`, `SNAPSHOT_FILE` — control HTML snapshotting

## Run

```bash
cd src
python collector.py
```

Output example (CSV):

```
UTC_Time,Counter
2025-10-27 12:00:00+0000,123456
2025-10-27 12:01:01+0000,123789
...
```

Tips:

- If you need headless mode, uncomment `options.headless = True` in the code.
- If you frequently hit Cloudflare verify screens, consider increasing intervals or running with a visible (non-headless) browser.
