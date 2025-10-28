# ipm

Utilities and experiments to collect the public counter displayed on https://iranopasmigirim.com and turn it into time-series data for analysis.

This repo has three self-contained approaches (case1, case2, case3). Each demonstrates a different way to fetch the counter, handle Cloudflare, and persist results.

## Cases at a glance

- case1 — Selenium + undetected-chromedriver, Persian-friendly logging, writes to Google Sheets. It reads the polling interval from cell A1 and aggressively cleans up temporary Chrome profiles to avoid disk bloat.
- case2 — Headless browser with puppeteer-extra (Stealth) that prints values to stdout. A small Python filter converts Persian digits to ASCII, removes zeros/noise, and emits CSV. Designed to run in a simple shell loop.
- case3 — A streamlined Selenium variant that logs directly to a local CSV (`ipm_results.csv`) and saves the last fetched HTML snapshot for debugging. No Google Sheets required.

See each folder README for setup and run instructions.

## Prerequisites

- Python 3.10+ (case1, case3)
- Google service account JSON (case1 only, for Google Sheets write access)
- Node.js 20+ (case2, for puppeteer/ESM)
- Google Chrome or Chromium installed (Selenium and Puppeteer control a Chrome-based browser)

## Quick start

1) Clone the repo

```bash
git clone https://github.com/<owner>/ipm.git
cd ipm
```

2) Pick a case and follow its README:

- [case1/README.md](case1/README.md) — Google Sheets logging via Selenium
- [case2/README.md](case2/README.md) — Puppeteer fetch + Python CSV converter
- [case3/README.md](case3/README.md) — Simple CSV logger via Selenium

## Project structure

```
README.md            # this file
case1/               # Selenium + Google Sheets collector
  src/
    extractor.py     # main collection script
    analysis.ipynb   # data analysis notebook
  data/
    ipm2.xlsx, ipm1-simplified.xlsx, ipm2-simplified.xlsx  # sample Excel files
case2/               # Puppeteer script and CSV converter
  fetch_test.js      # headless browser fetcher
  convert_num.py     # Persian digit converter and CSV filter
  data/              # collected data files
case3/               # simplified collector with local CSV logging
  src/
    collector.py     # main collection script
    analysis.ipynb   # data analysis notebook
  data/
    ipm_logs.csv     # created at runtime
report/              # reports and artifacts (if any)
```

## Notes

- The target site is occasionally protected by Cloudflare/Turnstile. case1 and case3 use undetected-chromedriver and profile rotation to increase success.
- Running in headless environments may require additional flags or display drivers; see each case README for tips.

## License

Add a LICENSE file if you plan to publish this repository.