# case2 — Puppeteer fetch + Python CSV converter

A minimal two-step approach:

1) Use Puppeteer (with puppeteer-extra + stealth) to read the counter text from https://iranopasmigirim.com.
2) Pipe the output into a tiny Python script that normalizes Persian digits, filters noise/zeros, and emits CSV rows when the counter increases.

## Files

- `fetch_test.js` — launches a headless browser and prints a line like: `TIME | 2025-10-27T12:34:56.789Z | VALUE | ۱۲۳٬۴۵۶`
- `convert_num.py` — reads stdin and outputs CSV lines for increments only: `timestamp,delta_seconds,value,delta_value`

### Data files (examples)

- `data_start-2025-10-*.txt` — raw output from fetch_test.js collection runs
- `processed_data_start-2025-10-*.csv` — converted CSV data from convert_num.py
- `snapshot_converted_*.txt` — intermediate processing snapshots

## Requirements

- Node.js 20+
- Python 3.10+

Install Node deps locally:

```bash
npm install puppeteer puppeteer-extra puppeteer-extra-plugin-stealth
```

Because `fetch_test.js` uses ESM `import` syntax, either:

- add a `package.json` with `{ "type": "module" }`, or
- rename the file to `fetch_test.mjs`, or
- run Node with an ESM-friendly setup.

Python has no extra dependencies beyond the standard library for this case.

## Run

Single fetch (one shot):

```bash
node fetch_test.js
```

Continuous collection with conversion to CSV (bash loop):

```bash
# Collect every 25 seconds, append raw lines, and produce CSV
for ((;;)); do \
  node fetch_test.js | tee -a data.txt ; \
  sleep 25; \
done
```

Convert the accumulated log to CSV:

```bash
cat data.txt | python convert_num.py > data.csv
```

Notes:

- The CSS selector inside `fetch_test.js` targets the counter text. If the site’s styles change, update `UNIQUE_CSS` or switch to XPath.
- `convert_num.py` converts Persian/Arabic digits to ASCII and ignores non-increasing or noisy values. The first non-zero value seeds the baseline.
