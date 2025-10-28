// Run this with a frequency that is faster than the "counter" is being updated
// and feed the output to convert_num.py to filter out zeros, e.g.,
// $ for ((;;)); do npm run fetch_test | tee -a data.txt ; sleep 25;  done
// $ cat data.txt | python3 convert_num.py > data.csv


import puppeteer from "puppeteer-extra";
// StealthPlugin for preventing detection of headless browser.
import StealthPlugin from "puppeteer-extra-plugin-stealth";
import { createRequire } from "module";

const require = createRequire(import.meta.url);
const { executablePath } = require("puppeteer");
puppeteer.use(StealthPlugin());
const browser = await puppeteer.launch({
  // Set this to false if you want to see how the test runs.
  headless: true,
  executablePath: executablePath(),
});

const page = await browser.newPage();

(async () => {
  page.goto("https://iranopasmigirim.com/fa");
  // Using xpath is probably better but this CSS class selector is unique for the "click" counter.
  // NOTE: The following commented out line was used when the site was accepting
  // "signatures". After it stopped, the CSS was changed; see the line after.
  // const UNIQUE_CSS = "span.text-3xl.font-bold.bg-gradient-to-r.from-pahlavi-blue.to-pahlavi-green.bg-clip-text.text-transparent";
  const UNIQUE_CSS = "span.font-black.bg-gradient-to-r.from-yellow-500.to-pahlavi-green.bg-clip-text.text-transparent";
  const element = await page.waitForSelector(UNIQUE_CSS);
  let text = await page.$eval(UNIQUE_CSS, el => el.innerText);
  const now = new Date();
  console.log('TIME | ' + now.toISOString() + ' | VALUE | ' + text);

  // Close the browser and exit.
  await page.close();
  await browser.close();
  process.exit(0);
})();
