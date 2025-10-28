# -*- coding: utf-8 -*-
"""
IPM-BB03-clean.py
Cleaned version: Preventing the hard drive
from filling up by deleting temporary Chrome profiles
 
Features:
 - In each cycle, it creates a temporary Chrome profile and deletes it
   after the cycle is finished.
 - At the start of execution, it cleans up all old ipm_chrome_profiles.
 - Automatic attempt to bypass
   Cloudflare/Turnstile (without manual intervention).
 - Results are logged to a local CSV file: ipm_results.csv
"""
 
import os
import re
import time
import json
import random
import shutil
import tempfile
from datetime import datetime, timezone
from typing import Optional
import csv # New import for local logging
 
# --- Selenium / undetected-chromedriver ---
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
 
# --- Print Helper (Removed Persian-specific logic) ---
def print_msg(s: str):
    """Simple wrapper for printing messages."""
    print(s)
 
# ----------------- User Settings -----------------
URL = "https://iranopasmigirim.com/en"
SPAN2_XPATH = "/html/body/div/main/section[3]/div[2]/div[5]/div/div/div[2]/div[3]/div/div/div/div[2]/div/div/span[1]"
SPAN1_XPATH = "/html/body/div/main/div[1]/div/div[3]/div[1]/div/div[2]/div/div/span[1]"


# CSV Logging Config
CSV_FILENAME = "ipm_results.csv"
 
# Timeouts and retries
PAGELOAD_TIMEOUT_SEC = 40
SPAN_TIMEOUT_SEC     = 18
CF_WAIT_TIMEOUT_SEC  = 10
MAX_CF_RETRIES       = 3
CF_RETRY_DELAY_SEC   = 10
 
# Main loop
DEFAULT_INTERVAL_SEC = 60
MIN_INTERVAL         = 10
MAX_INTERVAL         = 3600
 
# Cloudflare cookies
CF_COOKIES = {"cf_clearance", "__cf_bm", "cf_bm", "__cf_clearance"}
 
# Helper files
SAVE_COOKIES  = False
COOKIES_FILE  = "cookies_ipm_temp.json"
SAVE_SNAPSHOT = True
SNAPSHOT_FILE = "last_page_snapshot.html"
 
# ----------------- CSV helpers -----------------
def initialize_csv(filename=CSV_FILENAME):
    """Initializes the CSV file with headers if it doesn't exist."""
    if not os.path.exists(filename):
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['UTC_Time', 'Counter'])
            print_msg(f"📝 New results file created: {filename}")
        except Exception as e:
            print_msg(f"❌ Error creating CSV file {filename}: {e}")
            return False
    else:
        print_msg(f"📝 Logging to existing results file: {filename}")
    return True
 
def append_to_csv(ts_str: str, value: str, filename=CSV_FILENAME):
    """Appends a new row (UTC_Time, Counter) to the CSV file."""
    try:
        with open(filename, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([ts_str, value])
        print_msg(f"📝 Logged to CSV → UTC_Time={ts_str} | Counter={value if value else '(empty)'}")
    except Exception as e:
        print_msg(f"⚠️ Error appending to CSV: {e}")

def parse_counter(text: str) -> str:
    """Extract numeric counter from text, removing commas and keeping only digits."""
    if not text:
        return ""
    # Remove all non-digit characters (commas, spaces, etc.)
    digits_only = re.sub(r'[^\d]', '', text)
    return digits_only if digits_only else ""
 
# NOTE: digits_fa_to_en and fa_digits_to_number_str functions were removed.
 
# ----------------- Temporary Profile Management -----------------
def profiles_base_dir() -> str:
    """Base path for storing
temporary Chrome profiles."""
    return os.path.join(tempfile.gettempdir(),
"ipm_chrome_profiles")
 
def cleanup_all_old_profiles():
    """At the start of the program, it deletes all old ipm_chrome_profiles folders."""
    base = profiles_base_dir()
    if not os.path.isdir(base):
        return
    try:
        # Delete the entire base folder and recreate it
        shutil.rmtree(base, ignore_errors=True)
        os.makedirs(base, exist_ok=True)
        print_msg(f"🧹 Initial cleanup performed: {base}")
    except Exception as e:
        print_msg(f"⚠️ Error during initial profile cleanup: {e}")
 
def make_temp_profile_dir() -> str:
    """Create a unique temporary profile folder."""
    base = profiles_base_dir()
    os.makedirs(base, exist_ok=True)
    name = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + str(random.randint(1000, 9999))
    path = os.path.join(base, name)
    os.makedirs(path, exist_ok=True)
    return path
 
# ----------------- Browser Functions -----------------
def has_cf_cookie(driver) -> bool:
    try:
        ck = driver.get_cookies()
        names = {c.get("name") for c in ck}
        return len(names.intersection(CF_COOKIES)) > 0
    except Exception:
        return False
 
def wait_for_cf_clearance(driver,
timeout=CF_WAIT_TIMEOUT_SEC) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        if has_cf_cookie(driver):
            return True
        time.sleep(1)
    return False
 
def save_cookies(driver,
filename=COOKIES_FILE):
    try:
        c = driver.get_cookies()
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False, indent=2)
        print_msg(f"✅Cookies saved in {filename}.")
    except Exception as e:
        print_msg(f"⚠️ Error saving cookies: {e}")
 
# ----------------- Single Cycle Read with Profile Cleanup -----------------
def read_span_once_auto(target_url: str,
xpath: str) -> Optional[str]:
    """
    Automatic attempt up to MAX_CF_RETRIES times with a clean profile.
    Important note: The profile created each time is deleted after
    that cycle finishes.
    """
    attempt = 0
    while attempt < MAX_CF_RETRIES:
        attempt += 1
        profile_dir = make_temp_profile_dir()
        print_msg(f"▶ Attempt {attempt}/{MAX_CF_RETRIES} — Temporary profile: {profile_dir}")
 
        options = uc.ChromeOptions()
        options.add_argument(f"--user-data-dir={profile_dir}")
        options.add_argument("--disable-extensions")
        options.add_argument("--no-first-run")
        options.add_argument("--no-default-browser-check")
        options.add_argument("--start-maximized")
        # options.headless = True  # If needed
 
        driver = None
        try:
            driver = uc.Chrome(options=options)
            driver.set_page_load_timeout(PAGELOAD_TIMEOUT_SEC)
 
            print_msg("⏳Opening page...")
            driver.get(target_url)
            time.sleep(1.0)
 
            # If chrome: // was opened, redirect again
            try:
                cur = (driver.current_url or "").lower()
            except Exception:
                cur = ""
            if cur.startswith("chrome://"):
                print_msg("⚠️ chrome:// identified — Redirecting again to target address...")
                driver.get(target_url)
 
            # Detect Verify page
            def page_has_verify():
                src = (driver.page_source or "").lower()
                ttl = (driver.title or "").lower()
                return ("verifying your browser" in src) or ("checking your browser" in src) or ("verifying" in ttl)
 
            if page_has_verify():
                print_msg(f"⚠️ Verify page identified — Waiting up to {CF_WAIT_TIMEOUT_SEC}s for clearance.")
                if not wait_for_cf_clearance(driver, timeout=CF_WAIT_TIMEOUT_SEC):
                    print_msg("↻ Clearance not received — Refreshing...")
                    try:
                        driver.refresh()
                    except Exception:
                        pass
                    time.sleep(2.5)
 
                    if not has_cf_cookie(driver) and page_has_verify():
                        print_msg(f"↻ Attempt {attempt} failed — Pausing {CF_RETRY_DELAY_SEC}s and next attempt with a new profile...")
                        try:
                            driver.quit()
                        except Exception:
                            pass
                        # Clean up failed profile
                        try:
                            shutil.rmtree(profile_dir, ignore_errors=True)
                            print_msg(f"🧹 Failed profile deleted: {profile_dir}")
                        except Exception as e:
                            print_msg(f"⚠️ Error deleting failed profile: {e}")
                        time.sleep(CF_RETRY_DELAY_SEC)
                        continue
                    else:
                        print_msg("✅ Cloudflare cookie identified — Continuing.")
 
            # Attempt to find the element
            try:
                wait = WebDriverWait(driver, SPAN_TIMEOUT_SEC)
                el = wait.until(EC.presence_of_element_located((By.XPATH, xpath)))
                txt = (el.text or "").strip()
                print_msg("✅Element found.")
                if SAVE_COOKIES:
                    save_cookies(driver)
                return txt if txt else "(empty)"
            except TimeoutException:
                print_msg("⚠️ Timeout: Element not found within the specified time.")
                if SAVE_SNAPSHOT:
                    try:
                        with open(SNAPSHOT_FILE, "w", encoding="utf-8") as f:
                            f.write(driver.page_source)
                        print_msg(f"ℹ️ Snapshot saved in {SNAPSHOT_FILE}.")
                    except Exception:
                        pass
                return None
 
        except WebDriverException as e:
            print_msg(f"❌ WebDriverException: {e}")
            # Next attempt
            try:
                if driver:
                    driver.quit()
            except Exception:
                pass
            # Clean up profile on WebDriver error
            try:
                shutil.rmtree(profile_dir, ignore_errors=True)
                print_msg(f"🧹 Erroneous profile deleted: {profile_dir}")
            except Exception as e2:
                print_msg(f"⚠️ Error deleting erroneous profile: {e2}")
            time.sleep(CF_RETRY_DELAY_SEC)
            continue
 
        finally:
            # Ensure the driver is closed
            try:
                if driver:
                    driver.quit()
            except Exception:
                pass
            # Delete temporary profile to prevent hard drive
            # from filling up (even if not deleted before)
            try:
                shutil.rmtree(profile_dir, ignore_errors=True)
                print_msg(f"🧹 Temporary profile deleted: {profile_dir}")
            except Exception as e:
                print_msg(f"⚠️ Error deleting temporary profile: {e}")
 
    print_msg("❗️ After several automatic attempts, bypassing Verify was not possible; this cycle is skipped.")
    return None
 
# ----------------- Main Execution -----------------
if __name__ == "__main__":
    print_msg("Starting IPM-Case3-clean — Automatic with profile cleanup. Press Ctrl+C to terminate")
 
    # Initial cleanup to prevent accumulation of old folders
    cleanup_all_old_profiles()
 
    # Initialize CSV logging
    csv_ok = initialize_csv()
    
    # Use default interval
    interval_sec = DEFAULT_INTERVAL_SEC
    print_msg(f"ℹ️ Running loop with default interval: {interval_sec}s")
 
    try:
        while True:
            ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S%z")
            value = read_span_once_auto(URL, SPAN1_XPATH)
 
            if value is None:
                print(f"[{ts}] Value not found (None). Skipping.")
                to_write = ""
            else:
                print(f"[{ts}] Read value: {value}")
                # Parse counter to extract only digits
                to_write = parse_counter(value)
 
            # Log to CSV
            if csv_ok:
                append_to_csv(ts, to_write)
 
            # Pause until the next round (with a little jitter)
            sleep_for = interval_sec + random.uniform(0.3, 1.4)
            print_msg(f"⏸Pausing for {int(sleep_for)} seconds...")
            time.sleep(sleep_for)
 
    except KeyboardInterrupt:
        print_msg("\nProgram terminated at user request.")