# -*- coding: utf-8 -*-
"""
IPM-BB03-clean.py
نسخهٔ پاکساز: جلوگیری از پُر شدن هارد با حذف پروفایل‌های موقت Chrome

ویژگی‌ها:
  - در هر چرخه، پروفایل کرومِ موقت می‌سازد و پس از اتمام، همان چرخه پاک می‌کند.
  - در ابتدای اجرا، همه‌ی پروفایل‌های قدیمیِ ipm_chrome_profiles را پاک‌سازی می‌کند.
  - تلاش خودکار برای عبور از Cloudflare/Turnstile (بدون توقف دستی).
  - ثبت نتیجه در Google Sheets (اختیاری؛ در صورت تنظیم اعتبارنامه‌ها).
SPREADSHEET_NAME = "XXXXX" # <-- تنظیم کن WORKSHEET_NAME = "IPM4" # <-- تنظیم کن
"""

import os
import re
import time
import json
import random
import shutil
import tempfile
from datetime import datetime
from typing import Optional

# --- Selenium / undetected-chromedriver ---
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

# --- Google Sheets ---
import gspread
from google.oauth2.service_account import Credentials

# --- چاپ فارسی (اختیاری) ---
try:
    from bidi.algorithm import get_display
    import arabic_reshaper
    def fa_fix(s: str) -> str:
        if not s:
            return ""
        try:
            return get_display(arabic_reshaper.reshape(str(s)))
        except Exception:
            return str(s)
except Exception:
    def fa_fix(s: str) -> str:
        return str(s)

# ----------------- تنظیمات کاربر -----------------
URL = "https://iranopasmigirim.com/fa"
SPAN1_XPATH = "/html/body/div/main/section[3]/div[2]/div[5]/div/div/div[2]/div[3]/div/div/div/div[2]/div/div/span[1]"

# Google Sheets config — مسیر فایل json و نام‌ها را درست بزن
SERVICE_ACCOUNT_JSON = r"C:/Python/your_credentials.json"   # <-- تنظیم کن
SPREADSHEET_NAME     = "XXXXX"                              # <-- تنظیم کن
WORKSHEET_NAME       = "IPM4"                                # <-- تنظیم کن
START_AFTER_ROW      = 3

# زمان‌ها و retryها
PAGELOAD_TIMEOUT_SEC = 40
SPAN_TIMEOUT_SEC     = 18
CF_WAIT_TIMEOUT_SEC  = 10
MAX_CF_RETRIES       = 3
CF_RETRY_DELAY_SEC   = 10

# حلقه‌ی اصلی
DEFAULT_INTERVAL_SEC = 60
MIN_INTERVAL         = 10
MAX_INTERVAL         = 3600

# Cloudflare cookies
CF_COOKIES = {"cf_clearance", "__cf_bm", "cf_bm", "__cf_clearance"}

# فایل‌های کمکی
SAVE_COOKIES   = False
COOKIES_FILE   = "cookies_ipm_temp.json"
SAVE_SNAPSHOT  = True
SNAPSHOT_FILE  = "last_page_snapshot.html"

# ستون‌ها برای write
WRITE_COL_TS  = "H"
WRITE_COL_VAL = "I"

# ----------------- Google Sheets helpers -----------------
def connect_gsheet():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_JSON, scopes=scopes)
    print(fa_fix("اتصال به Google Sheets..."))
    gc = gspread.authorize(creds)
    sh = gc.open(SPREADSHEET_NAME)
    ws = sh.worksheet(WORKSHEET_NAME)
    print(fa_fix(f"✅ وصل شد: شیت «{SPREADSHEET_NAME}» | ورک‌شیت «{WORKSHEET_NAME}»"))
    return ws

def digits_fa_to_en(s: str) -> str:
    if not s:
        return ""
    table = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    return s.translate(table)

def fa_digits_to_number_str(s: str) -> str:
    """تبدیل ارقام فارسی/عربی به رشته عددی انگلیسی و حذف جداکننده هزار."""
    if not s:
        return ""
    s = digits_fa_to_en(s)
    s = s.replace(",", "").replace("٬", "")
    s = re.sub(r"[^0-9.]", "", s)
    return s

def read_interval_from_A1(ws) -> int:
    try:
        raw = ws.acell("A1").value or ""
    except Exception as e:
        print(fa_fix(f"⚠️ خطا در خواندن A1: {e}؛ استفاده از پیش‌فرض {DEFAULT_INTERVAL_SEC}s"))
        return DEFAULT_INTERVAL_SEC
    s = digits_fa_to_en(str(raw))
    m = re.search(r"\d+", s)
    if not m:
        print(fa_fix(f"ℹ️ A1 خالی/نامعتبر («{raw}»)؛ استفاده از {DEFAULT_INTERVAL_SEC}s"))
        return DEFAULT_INTERVAL_SEC
    val = int(m.group(0))
    if val < MIN_INTERVAL:
        val = MIN_INTERVAL
    elif val > MAX_INTERVAL:
        val = MAX_INTERVAL
    return val

def find_first_empty_row_after(ws, col_index: int, start_after_row: int) -> int:
    start_row = start_after_row + 1
    col_vals = ws.col_values(col_index)
    next_row = max(start_row, len(col_vals) + 1)
    if next_row > ws.row_count:
        ws.add_rows((next_row - ws.row_count) + 200)
    return next_row

def append_to_sheet(ws, ts_str: str, value: str):
    row = find_first_empty_row_after(ws, 8, START_AFTER_ROW)
    ws.update(range_name=f"{WRITE_COL_TS}{row}:{WRITE_COL_VAL}{row}",
              values=[[ts_str, value]],
              value_input_option="USER_ENTERED")
    print(fa_fix(f"📝 ثبت شد → ردیف {row} | {WRITE_COL_TS}={ts_str} | {WRITE_COL_VAL}={value if value else '(خالی)'}"))

# ----------------- مدیریت پروفایل‌های موقت -----------------
def profiles_base_dir() -> str:
    """مسیر پایه‌ی نگهداری پروفایل‌های موقت کروم."""
    return os.path.join(tempfile.gettempdir(), "ipm_chrome_profiles")

def cleanup_all_old_profiles():
    """در شروع برنامه همه‌ی پوشه‌های قدیمی ipm_chrome_profiles را حذف می‌کند."""
    base = profiles_base_dir()
    if not os.path.isdir(base):
        return
    try:
        # حذف کل پوشه‌ی پایه و ایجاد مجدد آن
        shutil.rmtree(base, ignore_errors=True)
        os.makedirs(base, exist_ok=True)
        print(fa_fix(f"🧹 پاکسازی اولیه انجام شد: {base}"))
    except Exception as e:
        print(fa_fix(f"⚠️ خطا در پاکسازی اولیه پروفایل‌ها: {e}"))

def make_temp_profile_dir() -> str:
    """ایجاد یک پوشه‌ی پروفایل موقت یکتا."""
    base = profiles_base_dir()
    os.makedirs(base, exist_ok=True)
    name = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + str(random.randint(1000, 9999))
    path = os.path.join(base, name)
    os.makedirs(path, exist_ok=True)
    return path

# ----------------- توابع مرورگر -----------------
def has_cf_cookie(driver) -> bool:
    try:
        ck = driver.get_cookies()
        names = {c.get("name") for c in ck}
        return len(names.intersection(CF_COOKIES)) > 0
    except Exception:
        return False

def wait_for_cf_clearance(driver, timeout=CF_WAIT_TIMEOUT_SEC) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        if has_cf_cookie(driver):
            return True
        time.sleep(1)
    return False

def save_cookies(driver, filename=COOKIES_FILE):
    try:
        c = driver.get_cookies()
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False, indent=2)
        print(fa_fix(f"✅ کوکی‌ها در {filename} ذخیره شد."))
    except Exception as e:
        print(fa_fix(f"⚠️ خطا در ذخیرهٔ کوکی‌ها: {e}"))

# ----------------- خواندن تک‌چرخه با پاکسازی پروفایل -----------------
def read_span_once_auto(target_url: str, xpath: str) -> Optional[str]:
    """
    تلاش خودکار تا MAX_CF_RETRIES بار با پروفایل تمیز.
    نکته‌ی مهم: هر بار ایجاد پروفایل، بعد از اتمام همان چرخه حذف می‌شود.
    """
    attempt = 0
    while attempt < MAX_CF_RETRIES:
        attempt += 1
        profile_dir = make_temp_profile_dir()
        print(fa_fix(f"▶ تلاش {attempt}/{MAX_CF_RETRIES} — پروفایل موقت: {profile_dir}"))

        options = uc.ChromeOptions()
        options.add_argument(f"--user-data-dir={profile_dir}")
        options.add_argument("--disable-extensions")
        options.add_argument("--no-first-run")
        options.add_argument("--no-default-browser-check")
        options.add_argument("--start-maximized")
        # options.headless = True  # در صورت نیاز

        driver = None
        try:
            driver = uc.Chrome(options=options)
            driver.set_page_load_timeout(PAGELOAD_TIMEOUT_SEC)

            print(fa_fix("⏳ باز کردن صفحه..."))
            driver.get(target_url)
            time.sleep(1.0)

            # اگر chrome:// باز شد، دوباره هدایت کن
            try:
                cur = (driver.current_url or "").lower()
            except Exception:
                cur = ""
            if cur.startswith("chrome://"):
                print(fa_fix("⚠️ chrome:// شناسایی شد — هدایت دوباره به آدرس هدف..."))
                driver.get(target_url)

            # تشخیص صفحه Verify
            def page_has_verify():
                src = (driver.page_source or "").lower()
                ttl = (driver.title or "").lower()
                return ("verifying your browser" in src) or ("checking your browser" in src) or ("verifying" in ttl)

            if page_has_verify():
                print(fa_fix(f"⚠️ صفحه Verify شناسایی شد — تا {CF_WAIT_TIMEOUT_SEC}s برای clearance صبر می‌کنم."))
                if not wait_for_cf_clearance(driver, timeout=CF_WAIT_TIMEOUT_SEC):
                    print(fa_fix("↻ clearance دریافت نشد — ریفرش..."))
                    try:
                        driver.refresh()
                    except Exception:
                        pass
                    time.sleep(2.5)

                    if not has_cf_cookie(driver) and page_has_verify():
                        print(fa_fix(f"↻ تلاش {attempt} ناموفق — مکث {CF_RETRY_DELAY_SEC}s و تلاش بعدی با پروفایل جدید..."))
                        try:
                            driver.quit()
                        except Exception:
                            pass
                        # پاکسازی پروفایل ناموفق
                        try:
                            shutil.rmtree(profile_dir, ignore_errors=True)
                            print(fa_fix(f"🧹 پروفایل ناموفق حذف شد: {profile_dir}"))
                        except Exception as e:
                            print(fa_fix(f"⚠️ خطا در حذف پروفایل ناموفق: {e}"))
                        time.sleep(CF_RETRY_DELAY_SEC)
                        continue
                else:
                    print(fa_fix("✅ کوکی Cloudflare شناسایی شد — ادامه می‌دهم."))

            # تلاش برای یافتن المنت
            try:
                wait = WebDriverWait(driver, SPAN_TIMEOUT_SEC)
                el = wait.until(EC.presence_of_element_located((By.XPATH, xpath)))
                txt = (el.text or "").strip()
                print(fa_fix("✅ المنت پیدا شد."))
                if SAVE_COOKIES:
                    save_cookies(driver)
                return txt if txt else "(خالی)"
            except TimeoutException:
                print(fa_fix("⚠️ Timeout: المنت در زمان تعیین‌شده پیدا نشد."))
                if SAVE_SNAPSHOT:
                    try:
                        with open(SNAPSHOT_FILE, "w", encoding="utf-8") as f:
                            f.write(driver.page_source)
                        print(fa_fix(f"ℹ️ snapshot در {SNAPSHOT_FILE} ذخیره شد."))
                    except Exception:
                        pass
                return None

        except WebDriverException as e:
            print(fa_fix(f"❌ WebDriverException: {e}"))
            # تلاش بعدی
            try:
                if driver:
                    driver.quit()
            except Exception:
                pass
            # پاکسازی پروفایل در رخداد خطای WebDriver
            try:
                shutil.rmtree(profile_dir, ignore_errors=True)
                print(fa_fix(f"🧹 پروفایل خطادار حذف شد: {profile_dir}"))
            except Exception as e2:
                print(fa_fix(f"⚠️ خطا در حذف پروفایل خطادار: {e2}"))
            time.sleep(CF_RETRY_DELAY_SEC)
            continue

        finally:
            # اطمینان از بسته شدن درایور
            try:
                if driver:
                    driver.quit()
            except Exception:
                pass
            # حذف پروفایل موقت برای جلوگیری از پر شدن هارد (حتی اگر قبلاً حذف نشده باشد)
            try:
                shutil.rmtree(profile_dir, ignore_errors=True)
                print(fa_fix(f"🧹 پروفایل موقت حذف شد: {profile_dir}"))
            except Exception as e:
                print(fa_fix(f"⚠️ خطا در حذف پروفایل موقت: {e}"))

    print(fa_fix("❗️ پس از چند تلاش خودکار، عبور از Verify ممکن نشد؛ این چرخه اسکیپ شد."))
    return None

# ----------------- اجرای اصلی -----------------
if __name__ == "__main__":
    print(fa_fix("شروع IPM-BB03-clean — خودکار با پاکسازی پروفایل‌ها. برای خاتمه Ctrl+C"))

    # پاکسازی اولیه برای جلوگیری از انباشت پوشه‌های قدیمی
    cleanup_all_old_profiles()

    # اتصال به شیت (اختیاری)
    ws = None
    try:
        ws = connect_gsheet()
    except Exception as e:
        print(fa_fix(f"❌ اتصال به شیت ناموفق: {e}"))
        print(fa_fix("➡️ مسیر SERVICE_ACCOUNT_JSON و نام شیت/ورک‌شیت را چک کنید."))

    # خواندن فاصله از A1 یا پیش‌فرض
    if ws:
        interval_sec = read_interval_from_A1(ws)
    else:
        interval_sec = DEFAULT_INTERVAL_SEC
        print(fa_fix(f"ℹ️ اجرای حلقه با فاصلهٔ پیش‌فرض: {interval_sec}s"))

    try:
        while True:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            value = read_span_once_auto(URL, SPAN1_XPATH)

            if value is None:
                print(f"[{ts}] " + fa_fix("مقدار پیدا نشد (None). اسکیپ می‌کنم."))
            else:
                print(f"[{ts}] " + fa_fix(f"مقدار خوانده‌شده: {value}"))

            # ثبت در شیت (اگر متصل)
            if ws:
                try:
                    to_write_raw = "" if value is None else value
                    to_write = "" if to_write_raw == "" else fa_digits_to_number_str(to_write_raw)
                    append_to_sheet(ws, ts, to_write)
                except Exception as e:
                    print(fa_fix(f"⚠️ خطا در ثبت در شیت: {e}"))

                # به‌روزرسانی فاصله از A1
                try:
                    interval_sec = read_interval_from_A1(ws)
                except Exception:
                    pass

            # مکث تا دور بعدی (با کمی jitter)
            sleep_for = interval_sec + random.uniform(0.3, 1.4)
            print(fa_fix(f"⏸ مکث {int(sleep_for)} ثانیه..."))
            time.sleep(sleep_for)

    except KeyboardInterrupt:
        print(fa_fix("\nپایان کار به درخواست کاربر."))

