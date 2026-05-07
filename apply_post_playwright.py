#!/usr/bin/env python3
"""
Post University Application Bot - Playwright Version
Automated application submission for Post University online programs.

HUMANIZATION FEATURES (using humanization-playwright library):
- Human-like typing with variable speed, pauses, and hesitations
- Natural Bezier curve-based mouse movements with jitter
- Smooth inertia-based scrolling
- Human-like waits (thinking/reading simulation)
- Configurable stealth mode (via Patchright)
- Characters Per Minute adjustable typing speed
- Full async support for efficient interactions
"""

import os
import re
import time
import random
import logging
import json
import requests
import asyncio
from pathlib import Path
from typing import Optional, Dict, List, Any
from datetime import datetime, timedelta
from gspread import Client
from gspread.exceptions import APIError, WorksheetNotFound
from google.oauth2.service_account import Credentials as GoogleCredentials
import google_auth_httplib2
import httplib2
import gspread

# Keep Playwright/Node deprecation notices out of bot logs.
node_opts = os.environ.get("NODE_OPTIONS", "")
if "--no-deprecation" not in node_opts:
    os.environ["NODE_OPTIONS"] = (node_opts + " --no-deprecation").strip()

try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass
try:
    from patchright.async_api import async_playwright as stealth_async_playwright
except Exception:
    stealth_async_playwright = None

from playwright.async_api import async_playwright
from humanization.core import Humanization
from humanization_wrapper import HumanizationManager, get_humanization_config

# Configuration
# Direct application URL (skipping request-info page)
APPLICATION_URL = "https://apply.post.edu/?venCode=PORGS&venCampaign=APPLY"
STAGE1_URL = "https://post.edu/request-information/"
SHEET_ID_DEFAULT = "1ghSYrNli8OjQlSjrIxc_CzBlYfR64BjspUBTKxot360"

# Bachelor's programs available at Post University (online)
BACHELOR_PROGRAMS = [
    "Accounting",
    "Biology",
    "Business Administration",
    "Business Intelligence and Analytics",
    "Child Studies",
    "Communication and Media Studies",
    "Computer Information Systems",
    "Computer Science",
    "Criminal Justice",
    "Data Science",
    "Early Childhood Education",
    "Entrepreneurship",
    "Finance",
    "Gaming and Esports Management",
    "Human Resource Management",
    "Human Services",
    "Legal Studies",
    "Management",
    "Marketing",
    "Psychology",
    "Sport Management",
]


class PWTimeoutError(Exception):
    pass


class IneligibleProgramRetryNeeded(Exception):
    """Raised when current program candidates cannot provide Bachelors/Associate degree options."""

    def __init__(self, message: str, flagged_programs=None):
        super().__init__(message)
        self.flagged_programs = flagged_programs or []


class Httplib2Response:
    """Wrapper to make httplib2 responses look like requests.Response for gspread."""

    def __init__(self, httplib2_resp, content):
        self.status_code = httplib2_resp.status
        self._content = content if isinstance(content, bytes) else content.encode("utf-8")
        self.headers = dict(httplib2_resp)
        self.ok = 200 <= self.status_code < 300

    @property
    def text(self):
        return self._content.decode("utf-8", errors="replace")

    @property
    def content(self):
        return self._content

    def json(self, **kwargs):
        return json.loads(self._content)

    def raise_for_status(self):
        if not self.ok:
            raise Exception(f"HTTP {self.status_code}")


class Httplib2Session:
    """requests.Session-compatible wrapper around google-auth + httplib2."""

    def __init__(self, credentials):
        self.credentials = credentials
        self._http = google_auth_httplib2.AuthorizedHttp(
            credentials,
            http=httplib2.Http(disable_ssl_certificate_validation=True),
        )

    def request(
        self,
        method,
        url,
        json=None,
        params=None,
        data=None,
        files=None,
        headers=None,
        timeout=None,
        **kwargs,
    ):
        if params:
            from urllib.parse import urlencode

            clean_params = {k: v for k, v in params.items() if v is not None}
            if clean_params:
                url = url + ("&" if "?" in url else "?") + urlencode(clean_params)

        body = None
        if json is not None:
            import json as json_mod

            body = json_mod.dumps(json)
            headers = headers or {}
            headers["Content-Type"] = "application/json"
        elif data is not None:
            body = data

        resp, content = self._http.request(url, method=method.upper(), body=body, headers=headers)
        return Httplib2Response(resp, content)

    def get(self, url, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url, **kwargs):
        return self.request("POST", url, **kwargs)

    def put(self, url, **kwargs):
        return self.request("PUT", url, **kwargs)

    def patch(self, url, **kwargs):
        return self.request("PATCH", url, **kwargs)

    def delete(self, url, **kwargs):
        return self.request("DELETE", url, **kwargs)


class PostBotPlaywright:
    # Programs to ignore during selection
    IGNORE_PROGRAMS = {
        "nursing",  # Nursing programs have additional requirements
    }
    
    # Common typo characters for humanization
    TYPO_CHARS = {
        'a': ['s', 'q', 'z'],
        'b': ['v', 'g', 'n'],
        'c': ['x', 'v', 'd'],
        'd': ['s', 'f', 'e'],
        'e': ['w', 'r', 'd'],
        'f': ['d', 'g', 'r'],
        'g': ['f', 'h', 't'],
        'h': ['g', 'j', 'y'],
        'i': ['u', 'o', 'k'],
        'j': ['h', 'k', 'u'],
        'k': ['j', 'l', 'i'],
        'l': ['k', 'o', 'p'],
        'm': ['n', 'j', 'k'],
        'n': ['b', 'm', 'h'],
        'o': ['i', 'p', 'l'],
        'p': ['o', 'l'],
        'q': ['w', 'a'],
        'r': ['e', 't', 'f'],
        's': ['a', 'd', 'w'],
        't': ['r', 'y', 'g'],
        'u': ['y', 'i', 'j'],
        'v': ['c', 'b', 'f'],
        'w': ['q', 'e', 's'],
        'x': ['z', 'c', 's'],
        'y': ['t', 'u', 'h'],
        'z': ['a', 'x']
    }

    def __init__(self, config_file="config.txt"):
        self.logger = logging.getLogger("PostBotPlaywright")
        self.config = self._load_config(config_file)
        self.stealth_enabled = self.config.get("STEALTH_ENABLED", "true").lower() == "true"
        self.service_account_file = "sele2025-94518f19ee42.json"
        self.adspower_api_url = self.config.get(
            "ADSPOWER_API_URL",
            os.getenv("ADSPOWER_API_URL", "http://local.adspower.net:50325"),
        )
        self.adspower_api_key = self.config.get("ADSPOWER_API_KEY", os.getenv("ADSPOWER_API_KEY", ""))
        self.gc = None
        self.sheet = None
        self.current_program = None
        self.current_degree = None
        self.current_profile_id = None
        self.ineligible_programs_file = self.config.get("INELIGIBLE_PROGRAMS_FILE", "ineligible_programs_post.json").strip() or "ineligible_programs_post.json"
        self.ineligible_programs = self._load_ineligible_programs()

        self.randomize_program = self.config.get("RANDOMIZE_PROGRAM", "true").lower() == "true"
        self.degree_mode = self.config.get("DEGREE_MODE", "bachelors").strip().lower()
        selected_programs_raw = self.config.get("SELECTED_PROGRAMS", "")
        self.selected_programs = [p.strip() for p in selected_programs_raw.split(",") if p.strip()]
        self.fixed_profile_id = self.config.get("ADSPOWER_PROFILE_ID", "").strip()
        profile_ids_raw = self.config.get("ADSPOWER_PROFILE_IDS", "")
        self.profile_id_pool = [p.strip() for p in profile_ids_raw.split(",") if p.strip()]
        self.skip_adspower_fingerprint = self.config.get("ADSPOWER_SKIP_FINGERPRINT", "false").lower() == "true"
        self.skip_adspower_cache_clear = self.config.get("ADSPOWER_SKIP_CACHE_CLEAR", "false").lower() == "true"
        self.proxy_enabled = self.config.get("PROXY_ENABLED", "true").lower() == "true"
        
        # IP Rotation configuration
        self.ip_rotation_url = self.config.get("PROXY_ROTATION_URL", "")
        self.last_rotation_time = None
        
        # Humanization settings (legacy fallback for sync playwright)
        self.typing_speed_min = 80  # milliseconds
        self.typing_speed_max = 250  # milliseconds
        self.typo_chance = 0.08  # 8% chance of typo
        self.pause_chance = 0.15  # 15% chance of pause while typing
        
        # Humanization-playwright manager
        self.humanization_manager = HumanizationManager(humanization_instance=None)
        self.humanization_config = get_humanization_config(
            fast=self.config.get("HUMANIZATION_FAST", "false").lower() == "true",
            humanize=self.config.get("HUMANIZATION_ENABLED", "true").lower() == "true",
            typing_speed_cpm=float(self.config.get("TYPING_CPM", "400"))
        )
        self.race_preference = self.config.get("RACE_PREFERENCE", "").strip()
        self.logger.info(f"✅ Humanization config loaded: CPM={self.humanization_config.characters_per_minute}")
        self.press_enter_after_fill = self.config.get("PRESS_ENTER_AFTER_FILL", "false").lower() == "true"
        self.debug_pause_on_error = self.config.get("DEBUG_PAUSE_ON_ERROR", "false").lower() == "true"
        self.keep_browser_open = self.config.get("KEEP_BROWSER_OPEN", "false").lower() == "true"

        # Skip programs (comma-separated in config)
        skip_programs_raw = self.config.get("SKIP_PROGRAMS", "")
        if skip_programs_raw:
            additional_ignored = {p.strip().lower() for p in skip_programs_raw.split(",") if p.strip()}
            if additional_ignored:
                self.IGNORE_PROGRAMS.update(additional_ignored)
        
        # Stage tracking
        self.stage1_success = False
        self.stage2_success = False

    def _normalize_program_name(self, value: str) -> str:
        return re.sub(r"\s+", " ", (value or "").strip()).lower()

    def _base_program_name(self, value: str) -> str:
        # Strip trailing qualifier like "(Graduate Certificate)" / "(Bachelors)"
        return re.sub(r"\s*\([^)]*\)\s*$", "", (value or "").strip())

    def _parse_dob_components(self, dob_raw: str) -> tuple[str, str, str]:
        """Parse DOB from multiple common sheet formats into MM, DD, YYYY."""
        default = ("01", "01", "1990")
        dob = (dob_raw or "").strip()
        if not dob:
            return default

        # Excel serial date fallback (rare in sheets exports).
        if dob.isdigit() and len(dob) >= 5:
            try:
                serial_date = datetime(1899, 12, 30) + timedelta(days=int(dob))
                return (
                    str(serial_date.month).zfill(2),
                    str(serial_date.day).zfill(2),
                    str(serial_date.year),
                )
            except Exception:
                pass

        # YYYY-MM-DD / YYYY/MM/DD
        iso_match = re.match(r"^\s*(\d{4})[/-](\d{1,2})[/-](\d{1,2})\s*$", dob)
        if iso_match:
            year, month, day = iso_match.groups()
            return (month.zfill(2), day.zfill(2), year)

        # MM-DD-YYYY / MM/DD/YYYY
        us_match = re.match(r"^\s*(\d{1,2})[/-](\d{1,2})[/-](\d{4})\s*$", dob)
        if us_match:
            month, day, year = us_match.groups()
            return (month.zfill(2), day.zfill(2), year)

        # MM-DD-YY / MM/DD/YY
        us_short_match = re.match(r"^\s*(\d{1,2})[/-](\d{1,2})[/-](\d{2})\s*$", dob)
        if us_short_match:
            month, day, short_year = us_short_match.groups()
            year = f"20{short_year}" if int(short_year) <= 30 else f"19{short_year}"
            return (month.zfill(2), day.zfill(2), year)

        # Final fallback: let datetime parser try common textual formats.
        for fmt in ("%b %d %Y", "%B %d %Y", "%d %b %Y", "%d %B %Y"):
            try:
                dt = datetime.strptime(dob, fmt)
                return (str(dt.month).zfill(2), str(dt.day).zfill(2), str(dt.year))
            except Exception:
                continue

        return default

    def _format_us_phone(self, raw_phone: str) -> str:
        digits = re.sub(r"[^0-9]", "", raw_phone or "")
        if len(digits) >= 10:
            d = digits[:10]
            return f"({d[:3]}) {d[3:6]}-{d[6:10]}"
        return ""

    def _value_from_header_candidates(self, row: List[str], headers: List[str], candidates: List[str]) -> str:
        """Return row value where header text contains any candidate phrase."""
        norm_candidates = [c.strip().lower() for c in candidates if c and c.strip()]
        if not norm_candidates:
            return ""

        for idx, header in enumerate(headers):
            h = (header or "").strip().lower()
            if not h:
                continue
            if any(candidate in h for candidate in norm_candidates):
                if idx < len(row) and row[idx]:
                    return str(row[idx]).strip()
        return ""

    def _load_ineligible_programs(self) -> Dict[str, Dict[str, str]]:
        """Load persistent ineligible-program map keyed by normalized base program name."""
        path = Path(self.ineligible_programs_file)
        if not path.is_absolute():
            path = Path(__file__).parent / path
        try:
            if path.exists():
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
        except Exception as e:
            self.logger.warning(f"⚠️ Could not load ineligible program store: {e}")
        return {}

    def _save_ineligible_programs(self) -> None:
        path = Path(self.ineligible_programs_file)
        if not path.is_absolute():
            path = Path(__file__).parent / path
        try:
            path.write_text(json.dumps(self.ineligible_programs, indent=2, ensure_ascii=True), encoding="utf-8")
        except Exception as e:
            self.logger.warning(f"⚠️ Could not save ineligible program store: {e}")

    def _is_program_ineligible(self, program_name: str) -> bool:
        key = self._normalize_program_name(self._base_program_name(program_name))
        return key in self.ineligible_programs

    def _mark_program_ineligible(self, program_name: str, reason: str) -> None:
        base = self._base_program_name(program_name)
        key = self._normalize_program_name(base)
        if not key:
            return
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        existing = self.ineligible_programs.get(key, {})
        self.ineligible_programs[key] = {
            "program": base,
            "first_seen": existing.get("first_seen", now),
            "last_seen": now,
            "reason": reason,
        }
        self._save_ineligible_programs()
        self.logger.info(f"  🚫 Flagged ineligible program for future runs: {base}")

    async def _safe_page_evaluate(self, page, script, arg=None, retries: int = 4, delay_ms: int = 300):
        """Evaluate JS with retry when navigation temporarily destroys execution context."""
        for attempt in range(retries):
            try:
                if arg is None:
                    return await page.evaluate(script)
                return await page.evaluate(script, arg)
            except Exception as e:
                msg = str(e).lower()
                transient_nav_error = (
                    "execution context was destroyed" in msg
                    or "most likely because of a navigation" in msg
                    or "cannot find context with specified id" in msg
                    or "target closed" in msg
                    or "page has been closed" in msg
                )
                if not transient_nav_error or attempt == retries - 1:
                    raise
                self.logger.info(
                    f"  > Evaluate context reset by navigation; retrying ({attempt + 1}/{retries})"
                )
                try:
                    await page.wait_for_load_state("domcontentloaded", timeout=5000)
                except Exception:
                    pass
                await page.wait_for_timeout(delay_ms)

    def _init_humanization(self, page) -> None:
        """Initialize humanization-playwright for the given page."""
        try:
            self.humanization_manager = HumanizationManager(
                humanization_instance=Humanization(page, self.humanization_config)
            )
            self.logger.info("✅ Humanization-playwright initialized")
        except Exception as e:
            self.logger.warning(f"⚠️ Humanization-playwright init failed: {e}")

    def _get_playwright(self):
        """Return async Playwright context manager, enforcing stealth when enabled."""

        bot = self

        class _PlaywrightContext:
            def __init__(self):
                self._cm = None

            async def __aenter__(self):
                if bot.stealth_enabled:
                    if not stealth_async_playwright:
                        raise RuntimeError(
                            "STEALTH_ENABLED=true but patchright is not available. "
                            "Install/repair patchright to continue in stealth mode."
                        )

                    retries = int(bot.config.get("PATCHRIGHT_START_RETRIES", "4"))
                    retry_delay = float(bot.config.get("PATCHRIGHT_RETRY_DELAY_SECONDS", "1.2"))

                    last_error = None
                    bot.logger.info("🕵️ Stealth enabled (patchright)")
                    for attempt in range(1, retries + 1):
                        try:
                            self._cm = stealth_async_playwright()
                            return await self._cm.__aenter__()
                        except Exception as e:
                            last_error = e
                            err_text = str(e).lower()
                            if "epipe" in err_text or "broken pipe" in err_text:
                                bot.logger.warning(
                                    f"⚠️ Patchright startup EPIPE (attempt {attempt}/{retries}). Retrying..."
                                )
                                if attempt < retries:
                                    await asyncio.sleep(retry_delay)
                                    continue
                            raise

                    raise RuntimeError(f"Patchright failed to start after {retries} attempts: {last_error}")

                self._cm = async_playwright()
                return await self._cm.__aenter__()

            async def __aexit__(self, exc_type, exc, tb):
                if self._cm is not None:
                    return await self._cm.__aexit__(exc_type, exc, tb)
                return False

        return _PlaywrightContext()

    def _load_config(self, config_file):
        config = {}
        try:
            with open(config_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and '=' in line:
                        key, val = line.split('=', 1)
                        config[key.strip()] = val.strip()
        except Exception as e:
            self.logger.error(f"Config load failed: {e}")
        return config

    def _with_gsheet_backoff(self, func, *args, **kwargs):
        max_retries = int(self.config.get("GSHEETS_RETRY_MAX", "6"))
        base_delay = float(self.config.get("GSHEETS_RETRY_BASE_SECONDS", "2"))
        max_delay = float(self.config.get("GSHEETS_RETRY_MAX_SECONDS", "60"))
        last_error = None

        for attempt in range(max_retries + 1):
            try:
                return func(*args, **kwargs)
            except APIError as e:
                last_error = e
                if "429" not in str(e):
                    raise
                if attempt >= max_retries:
                    break
                delay = min(max_delay, base_delay * (2 ** attempt))
                delay += random.uniform(0.5, 1.5)
                self.logger.warning(
                    "⚠️ Google Sheets quota hit (429). "
                    f"Retrying in {delay:.1f}s (attempt {attempt + 1}/{max_retries})"
                )
                time.sleep(delay)

        if last_error:
            raise last_error

    def _sheet_row_values(self, row_num: int):
        return self._with_gsheet_backoff(self.sheet.row_values, row_num)

    def _sheet_col_values(self, col_num: int):
        return self._with_gsheet_backoff(self.sheet.col_values, col_num)

    def _sheet_cell_value(self, row_num: int, col_num: int):
        cell = self._with_gsheet_backoff(self.sheet.cell, row_num, col_num)
        return cell.value

    def _sheet_update_cell(self, row_num: int, col_num: int, value):
        return self._with_gsheet_backoff(self.sheet.update_cell, row_num, col_num, value)

    def _sheet_format(self, range_name: str, fmt: dict):
        return self._with_gsheet_backoff(self.sheet.format, range_name, fmt)

    def _create_gspread_client(self) -> Client:
        """Use FAFSA-style transport to bypass flaky default SSL stack."""
        scopes = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = GoogleCredentials.from_service_account_file(self.service_account_file, scopes=scopes)
        # Prefer self-signed JWT so Sheets requests can avoid OAuth token exchange calls.
        creds = creds.with_always_use_jwt_access(True)
        session = Httplib2Session(creds)
        return gspread.Client(auth=creds, session=session, http_client=gspread.http_client.HTTPClient)
    
    # ========== HUMANIZATION HELPERS ==========
    
    async def _human_delay(self, min_ms=100, max_ms=300):
        """Random delay to simulate human thinking/reaction time"""
        if self.humanization_manager and self.humanization_manager.humanization:
            await self.humanization_manager.human_wait(
                min_sec=min_ms / 1000,
                max_sec=max_ms / 1000,
            )
            return
        delay = random.uniform(min_ms, max_ms) / 1000
        await asyncio.sleep(delay)
    
    async def _typing_delay(self):
        """Random delay between keystrokes"""
        delay = random.uniform(self.typing_speed_min, self.typing_speed_max) / 1000
        await asyncio.sleep(delay)
    
    def _should_make_typo(self):
        """Decide if we should make a typo"""
        return random.random() < self.typo_chance
    
    def _should_pause(self):
        """Decide if we should pause while typing"""
        return random.random() < self.pause_chance
    
    def _get_typo_char(self, char):
        """Get a typo character for the given character"""
        char_lower = char.lower()
        if char_lower in self.TYPO_CHARS:
            typo = random.choice(self.TYPO_CHARS[char_lower])
            return typo.upper() if char.isupper() else typo
        return char
    
    async def _human_type(self, page, selector, text, clear_first=True):
        """Type text with human-like characteristics."""
        try:
            element = page.locator(selector)
            await element.wait_for(state="visible", timeout=10000)
            
            # Focus the element
            await element.click()
            await self._human_delay(200, 400)
            
            # Clear existing text if needed
            if clear_first:
                await element.fill("")
                await self._human_delay(100, 200)

            if self.humanization_manager and self.humanization_manager.humanization:
                await self.humanization_manager.type_humanized(element, text)
                return
            
            # Type character by character with humanization
            cpm = self.humanization_config.characters_per_minute
            base_delay = (60000 / cpm) / 1000
            char_delay_min = base_delay * 0.6
            char_delay_max = base_delay * 1.4
            
            i = 0
            while i < len(text):
                char = text[i]
                
                # Occasionally pause
                if random.random() < 0.08:
                    await self._human_delay(400, 900)
                
                # Occasionally make a typo
                if self.humanization_config.humanize and random.random() < 0.08 and char.isalpha():
                    typo_char = self._get_typo_char(char)
                    await element.type(typo_char)
                    await asyncio.sleep(random.uniform(char_delay_min, char_delay_max))
                    await self._human_delay(200, 500)
                    await page.keyboard.press("Backspace")
                    await asyncio.sleep(random.uniform(char_delay_min, char_delay_max))
                
                await element.type(char)
                await asyncio.sleep(random.uniform(char_delay_min, char_delay_max))
                i += 1
            
            await self._human_delay(100, 300)
            
        except Exception as e:
            self.logger.warning(f"Human typing failed for {selector}: {e}, using fallback")
            element = page.locator(selector)
            await element.fill(text)
    
    async def _human_click(self, page, selector, timeout=10000):
        """Click with human-like mouse movement."""
        try:
            element = page.locator(selector)
            await element.wait_for(state="visible", timeout=timeout)

            if self.humanization_manager and self.humanization_manager.humanization:
                await self.humanization_manager.click_humanized(element)
                return
            
            box = await element.bounding_box()
            if box:
                x_offset = random.uniform(0.3, 0.7) * box['width']
                y_offset = random.uniform(0.3, 0.7) * box['height']
                target_x = box['x'] + x_offset
                target_y = box['y'] + y_offset
                
                # Smooth mouse movement
                steps = random.randint(5, 15)
                current_x = page.mouse._x if hasattr(page.mouse, "_x") else 0
                current_y = page.mouse._y if hasattr(page.mouse, "_y") else 0
                
                for i in range(steps):
                    progress = (i + 1) / steps
                    eased = 1 - (1 - progress) ** 3
                    mid_x = current_x + (target_x - current_x) * eased
                    mid_y = current_y + (target_y - current_y) * eased
                    await page.mouse.move(mid_x, mid_y)
                    await asyncio.sleep(random.uniform(0.01, 0.05))
                
                await self._human_delay(100, 300)
            
            await element.click()
            await self._human_delay(200, 500)
            
        except Exception as e:
            self.logger.warning(f"Human click failed for {selector}: {e}, using fallback")
            await page.locator(selector).click(timeout=timeout)
    
    async def _human_scroll(self, page, direction="down", amount="small"):
        """Scroll with human-like inertia-based behavior."""
        try:
            if amount == "small":
                scroll_distance = random.randint(150, 350)
            elif amount == "medium":
                scroll_distance = random.randint(400, 700)
            else:
                scroll_distance = random.randint(800, 1200)
            
            if direction == "up":
                scroll_distance = -scroll_distance

            if self.humanization_manager and self.humanization_manager.humanization:
                await self.humanization_manager.scroll_humanized(delta_y=scroll_distance)
                return
            
            chunks = random.randint(4, 8)
            chunk_size = scroll_distance / chunks
            
            for i in range(chunks):
                progress = i / chunks
                eased_size = chunk_size * (1 - progress * 0.3)
                await page.mouse.wheel(0, eased_size)
                delay = random.uniform(0.05, 0.15) * (1 - progress * 0.4)
                await asyncio.sleep(delay)
            
            await self._human_delay(300, 700)
            
        except Exception as e:
            self.logger.warning(f"Human scroll failed: {e}")
    
    async def _human_select_option(self, page, selector, value, timeout=10000):
        """Select an option with human-like behavior"""
        try:
            select = page.locator(selector)
            await select.wait_for(state="visible", timeout=timeout)
            
            await self._human_click(page, selector, timeout)
            await self._human_delay(300, 600)
            
            await select.select_option(value)
            await self._human_delay(200, 400)
            
        except Exception as e:
            self.logger.warning(f"Human select failed for {selector}: {e}, using fallback")
            await page.locator(selector).select_option(value, timeout=timeout)

    async def _forced_select_option(self, page, selector: str, label: str = None, value: str = None):
        """
        Force-select an option in a select element, even if it's hidden.
        First tries normal Playwright selection, then falls back to JS.
        Can select by label (text) or value.
        """
        try:
            # First, force visibility on the element and its ancestors
            await page.evaluate(f"""
                () => {{
                    const sel = document.querySelector("{selector}");
                    if (sel) {{
                        let el = sel;
                        while (el && el !== document.body) {{
                            el.style.display = 'block';
                            el.style.visibility = 'visible';
                            el.style.opacity = '1';
                            el.style.overflow = 'visible';
                            el = el.parentElement;
                        }}
                        sel.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
                    }}
                }}
            """)
            await page.wait_for_timeout(300)
            
            # Try Playwright selection
            select_locator = page.locator(selector).first
            try:
                await select_locator.wait_for(state="visible", timeout=3000)
                if label:
                    await select_locator.select_option(label=label)
                elif value:
                    await select_locator.select_option(value=value)
                return True, "playwright"
            except:
                pass
            
            # Fallback: JS-based selection
            if label:
                js_result = await page.evaluate(f"""
                    () => {{
                        const sel = document.querySelector("{selector}");
                        if (sel) {{
                            const options = Array.from(sel.options);
                            const target = options.find(o => o.text === '{label}' || o.text.includes('{label}'));
                            if (target) {{
                                sel.value = target.value;
                                sel.dispatchEvent(new Event('change', {{ bubbles: true }}));
                                return {{ success: true, value: target.value, text: target.text }};
                            }}
                        }}
                        return {{ success: false }};
                    }}
                """)
            elif value:
                js_result = await page.evaluate(f"""
                    () => {{
                        const sel = document.querySelector("{selector}");
                        if (sel) {{
                            sel.value = '{value}';
                            sel.dispatchEvent(new Event('change', {{ bubbles: true }}));
                            return {{ success: true, value: '{value}' }};
                        }}
                        return {{ success: false }};
                    }}
                """)
            else:
                return False, "no label or value provided"
                
            if js_result.get("success"):
                return True, "javascript"
            return False, "failed"
        except Exception as e:
            self.logger.warning(f"_forced_select_option failed: {e}")
            return False, str(e)

    async def _forced_input_text(self, page, selector: str, text: str):
        """
        Force-input text into an input element, even if it's hidden.
        """
        try:
            # Force visibility
            await page.evaluate(f"""
                () => {{
                    const inp = document.querySelector("{selector}");
                    if (inp) {{
                        let el = inp;
                        while (el && el !== document.body) {{
                            el.style.display = 'block';
                            el.style.visibility = 'visible';
                            el.style.opacity = '1';
                            el = el.parentElement;
                        }}
                        inp.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
                    }}
                }}
            """)
            await page.wait_for_timeout(300)
            
            # Try Playwright first
            input_locator = page.locator(selector).first
            try:
                await input_locator.wait_for(state="visible", timeout=3000)
                await input_locator.fill(text)
                return True, "playwright"
            except:
                pass
            
            # Fallback: JS-based input
            js_result = await page.evaluate(f"""
                () => {{
                    const inp = document.querySelector("{selector}");
                    if (inp) {{
                        inp.value = '{text}';
                        inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
                        return {{ success: true }};
                    }}
                    return {{ success: false }};
                }}
            """)
            if js_result.get("success"):
                return True, "javascript"
            return False, "failed"
        except Exception as e:
            self.logger.warning(f"_forced_input_text failed: {e}")
            return False, str(e)

    def connect_sheets(self, sheet_name: str):
        self.logger.info("🔐 Connecting to Google Sheets...")
        self.gc = self._create_gspread_client()
        spreadsheet = self.gc.open_by_key(self.config.get("SHEET_ID", SHEET_ID_DEFAULT))
        self.sheet = spreadsheet.worksheet(sheet_name)
        self.logger.info("✅ Google Sheets connected successfully")
    
    def check_ip_already_used(self, ip_address: str) -> tuple:
        """Check if an IP address has already been used"""
        try:
            if not self.sheet:
                return (False, None)
            
            ip_col_values = self._sheet_col_values(23)  # Column W
            
            for idx, cell_value in enumerate(ip_col_values[1:], start=2):
                if cell_value and ip_address in cell_value:
                    return (True, idx)
            
            return (False, None)
                
        except Exception as e:
            self.logger.error(f"❌ Error checking if IP was used: {e}")
            return (False, None)

    async def rotate_ip(self) -> bool:
        """Rotate IP using iProxy.pro API before launching browser"""
        if not self.proxy_enabled:
            self.logger.info("💡 Proxy disabled - skipping IP rotation")
            return True
        if not self.ip_rotation_url:
            self.logger.warning("⚠️ No IP rotation URL configured - skipping rotation")
            return True
        
        try:
            for attempt in range(1, 3):
                self.logger.info("🔄 Rotating IP address...")
                response = requests.get(self.ip_rotation_url, timeout=15)
                
                if response.status_code == 200:
                    result = response.text.strip()
                    self.logger.info(f"✅ IP rotation response: {result}")
                    
                    if 'ip_rotate_locked' in result.lower():
                        self.logger.warning(f"⚠️ IP rotation is locked: {result}")
                        wait_seconds = 300
                        
                        try:
                            data = json.loads(result)
                            lock_end = data.get('ip_rotate_lock_end', '')
                            lock_minutes_raw = data.get('ip_rotate_minutes_locked', 0)
                            
                            if lock_end:
                                try:
                                    lock_end_dt = datetime.strptime(lock_end, '%Y-%m-%d %H:%M:%S')
                                    calculated_seconds = int((lock_end_dt - datetime.now()).total_seconds())
                                    wait_seconds = max(0, calculated_seconds)
                                except Exception as e:
                                    self.logger.warning(f"⚠️ Could not parse lock_end timestamp: {e}")
                            elif lock_minutes_raw:
                                try:
                                    wait_seconds = int(lock_minutes_raw) * 60
                                except Exception as e:
                                    self.logger.warning(f"⚠️ Could not parse minutes_locked: {e}")
                        except Exception as e:
                            self.logger.warning(f"⚠️ Could not parse lock response: {e}")
                        
                        if wait_seconds > 0:
                            minutes_display = wait_seconds // 60
                            seconds_display = wait_seconds % 60
                            print(f"\n{'='*70}")
                            print(f"🔒 IP ROTATION LOCKED - WAITING FOR UNLOCK")
                            print(f"{'='*70}\n")
                            
                            remaining = wait_seconds
                            while remaining > 0:
                                minutes = remaining // 60
                                seconds = remaining % 60
                                print(f"\r⏳ Waiting for IP unlock: {minutes}m {seconds}s remaining...", end="", flush=True)
                                await asyncio.sleep(1)
                                remaining -= 1
                            
                            print(f"\n✅ IP lock expired - new IP should be active\n", flush=True)
                            await asyncio.sleep(10)
                            return True
                    else:
                        print(f"✅ IP rotated successfully - waiting 10 seconds...")
                        await asyncio.sleep(10)
                        self.last_rotation_time = datetime.now()
                        return True
                else:
                    self.logger.warning(f"⚠️ IP rotation returned status {response.status_code}")
                    await asyncio.sleep(5)
                    return True
            
            self.logger.warning("⚠️ IP rotation still locked; proceeding with current IP")
            return True
                
        except requests.exceptions.Timeout:
            self.logger.warning(f"⚠️ IP rotation request timed out - continuing anyway")
            return True
        except Exception as e:
            self.logger.warning(f"⚠️ Error rotating IP: {e} - continuing anyway")
            return True

    async def cleanup_browser_completely(self, context, profile_id: str):
        """Thoroughly clean up browser data after application"""
        try:
            self.logger.info("\n" + "="*60)
            self.logger.info("🧹 DEEP BROWSER CLEANUP")
            self.logger.info("="*60)
            
            await self._clear_browser_data_context(context)
            self.clear_profile_data(profile_id)
            
            try:
                pages = context.pages
                if len(pages) > 1:
                    for page in pages[1:]:
                        try:
                            await page.close()
                        except:
                            pass
            except Exception as e:
                self.logger.warning(f"⚠️ Could not close extra tabs: {e}")
            
            self.logger.info("✅ Browser cleanup complete")
            
        except Exception as e:
            self.logger.warning(f"⚠️ Error during browser cleanup: {e}")

    def get_adspower_profiles(self) -> list:
        try:
            headers = {}
            if self.adspower_api_key:
                headers["Authorization"] = f"Bearer {self.adspower_api_key}"
            resp = requests.get(
                f"{self.adspower_api_url}/api/v1/user/list",
                params={"page_size": 100},
                headers=headers,
                timeout=10,
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            if data.get("code") != 0:
                return []
            profiles = data.get("data", {}).get("list", [])
            return [{"id": p.get("user_id"), "name": p.get("name", "Unnamed")}
                    for p in profiles if p.get("user_id")]
        except Exception:
            return []

    def select_random_profile(self, exclude: set = None) -> Optional[str]:
        if self.fixed_profile_id:
            self.logger.info(f"🎯 Using fixed AdsPower profile: {self.fixed_profile_id}")
            return self.fixed_profile_id
        if self.profile_id_pool:
            pool = [p for p in self.profile_id_pool if not exclude or p not in exclude]
            if not pool:
                return None
            selected_id = random.choice(pool)
            self.logger.info(f"🎲 Selected AdsPower profile from config pool: {selected_id}")
            return selected_id
        profiles = self.get_adspower_profiles()
        if not profiles:
            self.logger.error("❌ No AdsPower profiles available")
            return None
        if exclude:
            profiles = [p for p in profiles if p['id'] not in exclude]
        if not profiles:
            return None
        selected = random.choice(profiles)
        self.logger.info(f"🎲 Selected AdsPower profile: {selected['name']} ({selected['id']})")
        return selected['id']

    def clear_profile_data(self, profile_id: str) -> bool:
        """Clear all cached data/cookies from AdsPower profile."""
        try:
            self.logger.info(f"🧹 Clearing ALL cached data from profile {profile_id}...")
            headers = {}
            if self.adspower_api_key:
                headers["Authorization"] = f"Bearer {self.adspower_api_key}"
            
            clear_resp = requests.get(
                f"{self.adspower_api_url}/api/v1/user/cache-clear",
                params={"user_ids": profile_id, "cache_type": "all"},
                headers=headers,
                timeout=15
            )
            
            if clear_resp.status_code == 200:
                result = clear_resp.json()
                if result.get("code") == 0:
                    self.logger.info("✅ Profile cache cleared successfully")
                    return True
            
            self.logger.warning("⚠️ Profile clear returned error, continuing anyway...")
            return False
                
        except Exception as e:
            self.logger.warning(f"⚠️ Could not clear profile data: {e}")
            return False

    async def start_adspower_browser(self) -> Optional[str]:
        # Try all available profiles, skipping ones with proxy country mismatch
        tried_profiles = set()
        all_profiles = list(self.profile_id_pool) if self.profile_id_pool else []
        max_attempts = max(len(all_profiles), 1)

        for attempt in range(max_attempts):
            profile_id = self.select_random_profile(exclude=tried_profiles)
            if not profile_id:
                self.logger.error("❌ No more AdsPower profiles to try")
                return None
            tried_profiles.add(profile_id)
            self.current_profile_id = profile_id

            try:
                self.logger.info(f"🛑 Ensuring profile {profile_id} is closed...")
                try:
                    headers = {}
                    if self.adspower_api_key:
                        headers["Authorization"] = f"Bearer {self.adspower_api_key}"
                    
                    close_resp = requests.get(
                        f"{self.adspower_api_url}/api/v1/browser/stop",
                        params={"user_id": profile_id},
                        headers=headers,
                        timeout=10
                    )
                    if close_resp.status_code == 200:
                        self.logger.info("✅ Closed any existing browser instance")
                    await asyncio.sleep(3)
                except Exception as e:
                    self.logger.info(f"⚠️ Could not close existing instance: {e}")
                
                if not self.skip_adspower_cache_clear:
                    self.clear_profile_data(profile_id)
                    await asyncio.sleep(2)
                
                headers = {}
                if self.adspower_api_key:
                    headers["Authorization"] = f"Bearer {self.adspower_api_key}"
                
                self.logger.info(f"🌐 Starting AdsPower browser profile: {profile_id}")
                launch_resp = requests.get(
                    f"{self.adspower_api_url}/api/v1/browser/start",
                    params={
                        "user_id": profile_id, 
                        "open_tabs": 1, 
                        "headless": 0,  # 0 = visible browser, 1 = headless
                        "launch_args": '["--start-maximized", "--window-size=1920,1080", "--force-device-scale-factor=1", "--high-dpi-support=1"]',
                    },
                    headers=headers,
                    timeout=30,
                )
                
                if launch_resp.status_code != 200:
                    self.logger.error(f"❌ Failed to launch AdsPower: HTTP {launch_resp.status_code}")
                    continue

                launch_data = launch_resp.json()
                if launch_data.get("code") != 0:
                    msg = launch_data.get('msg', '')
                    self.logger.error(f"❌ AdsPower launch failed: {msg}")
                    if "country" in msg.lower() or "region" in msg.lower() or "proxy" in msg.lower():
                        self.logger.warning(f"⚠️ Proxy country mismatch on profile {profile_id}, trying next profile...")
                        continue
                    return None
                
                data = launch_data.get("data", {})
                debug_port = data.get("ws", {}).get("playwright")
                if not debug_port:
                    debug_port = data.get("ws", {}).get("selenium")
                
                if not debug_port:
                    self.logger.error("❌ No debugger address returned from AdsPower")
                    continue
                
                self.logger.info(f"🔌 Debug port: {debug_port}")
                await asyncio.sleep(3)
                return debug_port
                
            except Exception as e:
                self.logger.error(f"❌ AdsPower launch failed: {type(e).__name__}: {e}")
                continue

        self.logger.error("❌ All AdsPower profiles failed to launch")
        return None

    # ==========================================================================
    # STAGE 1: Initial Request Info Form (post.edu/request-information/)
    # Steps 1-4: Campus, Area of Study, Program, Next Step
    # ==========================================================================
    async def stage1_request_info(self, page, student_data: Dict[str, str]):
        """
        Stage 1: Initial Request Info Form
        Steps 1-4 from bot flow.txt
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 1: REQUEST INFORMATION FORM")
        self.logger.info("="*60)
        
        try:
            # Navigate to request information page
            try:
                await page.goto(STAGE1_URL, wait_until="networkidle", timeout=60000)
            except Exception as goto_err:
                if "ERR_TUNNEL_CONNECTION_FAILED" in str(goto_err):
                    raise RuntimeError("TUNNEL_ERROR")
                raise
            await page.wait_for_timeout(3000)
            
            # Handle cookie consent popup if present
            try:
                cookie_btn = page.locator("button:has-text('Accept'), button:has-text('I Agree'), button:has-text('Got it'), .cookie-accept, #cookie-accept")
                if await cookie_btn.first.is_visible(timeout=3000):
                    await cookie_btn.first.click()
                    self.logger.info("  ✓ Dismissed cookie consent popup")
                    await page.wait_for_timeout(1000)
            except:
                pass  # No cookie popup
            
            # Wait for form to be ready
            await page.wait_for_timeout(2000)
            
            # Step 1: Select Campus - Choose "Online" from dropdown
            self.logger.info("[Step 1] Selecting Campus: Online...")
            try:
                campus_select = page.locator("select#CampusId")
                await campus_select.wait_for(state="visible", timeout=30000)
                await self._human_delay(300, 600)
                await campus_select.select_option("90")  # Value 90 = Online
                await self._human_delay(500, 1000)
                self.logger.info("  ✓ Campus: Online selected")
            except Exception as e:
                self.logger.error(f"  ✗ Campus selection failed: {e}")
                # Try to take a screenshot for debugging
                try:
                    await page.screenshot(path="debug_stage1_campus_error.png")
                    self.logger.info("  Debug screenshot saved: debug_stage1_campus_error.png")
                except:
                    pass
                raise
            
            # Step 2: Select Area of Study - Choose "Bachelor's"
            self.logger.info("[Step 2] Selecting Area of Study: Bachelor's...")
            try:
                await page.wait_for_timeout(1000)  # Wait for dropdown to populate
                aos_select = page.locator("select#AreaOfStudyID")
                await aos_select.wait_for(state="visible", timeout=10000)
                await self._human_delay(300, 600)
                
                # Select Bachelor's option (data-aos-id="4")
                await aos_select.select_option(label="Bachelor's")
                await self._human_delay(500, 1000)
                self.logger.info("  ✓ Area of Study: Bachelor's selected")
            except Exception as e:
                self.logger.error(f"  ✗ Area of Study selection failed: {e}")
                raise
            
            # Step 3: Select Program - Choose random from available Bachelor's programs
            self.logger.info("[Step 3] Selecting Program...")
            try:
                await page.wait_for_timeout(1500)  # Wait for programs to load
                program_select = page.locator("select#ProgramId")
                await program_select.wait_for(state="visible", timeout=10000)
                await self._human_delay(300, 600)
                
                # Get available program options
                options = await page.evaluate("""
                    () => Array.from(document.querySelectorAll('#ProgramId option'))
                        .filter(o => o.value && o.value !== 'default')
                        .map(o => ({ value: o.value, text: o.textContent.trim() }))
                """)
                
                if not options:
                    raise RuntimeError("No programs available in dropdown")
                
                # Filter to Bachelor's programs and pick random
                selected_program = random.choice(options)
                await program_select.select_option(value=selected_program['value'])
                self.current_program = selected_program['text']
                await self._human_delay(500, 1000)
                self.logger.info(f"  ✓ Program selected: {self.current_program}")
            except Exception as e:
                self.logger.error(f"  ✗ Program selection failed: {e}")
                raise
            
            # Step 4: Click "Next Step" button
            self.logger.info("[Step 4] Clicking 'Next Step' button...")
            try:
                await self._human_delay(500, 1000)
                next_btn = page.locator("button.next-step")
                await next_btn.wait_for(state="visible", timeout=10000)
                await self._human_click(page, "button.next-step")
                await page.wait_for_timeout(2000)
                self.logger.info("  ✓ Next Step clicked")
            except Exception as e:
                self.logger.error(f"  ✗ Next Step click failed: {e}")
                raise
            
            self.stage1_success = True
            self.logger.info("\n✅ Stage 1 completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"\n❌ Stage 1 failed: {e}")
            raise

    # ==========================================================================
    # STAGE 2: Basic Contact Information
    # Steps 5-11: First Name, Last Name, Email, Phone, Zip, Military, Get Started
    # ==========================================================================
    async def stage2_basic_info(self, page, student_data: Dict[str, str]):
        """
        Stage 2: Basic Contact Information
        Steps 5-11 from bot flow.txt
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 2: BASIC CONTACT INFORMATION")
        self.logger.info("="*60)
        
        try:
            await page.wait_for_timeout(2000)
            
            first_name = student_data.get("FIRST_NAME", "")
            last_name = student_data.get("LAST_NAME", "")
            email = student_data.get("EMAIL", "")
            phone = student_data.get("PHONE", "")
            zip_code = student_data.get("ADDRESS_ZIP", "")
            
            # Step 5: First Name
            self.logger.info("[Step 5] Entering First Name...")
            try:
                fname_input = page.locator("input#firstname")
                await fname_input.wait_for(state="visible", timeout=10000)
                await self._human_delay(200, 400)
                await fname_input.fill("")
                await self._humanized_typing(fname_input, first_name)
                self.logger.info(f"  ✓ First Name: {first_name}")
            except Exception as e:
                self.logger.error(f"  ✗ First Name failed: {e}")
                raise
            
            # Step 6: Last Name
            self.logger.info("[Step 6] Entering Last Name...")
            try:
                await self._human_delay(200, 400)
                lname_input = page.locator("input#lastname")
                await lname_input.fill("")
                await self._humanized_typing(lname_input, last_name)
                self.logger.info(f"  ✓ Last Name: {last_name}")
            except Exception as e:
                self.logger.error(f"  ✗ Last Name failed: {e}")
                raise
            
            # Step 7: Email
            self.logger.info("[Step 7] Entering Email...")
            try:
                await self._human_delay(200, 400)
                email_input = page.locator("input#email")
                await email_input.fill("")
                await self._humanized_typing(email_input, email)
                self.logger.info(f"  ✓ Email: {email}")
            except Exception as e:
                self.logger.error(f"  ✗ Email failed: {e}")
                raise
            
            # Step 8: Phone
            self.logger.info("[Step 8] Entering Phone...")
            try:
                await self._human_delay(200, 400)
                phone_input = page.locator("input#dayphone")
                await phone_input.fill("")
                # Extract digits, handle country code: if starts with 1 and 11 digits, skip the 1
                all_digits = re.sub(r"[^0-9]", "", phone)
                if len(all_digits) == 11 and all_digits[0] == '1':
                    phone_digits = all_digits[1:]  # Skip country code
                else:
                    phone_digits = all_digits[-10:] if len(all_digits) >= 10 else all_digits.ljust(10, '0')
                await self._humanized_typing(phone_input, phone_digits)
                self.logger.info(f"  ✓ Phone: {phone_digits}")
            except Exception as e:
                self.logger.error(f"  ✗ Phone failed: {e}")
                raise
            
            # Step 9: Zip Code
            self.logger.info("[Step 9] Entering Zip Code...")
            try:
                await self._human_delay(200, 400)
                zip_input = page.locator("input#postalcode")
                await zip_input.fill("")
                zip_digits = re.sub(r"[^0-9]", "", zip_code)[:5]
                await self._humanized_typing(zip_input, zip_digits)
                self.logger.info(f"  ✓ Zip Code: {zip_digits}")
            except Exception as e:
                self.logger.error(f"  ✗ Zip Code failed: {e}")
                raise
            
            # Step 10: Military Affiliation - Select "No"
            self.logger.info("[Step 10] Selecting Military Affiliation: No...")
            try:
                await self._human_delay(300, 600)
                military_no = page.locator("input#MilitaryAffiliation126")
                await military_no.scroll_into_view_if_needed()
                await self._human_delay(200, 400)
                await military_no.click(force=True)
                self.logger.info("  ✓ Military Affiliation: No")
            except Exception as e:
                self.logger.error(f"  ✗ Military Affiliation failed: {e}")
                raise
            
            # Step 11: Click "Get Started" button
            self.logger.info("[Step 11] Clicking 'Get Started' button...")
            try:
                await self._human_delay(500, 1000)
                submit_btn = page.locator("button#submitBtn")
                await submit_btn.wait_for(state="visible", timeout=10000)
                await self._human_click(page, "button#submitBtn")
                await page.wait_for_timeout(3000)
                self.logger.info("  ✓ Get Started clicked")
            except Exception as e:
                self.logger.error(f"  ✗ Get Started click failed: {e}")
                raise
            
            self.stage2_success = True
            self.logger.info("\n✅ Stage 2 completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"\n❌ Stage 2 failed: {e}")
            raise

    # ==========================================================================
    # STAGE 2.5: Click "Apply Now" button to proceed to full application
    # Step 12 from bot flow.txt
    # ==========================================================================
    async def stage2_click_apply_now(self, page):
        """
        Stage 2.5: Click Apply Now button to go to full application
        Step 12 from bot flow.txt
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 2.5: CLICK APPLY NOW")
        self.logger.info("="*60)
        
        try:
            await page.wait_for_timeout(2000)
            
            # Step 12: Click "Apply Now" button/link
            self.logger.info("[Step 12] Clicking 'Apply Now' button...")
            try:
                # Try multiple selectors for the Apply Now button
                apply_selectors = [
                    "a.wp-block-button__link:has-text('Apply Now')",
                    "a:has-text('Apply Now')",
                    f"a[href*='{APPLICATION_URL}']",
                ]
                
                apply_clicked = False
                for selector in apply_selectors:
                    try:
                        apply_btn = page.locator(selector).first
                        if await apply_btn.count() > 0:
                            await apply_btn.wait_for(state="visible", timeout=5000)
                            await self._human_delay(500, 1000)
                            await apply_btn.click()
                            apply_clicked = True
                            self.logger.info("  ✓ Apply Now clicked")
                            break
                    except Exception:
                        continue
                
                if not apply_clicked:
                    # Fallback: Navigate directly to application URL
                    self.logger.info("  Apply Now button not found, navigating directly...")
                    await page.goto(APPLICATION_URL, wait_until="domcontentloaded", timeout=60000)
                    self.logger.info("  ✓ Navigated to application page")
                
                await page.wait_for_timeout(3000)
            except Exception as e:
                self.logger.error(f"  ✗ Apply Now click failed: {e}")
                # Try direct navigation as last resort
                await page.goto(APPLICATION_URL, wait_until="domcontentloaded", timeout=60000)
            
            self.logger.info("\n✅ Stage 2.5 completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"\n❌ Stage 2.5 failed: {e}")
            raise

    # ==========================================================================
    # STAGE 3: Program Information (Full Application Form)
    # Steps 13-14: Online selection, Area of Study, Degree Level
    # ==========================================================================
    async def stage3_program_info(self, page, student_data: Dict[str, str]):
        """
        Stage 3: Program Information
        Steps 13-14 from bot flow.txt
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 3: PROGRAM INFORMATION")
        self.logger.info("="*60)
        
        try:
            await page.wait_for_timeout(3000)
            # Skip networkidle wait - page already loaded
            
            # Take debug screenshot
            try:
                await page.screenshot(path="debug_stage3_start.png")
                self.logger.info("  Debug screenshot saved: debug_stage3_start.png")
            except:
                pass
            
            # Step 13: Select Online and Area of Study
            self.logger.info("[Step 13] Selecting Online and Area of Study...")
            try:
                # Click Online radio button - use flexible selector
                online_radio = page.locator("input[type='radio'][value='online'], input.gfield-choice-input[value='online']").first
                await online_radio.wait_for(state="visible", timeout=20000)
                await self._human_delay(300, 600)
                
                # Scroll into view and click with JavaScript for reliability
                await online_radio.scroll_into_view_if_needed()
                await page.evaluate("el => el.click()", await online_radio.element_handle())
                self.logger.info("  > Online radio clicked via JS")
                
                # Also dispatch change event to trigger form logic
                await page.evaluate("el => el.dispatchEvent(new Event('change', { bubbles: true }))", await online_radio.element_handle())
                
                # Wait for dropdown to be enabled after clicking Online
                await page.wait_for_timeout(2000)
                
                # Step 13a: Handle "Online Degree" field (name='input_27') - required field
                try:
                    self.logger.info("  > Looking for Online Degree field (input_27)...")
                    online_degree_select = page.locator("select[name='input_27'], select[id*='_27']").first
                    
                    # Wait for it to be visible
                    try:
                        await online_degree_select.wait_for(state="visible", timeout=8000)
                    except:
                        self.logger.warning("  ⚠ Online Degree field not visible, skipping")
                        online_degree_select = None
                    
                    if online_degree_select:
                        # Check if disabled
                        is_disabled = await online_degree_select.get_attribute("disabled")
                        if not is_disabled:
                            # Select the first non-placeholder option
                            await page.evaluate(
                                """(sel) => {
                                    for (let opt of sel.options) {
                                        if (opt.value && !opt.text.toLowerCase().includes('please') && !opt.text.toLowerCase().includes('choose') && !opt.text.toLowerCase().includes('select')) {
                                            sel.value = opt.value;
                                            sel.dispatchEvent(new Event('change', { bubbles: true }));
                                            return opt.text;
                                        }
                                    }
                                }""",
                                await online_degree_select.element_handle()
                            )
                            selected_text = await online_degree_select.input_value()
                            self.logger.info(f"  > Online Degree selected via JavaScript")
                except Exception as e:
                    self.logger.warning(f"  ⚠ Online Degree field handling failed: {e}")
                
                # Find Area of Study dropdown (find it first, then check enabled state)
                aos_select = page.locator("select[name='input_28'], select[id*='_28']").first
                await aos_select.wait_for(state="visible", timeout=15000)
                
                # Wait up to 30 seconds for the select to be enabled
                self.logger.info("  > Waiting for Area of Study dropdown to enable...")
                for attempt in range(15):
                    is_disabled = await aos_select.get_attribute("disabled")
                    if not is_disabled:
                        self.logger.info(f"  > Area of Study dropdown is now enabled (attempt {attempt + 1})")
                        break
                    self.logger.info(f"  ... Still disabled (attempt {attempt + 1}/15)")
                    await page.wait_for_timeout(2000)
                else:
                    # Take debug screenshot before failing
                    await page.screenshot(path="debug_dropdown_disabled.png")
                    raise Exception("Area of Study dropdown never became enabled after 30 seconds")

                # Wait for AJAX options to actually populate (enabled ≠ options loaded)
                self.logger.info("  > Waiting for Area of Study options to load...")
                for pop_attempt in range(20):
                    opt_count = await page.evaluate(
                        "(sel) => sel.options.length",
                        await aos_select.element_handle(),
                    )
                    if opt_count > 1:
                        self.logger.info(f"  > Area of Study has {opt_count} options (attempt {pop_attempt + 1})")
                        break
                    self.logger.info(f"  ... Options not yet loaded ({opt_count}) (attempt {pop_attempt + 1}/20)")
                    await page.wait_for_timeout(1500)
                else:
                    await page.screenshot(path="debug_dropdown_empty.png")
                    raise Exception("Area of Study dropdown options never populated after 30 seconds")

                await self._human_delay(300, 600)
                
                # Build program candidate pool based on GUI/config selections
                has_explicit_selection = bool(self.selected_programs)
                configured_pool = self.selected_programs if has_explicit_selection else BACHELOR_PROGRAMS
                configured_candidates = [
                    p for p in configured_pool
                    if p.strip().lower() not in self.IGNORE_PROGRAMS and not self._is_program_ineligible(p)
                ]
                if not configured_candidates and not has_explicit_selection:
                    configured_candidates = [
                        p for p in BACHELOR_PROGRAMS
                        if p.strip().lower() not in self.IGNORE_PROGRAMS and not self._is_program_ineligible(p)
                    ]

                # Keep only options that actually exist in the current dropdown
                available_options = await page.evaluate(
                    r"""
                    (sel) => Array.from(sel.options || [])
                        .map(o => (o.textContent || '').trim())
                        .filter(t => t && !/please\s+choose|please\s+select|select|choose/i.test(t))
                    """,
                    await aos_select.element_handle(),
                )
                non_gc_options = [
                    o for o in available_options
                    if "graduate certificate" not in self._normalize_program_name(o)
                ]
                # Note: degree_aligned_options is NOT applied here — the Area of Study dropdown
                # lists plain program names (e.g. "Accounting") without degree labels. Only the
                # Degree Level dropdown (Step 14) needs to filter by "bachelor"/"associate".
                eligible_options = [
                    o for o in (non_gc_options or available_options)
                    if not self._is_program_ineligible(o)
                ]

                if len(eligible_options) < len(available_options):
                    skipped = len(available_options) - len(eligible_options)
                    self.logger.info(f"  > Skipping {skipped} ineligible program option(s) (e.g. Graduate Certificate)")

                # Map configured names to available dropdown labels (supports base-name matching).
                # Also log what the dropdown actually contains for easier debugging.
                self.logger.info(f"  > Dropdown has {len(eligible_options)} eligible option(s): {eligible_options[:8]}{'...' if len(eligible_options) > 8 else ''}")
                candidate_programs = []
                for wanted in configured_candidates:
                    wn = self._normalize_program_name(wanted)
                    wb = self._normalize_program_name(self._base_program_name(wanted))
                    matched = None
                    # 1st pass: exact normalized match (full name or base name)
                    for opt in eligible_options:
                        on = self._normalize_program_name(opt)
                        ob = self._normalize_program_name(self._base_program_name(opt))
                        if on == wn or on == wb or ob == wn or ob == wb:
                            matched = opt
                            break
                    # 2nd pass: substring match (option contains wanted text, or vice versa)
                    if not matched:
                        for opt in eligible_options:
                            on = self._normalize_program_name(opt)
                            ob = self._normalize_program_name(self._base_program_name(opt))
                            if wn in on or wb in on or on in wn or ob in wn:
                                matched = opt
                                break
                    if matched:
                        candidate_programs.append(matched)

                # De-duplicate while preserving order.
                candidate_programs = list(dict.fromkeys(candidate_programs))

                if not candidate_programs:
                    if has_explicit_selection:
                        raise Exception(
                            "None of the configured SELECTED_PROGRAMS were found in eligible dropdown options. "
                            f"Configured: {', '.join(self.selected_programs[:5])}... | "
                            f"Available ({len(eligible_options)}): {', '.join(eligible_options[:10])}"
                        )
                    candidate_programs = eligible_options or BACHELOR_PROGRAMS

                if self.randomize_program:
                    selected_program = random.choice(candidate_programs)
                    self.logger.info(f"  > Program mode: random ({len(candidate_programs)} candidates)")
                else:
                    preferred = (student_data.get("PROGRAM", "") or "").strip()
                    pn = self._normalize_program_name(preferred)
                    pb = self._normalize_program_name(self._base_program_name(preferred))
                    selected_program = next(
                        (
                            opt for opt in candidate_programs
                            if self._normalize_program_name(opt) in (pn, pb)
                            or self._normalize_program_name(self._base_program_name(opt)) in (pn, pb)
                        ),
                        candidate_programs[0]
                    )
                    self.logger.info(f"  > Program mode: fixed ({selected_program})")
                
                await aos_select.select_option(label=selected_program)
                self.current_program = selected_program
                await self._human_delay(500, 1000)
                self.logger.info(f"  ✓ Area of Study: {selected_program}")
            except Exception as e:
                self.logger.error(f"  ✗ Online/Area of Study selection failed: {e}")
                # Screenshot for debugging
                try:
                    await page.screenshot(path="debug_stage3_error.png")
                except:
                    pass
                raise
            
            # Step 14: Select Degree Level based on launcher setting
            self.logger.info(f"[Step 14] Selecting Degree Level (mode: {self.degree_mode})...")
            try:
                await page.wait_for_timeout(1500)
                degree_select = page.locator("select[name='input_27'], select:has(option:text('Please Choose a Degree Level'))").first
                await degree_select.wait_for(state="visible", timeout=15000)
                await self._human_delay(300, 600)

                def _is_eligible_degree(opt_text: str) -> bool:
                    lt = (opt_text or "").strip().lower()
                    if "graduate certificate" in lt:
                        return False
                    return ("bachelor" in lt) or ("associate" in lt)

                # Try current/other candidate courses until one exposes Bachelors/Associate degree options.
                tried_programs = []
                remaining_programs = [p for p in candidate_programs if p != selected_program]
                program_attempt_order = [selected_program] + remaining_programs
                selected_degree = None

                for program_choice in program_attempt_order:
                    tried_programs.append(program_choice)

                    if program_choice != self.current_program:
                        await aos_select.select_option(label=program_choice)
                        self.current_program = program_choice
                        self.logger.info(
                            f"  > Retrying with another Area of Study to avoid Graduate Certificate: {program_choice}"
                        )
                        await page.wait_for_timeout(1400)
                        await self._human_delay(250, 500)

                    # Collect non-placeholder options from the degree dropdown
                    degree_options = await page.evaluate(
                        r"""
                        (sel) => {
                            const bad = ['please choose', 'please select', 'select', 'choose'];
                            const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
                            const lower = (s) => norm(s).toLowerCase();
                            return Array.from(sel.options || [])
                                .map(o => ({ value: o.value, text: norm(o.textContent || '') }))
                                .filter(o => o.value && !bad.some(b => lower(o.text).includes(b)));
                        }
                        """,
                        await degree_select.element_handle(),
                    )

                    if not degree_options:
                        self.logger.warning("  ⚠ No usable degree options found for this course, trying another...")
                        continue

                    eligible_degree_options = [o for o in degree_options if _is_eligible_degree(o["text"])]
                    if not eligible_degree_options:
                        self._mark_program_ineligible(
                            program_choice,
                            "No Associate/Bachelors degree option available (Graduate Certificate only or incompatible).",
                        )
                        self.logger.warning(
                            "  ⚠ Course only has ineligible degree options (e.g. Graduate Certificate). Trying another course..."
                        )
                        continue

                    mode = self.degree_mode
                    if mode == "bachelors":
                        selected_degree = next(
                            (o for o in eligible_degree_options if "bachelor" in o["text"].lower()),
                            eligible_degree_options[0],
                        )
                    elif mode == "undergraduate":
                        selected_degree = next(
                            (o for o in eligible_degree_options if "bachelor" in o["text"].lower()),
                            next((o for o in eligible_degree_options if "associate" in o["text"].lower()), eligible_degree_options[0]),
                        )
                    elif mode == "random":
                        selected_degree = random.choice(eligible_degree_options)
                    else:
                        selected_degree = next(
                            (o for o in eligible_degree_options if "bachelor" in o["text"].lower()),
                            eligible_degree_options[0],
                        )

                    await degree_select.select_option(value=selected_degree["value"])
                    self.current_degree = selected_degree["text"].strip()
                    await self._human_delay(500, 1000)
                    self.logger.info(f"  ✓ Degree Level selected: {selected_degree['text']}")
                    break

                if selected_degree is None:
                    raise IneligibleProgramRetryNeeded(
                        "No eligible Bachelors/Associate degree option found after trying courses: "
                        + ", ".join([p for p in tried_programs if p]),
                        flagged_programs=[p for p in tried_programs if p],
                    )
            except Exception as e:
                self.logger.error(f"  ✗ Degree Level selection failed: {e}")
                raise
            
            self.logger.info("\n✅ Stage 3 completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"\n❌ Stage 3 failed: {e}")
            raise

    # ==========================================================================
    # STAGE 4: Contact Information
    # Steps 15-30: Names, email, pronoun, citizenship, address, phone, agreement
    # ==========================================================================
    async def stage4_contact_info(self, page, student_data: Dict[str, str]):
        """
        Stage 4: Contact Information
        Steps 15-30 from bot flow.txt
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 4: CONTACT INFORMATION")
        self.logger.info("="*60)
        
        try:
            await page.wait_for_timeout(2000)
            
            first_name = student_data.get("FIRST_NAME", "")
            last_name = student_data.get("LAST_NAME", "")
            email = student_data.get("EMAIL", "")
            gender = (student_data.get("GENDER", "") or "").strip()
            zip_code = student_data.get("ADDRESS_ZIP", "")
            state = student_data.get("ADDRESS_STATE", "")
            address = student_data.get("ADDRESS1", "")
            city = student_data.get("ADDRESS_CITY", "")
            phone = student_data.get("PHONE", "")
            
            # Step 15: First Name
            self.logger.info("[Step 15] Entering First Name...")
            try:
                fname_input = page.locator("input[name='input_13.3'], input[id*='_13_3']").first
                await fname_input.wait_for(state="visible", timeout=15000)
                await self._human_delay(200, 400)
                await fname_input.fill("")
                await self._humanized_typing(fname_input, first_name)
                self.logger.info(f"  ✓ First Name: {first_name}")
            except Exception as e:
                self.logger.error(f"  ✗ First Name failed: {e}")
                raise
            
            # Step 16: Last Name
            self.logger.info("[Step 16] Entering Last Name...")
            try:
                await self._human_delay(200, 400)
                lname_input = page.locator("input[name='input_13.6'], input[id*='_13_6']").first
                await lname_input.fill("")
                await self._humanized_typing(lname_input, last_name)
                self.logger.info(f"  ✓ Last Name: {last_name}")
            except Exception as e:
                self.logger.error(f"  ✗ Last Name failed: {e}")
                raise
            
            # Step 17: Email
            self.logger.info("[Step 17] Entering Email...")
            try:
                await self._human_delay(200, 400)
                email_input = page.locator("input[name='input_80'], input[id*='_80']:not([id*='_80_2'])").first
                await email_input.fill("")
                await self._humanized_typing(email_input, email)
                self.logger.info(f"  ✓ Email: {email}")
            except Exception as e:
                self.logger.error(f"  ✗ Email failed: {e}")
                raise
            
            # Step 18: Confirmation Email
            self.logger.info("[Step 18] Entering Confirmation Email...")
            try:
                await self._human_delay(200, 400)
                email_confirm = page.locator("input[name='input_80_2'], input[id*='_80_2']").first
                await email_confirm.fill("")
                await self._humanized_typing(email_confirm, email)
                self.logger.info(f"  ✓ Confirmation Email: {email}")
            except Exception as e:
                self.logger.error(f"  ✗ Confirmation Email failed: {e}")
                raise
            
            # Step 19: Pronoun selection based on gender
            self.logger.info("[Step 19] Selecting Pronoun...")
            try:
                await self._human_delay(300, 600)
                pronoun_select = page.locator("select[name='input_331'], select[id*='_331']").first
                await pronoun_select.wait_for(state="visible", timeout=10000)
                
                g = gender.lower()
                male_markers = ("m", "male", "man", "boy", "he", "him", "his")
                female_markers = ("f", "female", "woman", "girl", "she", "her", "hers")

                if any(g == marker or g.startswith(marker + " ") for marker in male_markers):
                    await pronoun_select.select_option(label="He, Him, His")
                    self.logger.info(f"  ✓ Pronoun: He, Him, His (from gender='{gender}')")
                elif any(g == marker or g.startswith(marker + " ") for marker in female_markers):
                    await pronoun_select.select_option(label="She, Her, Hers")
                    self.logger.info(f"  ✓ Pronoun: She, Her, Hers (from gender='{gender}')")
                else:
                    # Default to male when value is unexpected to avoid leaving placeholder selected.
                    await pronoun_select.select_option(label="He, Him, His")
                    self.logger.warning(
                        f"  ⚠ Unknown gender value '{gender}'. Defaulted pronoun to He, Him, His"
                    )
            except Exception as e:
                self.logger.warning(f"  ⚠ Pronoun selection failed: {e}")
            
            # Step 20: Chosen Name (use First Name)
            self.logger.info("[Step 20] Entering Chosen Name...")
            try:
                await self._human_delay(200, 400)
                # Try to find the chosen name field (may have different ID)
                chosen_name_selectors = [
                    "input[name*='chosen']",
                    "input[id*='chosen']",
                    "input[aria-label*='Chosen']",
                ]
                for selector in chosen_name_selectors:
                    try:
                        chosen_input = page.locator(selector).first
                        if await chosen_input.count() > 0:
                            await chosen_input.fill("")
                            await self._humanized_typing(chosen_input, first_name)
                            self.logger.info(f"  ✓ Chosen Name: {first_name}")
                            break
                    except:
                        continue
            except Exception as e:
                self.logger.warning(f"  ⚠ Chosen Name failed (may be optional): {e}")
            
            # Step 21: Citizenship - US Citizen
            self.logger.info("[Step 21] Selecting Citizenship: US Citizen...")
            try:
                await self._human_delay(300, 600)
                # Use forced selection for hidden dropdown
                success = await self._forced_select_option(page, "select[name='input_32']", label="US Citizen")
                if not success:
                    # Fallback to try direct selection
                    citizen_select = page.locator("select[name='input_32'], select[id*='_32']").first
                    await citizen_select.select_option(label="US Citizen")
                self.logger.info("  ✓ Citizenship: US Citizen")
            except Exception as e:
                self.logger.error(f"  ✗ Citizenship selection failed: {e}")
                raise
            
            # Step 22: Zip Code
            self.logger.info("[Step 22] Entering Zip Code...")
            try:
                await self._human_delay(200, 400)
                zip_input = page.locator("input[name='input_237'], input[id*='_237']").first
                await zip_input.fill("")
                zip_digits = re.sub(r"[^0-9]", "", zip_code)[:5]
                await self._humanized_typing(zip_input, zip_digits)
                self.logger.info(f"  ✓ Zip Code: {zip_digits}")
            except Exception as e:
                self.logger.error(f"  ✗ Zip Code failed: {e}")
                raise
            
            # Step 23: State selection
            self.logger.info("[Step 23] Selecting State...")
            try:
                await self._human_delay(300, 600)
                state_select = page.locator("select[name='input_239'], select[id*='_239']").first
                await state_select.wait_for(state="visible", timeout=10000)
                
                # Convert state abbreviation to full name if needed
                state_map = {
                    "AL":"Alabama","AK":"Alaska","AZ":"Arizona","AR":"Arkansas","CA":"California","CO":"Colorado",
                    "CT":"Connecticut","DE":"Delaware","FL":"Florida","GA":"Georgia","HI":"Hawaii","ID":"Idaho",
                    "IL":"Illinois","IN":"Indiana","IA":"Iowa","KS":"Kansas","KY":"Kentucky","LA":"Louisiana",
                    "ME":"Maine","MD":"Maryland","MA":"Massachusetts","MI":"Michigan","MN":"Minnesota","MS":"Mississippi",
                    "MO":"Missouri","MT":"Montana","NE":"Nebraska","NV":"Nevada","NH":"New Hampshire","NJ":"New Jersey",
                    "NM":"New Mexico","NY":"New York","NC":"North Carolina","ND":"North Dakota","OH":"Ohio","OK":"Oklahoma",
                    "OR":"Oregon","PA":"Pennsylvania","RI":"Rhode Island","SC":"South Carolina","SD":"South Dakota",
                    "TN":"Tennessee","TX":"Texas","UT":"Utah","VT":"Vermont","VA":"Virginia","WA":"Washington",
                    "WV":"West Virginia","WI":"Wisconsin","WY":"Wyoming","DC":"District of Columbia"
                }
                state_full = state_map.get(state.upper(), state)
                await state_select.select_option(label=state_full)
                self.logger.info(f"  ✓ State: {state_full}")
            except Exception as e:
                self.logger.error(f"  ✗ State selection failed: {e}")
                raise
            
            # Step 24: Address
            self.logger.info("[Step 24] Entering Address...")
            try:
                await self._human_delay(200, 400)
                addr_input = page.locator("input[name='input_233'], input[id*='_233']").first
                await addr_input.fill("")
                await self._humanized_typing(addr_input, address)
                self.logger.info(f"  ✓ Address: {address}")
            except Exception as e:
                self.logger.error(f"  ✗ Address failed: {e}")
                raise
            
            # Step 25: City
            self.logger.info("[Step 25] Entering City...")
            try:
                await self._human_delay(200, 400)
                city_input = page.locator("input[name='input_235'], input[id*='_235']").first
                await city_input.fill("")
                await self._humanized_typing(city_input, city)
                self.logger.info(f"  ✓ City: {city}")
            except Exception as e:
                self.logger.error(f"  ✗ City failed: {e}")
                raise
            
            # Step 26: Country - United States
            self.logger.info("[Step 26] Selecting Country: United States...")
            try:
                await self._human_delay(300, 600)
                country_select = page.locator("select[name='input_236'], select[id*='_236']").first
                await country_select.wait_for(state="visible", timeout=10000)
                await country_select.select_option(label="United States")
                self.logger.info("  ✓ Country: United States")
            except Exception as e:
                self.logger.warning(f"  ⚠ Country selection failed: {e}")
            
            # Step 27: Phone Country Code - United States
            self.logger.info("[Step 27] Selecting Phone Country Code...")
            try:
                await self._human_delay(300, 600)
                # Click to open the country code dropdown
                country_code_btn = page.locator("div.iti__selected-country-primary").first
                if await country_code_btn.count() > 0:
                    await country_code_btn.click()
                    await page.wait_for_timeout(500)
                    
                    # Select United States (+1)
                    us_option = page.locator("li[data-country-code='us']").first
                    if await us_option.count() > 0:
                        await us_option.click()
                        self.logger.info("  ✓ Phone Country Code: US (+1)")
            except Exception as e:
                self.logger.warning(f"  ⚠ Phone Country Code selection failed: {e}")
            
            # Step 28: Phone Number
            self.logger.info("[Step 28] Entering Phone Number...")
            try:
                await self._human_delay(200, 400)
                phone_input = page.locator("input[id*='_17_raw'], input.iti__tel-input, input[type='tel']").first
                await phone_input.click()
                await phone_input.fill("")
                # Extract digits, handle country code: if starts with 1 and 11 digits, skip the 1
                all_digits = re.sub(r"[^0-9]", "", phone)
                if len(all_digits) == 11 and all_digits[0] == '1':
                    phone_digits = all_digits[1:]  # Skip country code
                else:
                    phone_digits = all_digits[-10:] if len(all_digits) >= 10 else all_digits.ljust(10, '0')
                
                # Ensure we have exactly 10 digits for US phone validation
                if len(phone_digits) < 10:
                    self.logger.warning(f"  ⚠ Phone number too short ({len(phone_digits)} digits), padding with zeros")
                    phone_digits = phone_digits.ljust(10, '0')
                
                await self._humanized_typing(phone_input, phone_digits)
                
                # Trigger validation events for ITI phone library
                await page.evaluate("""(selector) => {
                    const input = document.querySelector(selector);
                    if (input) {
                        input.dispatchEvent(new Event('input', { bubbles: true }));
                        input.dispatchEvent(new Event('change', { bubbles: true }));
                        input.dispatchEvent(new Event('blur', { bubbles: true }));
                    }
                }""", "input.iti__tel-input, input[type='tel']")
                await page.wait_for_timeout(500)
                
                self.logger.info(f"  ✓ Phone: {phone_digits}")
            except Exception as e:
                self.logger.error(f"  ✗ Phone failed: {e}")
                raise
            
            # Step 29: Agreement Checkbox
            self.logger.info("[Step 29] Checking Agreement Checkbox...")
            try:
                await self._human_delay(300, 600)
                agreement_checkbox = page.locator("input[name='input_361.1'], input[id*='_361_1'], input[type='checkbox'][value='I agree']").first
                await agreement_checkbox.scroll_into_view_if_needed()
                await self._human_delay(200, 400)
                if not await agreement_checkbox.is_checked():
                    await agreement_checkbox.click(force=True)
                self.logger.info("  ✓ Agreement checkbox checked")
            except Exception as e:
                self.logger.error(f"  ✗ Agreement checkbox failed: {e}")
                raise
            
            # Step 30: Click Next button
            self.logger.info("[Step 30] Clicking 'Next' button...")
            try:
                await self._human_delay(500, 1000)
                next_btn = page.locator("input[data-submission-type='next'], input.gform_next_button, button:has-text('Next')").first
                await next_btn.wait_for(state="visible", timeout=10000)
                await next_btn.click()
                await page.wait_for_timeout(3000)
                self.logger.info("  ✓ Next button clicked")
            except Exception as e:
                self.logger.error(f"  ✗ Next button click failed: {e}")
                raise
            
            self.logger.info("\n✅ Stage 4 completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"\n❌ Stage 4 failed: {e}")
            raise

    # ==========================================================================
    # STAGE 5: Personal Information
    # Steps 31-40: Gender, Ethnicity, DOB, SSN, Education, Employment, Military
    # ==========================================================================
    async def stage5_personal_info(self, page, student_data: Dict[str, str]):
        """
        Stage 5: Personal Information
        Steps 31-40 from bot flow.txt
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 5: PERSONAL INFORMATION")
        self.logger.info("="*60)
        
        try:
            await page.wait_for_timeout(3000)

            # Some form versions show Previous Education here instead of Personal Information.
            is_previous_education_page = await self._safe_page_evaluate(
                page,
                """
                () => {
                    const bodyText = (document.body && document.body.innerText) ? document.body.innerText : "";
                    return /General\\s+Education\\s+Information/i.test(bodyText)
                        || /Highest\\s+Level\\s+of\\s+Education\\s+Completed/i.test(bodyText);
                }
                """,
            )
            if is_previous_education_page:
                self.logger.info("Detected Previous Education page variant; using adaptive stage handler")
                return await self.stage5_previous_education(page, student_data)
            
            # DEBUG: Check form page structure (Gravity Forms multi-page)
            try:
                page_info = await self._safe_page_evaluate(page, """
                    () => {
                        const pages = document.querySelectorAll('[class*="gform_page"]');
                        const visiblePages = Array.from(pages).filter(p => 
                            getComputedStyle(p).display !== 'none' && 
                            getComputedStyle(p).visibility !== 'hidden'
                        );
                        
                        // Check for fieldsets, sections, or other containers
                        const fieldsets = document.querySelectorAll('fieldset, .gfield, .gfield_section');
                        const sections = Array.from(document.querySelectorAll('[class*="section"], [class*="page"], [id*="page"]')).map(s => ({
                            id: s.id,
                            className: s.className,
                            display: getComputedStyle(s).display,
                            children: s.querySelectorAll('select, input').length
                        }));
                        
                        // Find where Gender select is located
                        const genderSelect = document.querySelector("select[name='input_14']");
                        let genderContainer = null;
                        if (genderSelect) {
                            let parent = genderSelect.parentElement;
                            while (parent) {
                                if (parent.className && (parent.className.includes('page') || parent.className.includes('section') || parent.tagName === 'FIELDSET')) {
                                    genderContainer = {
                                        tag: parent.tagName,
                                        id: parent.id,
                                        className: parent.className,
                                        display: getComputedStyle(parent).display
                                    };
                                    break;
                                }
                                parent = parent.parentElement;
                            }
                        }
                        
                        return {
                            totalPages: pages.length,
                            visiblePagesCount: visiblePages.length,
                            visiblePageIds: visiblePages.map(p => p.id || p.className).slice(0, 5),
                            sectionCount: sections.length,
                            sectionsWithInputs: sections.filter(s => s.children > 0).slice(0, 10),
                            genderContainer: genderContainer
                        };
                    }
                """)
                self.logger.info(f"  DEBUG: Page structure: {page_info}")
            except Exception as e:
                self.logger.warning(f"  DEBUG: Could not get page structure: {e}")
            
            # Wait for page to fully load and scroll to see Stage 5 fields
            await self._safe_page_evaluate(page, "window.scrollTo(0, 0)")
            await page.wait_for_timeout(2000)
            
            # Debug screenshot to see current state
            try:
                await page.screenshot(path="debug_stage5_start.png")
                self.logger.info("  Debug screenshot saved: debug_stage5_start.png")
            except:
                pass
            
            # DEBUG: Enumerate all select elements on the page
            try:
                selects = await self._safe_page_evaluate(page, """
                    () => {
                        return Array.from(document.querySelectorAll('select')).map(s => ({
                            id: s.id,
                            name: s.name,
                            className: s.className,
                            optionsCount: s.options.length,
                            firstOption: s.options[0]?.text || '',
                            visible: s.offsetParent !== null
                        }));
                    }
                """)
                self.logger.info(f"  DEBUG: Found {len(selects)} select elements:")
                for s in selects:
                    self.logger.info(f"    - id={s.get('id')}, name={s.get('name')}, opts={s.get('optionsCount')}, visible={s.get('visible')}, first={s.get('firstOption')[:30]}")
            except Exception as e:
                self.logger.warning(f"  DEBUG: Could not enumerate selects: {e}")
            
            gender = student_data.get("GENDER", "M")
            ssn = student_data.get("SSN", "")
            dob_month = student_data.get("DOB_MONTH", "01")
            dob_day = student_data.get("DOB_DAY", "01")
            dob_year = student_data.get("DOB_YEAR", "1990")
            parent_first = (student_data.get("PARENT1_FIRST_NAME", "") or "").strip()
            parent_last = (student_data.get("PARENT1_LAST_NAME", "") or "").strip()
            parent_phone = (student_data.get("PARENT1_PHONE", "") or "").strip()
            
            # Step 31: Gender selection
            self.logger.info("[Step 31] Selecting Gender...")
            try:
                await self._human_delay(300, 600)
                
                # Use JavaScript to find and scroll to the Gender select
                gender_js = await self._safe_page_evaluate(page, """
                    () => {
                        const sel = document.querySelector("select[name='input_14']");
                        if (sel) {
                            // Scroll it into view
                            sel.scrollIntoView({ behavior: 'smooth', block: 'center' });
                            return {
                                found: true, 
                                id: sel.id, 
                                visible: sel.offsetParent !== null,
                                options: Array.from(sel.options).map(o => o.text)
                            };
                        }
                        return { found: false };
                    }
                """)
                self.logger.info(f"  DEBUG: Gender select JS result: {gender_js}")
                
                if not gender_js.get("found"):
                    raise Exception("Gender select not found in DOM")
                
                # Wait a bit for scroll
                await page.wait_for_timeout(1000)
                
                # Force visibility on entire ancestor chain via JS
                await self._safe_page_evaluate(page, """
                    () => {
                        const sel = document.querySelector("select[name='input_14']");
                        if (sel) {
                            // Force all ancestors to be visible
                            let el = sel;
                            while (el && el !== document.body) {
                                el.style.display = 'block';
                                el.style.visibility = 'visible';
                                el.style.opacity = '1';
                                el.style.overflow = 'visible';
                                el = el.parentElement;
                            }
                            // Also remove any hidden classes
                            sel.classList.remove('hidden', 'invisible', 'gform_hidden');
                        }
                    }
                """)
                await page.wait_for_timeout(500)
                
                # Now try to find it with Playwright
                gender_select = page.locator("select[name='input_14']").first
                
                # Try waiting for visibility first
                visible = False
                try:
                    await gender_select.wait_for(state="visible", timeout=5000)
                    visible = True
                except:
                    self.logger.warning("  Gender select still not visible, attempting JS-based selection...")
                
                target_value = "Male" if gender.upper().startswith("M") else "Female"
                
                if visible:
                    await gender_select.select_option(label=target_value)
                    self.logger.info(f"  > Gender: {target_value} (via Playwright)")
                else:
                    # Use JavaScript to set the value directly
                    js_result = await page.evaluate(f"""
                        () => {{
                            const sel = document.querySelector("select[name='input_14']");
                            if (sel) {{
                                // Find the option with matching text
                                const options = Array.from(sel.options);
                                const target = options.find(o => o.text === '{target_value}');
                                if (target) {{
                                    sel.value = target.value;
                                    sel.dispatchEvent(new Event('change', {{ bubbles: true }}));
                                    return {{ success: true, value: target.value }};
                                }}
                            }}
                            return {{ success: false }};
                        }}
                    """)
                    if js_result.get("success"):
                        self.logger.info(f"  > Gender: {target_value} (via JavaScript)")
                    else:
                        raise Exception("JS-based gender selection failed")
                        
            except Exception as e:
                self.logger.error(f"  X Gender selection failed: {e}")
                raise
            
            # Step 32: Ethnicity - White
            self.logger.info("[Step 32] Selecting Ethnicity: White...")
            try:
                await self._human_delay(300, 600)
                ethnicity_label = self.race_preference if self.race_preference and self.race_preference.lower() != "random" else "White"
                success, method = await self._forced_select_option(page, "select[name='input_30']", ethnicity_label)
                if success:
                    self.logger.info(f"  > Ethnicity: {ethnicity_label} ({method})")
                else:
                    raise Exception(f"Ethnicity selection failed: {method}")
            except Exception as e:
                self.logger.error(f"  X Ethnicity selection failed: {e}")
                raise
            
            # Step 33: Birth Month
            self.logger.info("[Step 33] Selecting Birth Month...")
            try:
                await self._human_delay(300, 600)
                month_int = max(1, min(12, int(str(dob_month))))
                month_value = str(month_int)
                month_label_short = datetime(2000, month_int, 1).strftime("%b")
                month_label_long = datetime(2000, month_int, 1).strftime("%B")

                attempts = [
                    {"value": month_value},
                    {"value": str(month_int).zfill(2)},
                    {"label": month_label_short},
                    {"label": month_label_long},
                ]
                success = False
                method = ""
                for attempt in attempts:
                    ok, how = await self._forced_select_option(page, "select[id*='_15_1']", **attempt)
                    if ok:
                        success = True
                        method = how
                        break

                if success:
                    self.logger.info(f"  > Birth Month: {month_int} ({method})")
                else:
                    raise Exception("Birth Month selection failed")
            except Exception as e:
                self.logger.error(f"  X Birth Month selection failed: {e}")
                raise
            
            # Step 34: Birth Day
            self.logger.info("[Step 34] Selecting Birth Day...")
            try:
                await self._human_delay(300, 600)
                day_int = max(1, min(31, int(str(dob_day))))
                attempts = [
                    {"value": str(day_int)},
                    {"value": str(day_int).zfill(2)},
                    {"label": str(day_int)},
                ]
                success = False
                method = ""
                for attempt in attempts:
                    ok, how = await self._forced_select_option(page, "select[id*='_15_2']", **attempt)
                    if ok:
                        success = True
                        method = how
                        break

                if success:
                    self.logger.info(f"  > Birth Day: {day_int} ({method})")
                else:
                    raise Exception("Birth Day selection failed")
            except Exception as e:
                self.logger.error(f"  X Birth Day selection failed: {e}")
                raise
            
            # Step 35: Birth Year
            self.logger.info("[Step 35] Selecting Birth Year...")
            try:
                await self._human_delay(300, 600)
                year_text = str(dob_year).strip()[:4]
                attempts = [
                    {"value": year_text},
                    {"label": year_text},
                ]
                success = False
                method = ""
                for attempt in attempts:
                    ok, how = await self._forced_select_option(page, "select[id*='_15_3']", **attempt)
                    if ok:
                        success = True
                        method = how
                        break

                if success:
                    self.logger.info(f"  > Birth Year: {year_text} ({method})")
                else:
                    raise Exception("Birth Year selection failed")
            except Exception as e:
                self.logger.error(f"  X Birth Year selection failed: {e}")
                raise

            # Ensure DOB selects are not still on placeholder values.
            try:
                dob_validation = await self._safe_page_evaluate(
                    page,
                    """
                    () => {
                        const getState = (sel) => {
                            if (!sel) return { ok: false, value: '', text: '', index: -1 };
                            const idx = sel.selectedIndex;
                            const opt = idx >= 0 ? sel.options[idx] : null;
                            const text = (opt && opt.text) ? opt.text.trim() : '';
                            const value = (sel.value || '').trim();
                            const placeholder = /day|month|year|select|choose/i.test(text);
                            return {
                                ok: idx > 0 && !!value && !placeholder,
                                value,
                                text,
                                index: idx,
                            };
                        };
                        const month = getState(document.querySelector("select[id*='_15_1']"));
                        const day = getState(document.querySelector("select[id*='_15_2']"));
                        const year = getState(document.querySelector("select[id*='_15_3']"));
                        return { ok: month.ok && day.ok && year.ok, month, day, year };
                    }
                    """,
                )
                if not dob_validation.get("ok"):
                    raise Exception(f"DOB select validation failed: {dob_validation}")
                self.logger.info("  > DOB validation: selected month/day/year are non-placeholder")
            except Exception as e:
                self.logger.error(f"  X DOB validation failed: {e}")
                raise

            # Step 35B: Parent/Guardian #1 required fields (form variant)
            self.logger.info("[Step 35B] Filling Parent/Guardian #1 required fields when present...")
            try:
                await self._human_delay(300, 600)

                if not parent_first:
                    parent_first = (student_data.get("FIRST_NAME") or "").strip()
                if not parent_last:
                    parent_last = (student_data.get("LAST_NAME") or "").strip()
                if not parent_phone:
                    parent_phone = (student_data.get("PHONE") or "").strip()

                parent_phone_fmt = self._format_us_phone(parent_phone)

                async def _fill_input_by_label_fragments(label_fragments: List[str], value: str, input_kind: str = "text"):
                    if not value:
                        return {"success": False, "reason": "empty value"}
                    return await self._safe_page_evaluate(
                        page,
                        """
                        ({ labelFragments, value, inputKind }) => {
                            const norm = (s) => (s || '').replace(/\\s+/g, ' ').trim().toLowerCase();
                            const labels = Array.from(document.querySelectorAll('label'));
                            const fragments = (labelFragments || []).map(norm).filter(Boolean);

                            const matchesLabel = (txt) => {
                                const t = norm(txt);
                                return fragments.some((f) => t.includes(f));
                            };

                            const findInputNearLabel = (label) => {
                                if (!label) return null;
                                if (label.htmlFor) {
                                    const linked = document.getElementById(label.htmlFor);
                                    if (linked && linked.tagName === 'INPUT') return linked;
                                }

                                const field = label.closest('.gfield, .ginput_container, fieldset, .gform_page, .gform_body') || label.parentElement;
                                if (field) {
                                    const preferred = inputKind === 'tel'
                                        ? field.querySelector("input[type='tel'], input[name*='phone' i], input[id*='phone' i]")
                                        : field.querySelector("input[type='text'], input[type='email'], input:not([type]), input[type='tel']");
                                    if (preferred) return preferred;
                                }

                                let sib = label.nextElementSibling;
                                while (sib) {
                                    const candidate = sib.matches && sib.matches('input') ? sib : (sib.querySelector ? sib.querySelector('input') : null);
                                    if (candidate) return candidate;
                                    sib = sib.nextElementSibling;
                                }
                                return null;
                            };

                            const targetLabel = labels.find((l) => matchesLabel(l.textContent));
                            if (!targetLabel) return { success: false, reason: 'label not found', fragments };

                            const input = findInputNearLabel(targetLabel);
                            if (!input) return { success: false, reason: 'input not found' };

                            input.scrollIntoView({ behavior: 'instant', block: 'center' });
                            input.value = value;
                            input.dispatchEvent(new Event('input', { bubbles: true }));
                            input.dispatchEvent(new Event('change', { bubbles: true }));
                            input.dispatchEvent(new Event('blur', { bubbles: true }));

                            return {
                                success: true,
                                label: (targetLabel.textContent || '').trim(),
                                inputName: input.name || '',
                                inputId: input.id || '',
                            };
                        }
                        """,
                        {"labelFragments": label_fragments, "value": value, "inputKind": input_kind},
                    )

                first_result = await _fill_input_by_label_fragments(
                    [
                        "parent/guardian #1 name",
                        "parent/guardian #1 first name",
                        "parent guardian #1 first name",
                        "parent/guardian 1 first name",
                        "parent 1 first name",
                        "first name",
                    ],
                    parent_first,
                    "text",
                )
                last_result = await _fill_input_by_label_fragments(
                    [
                        "parent/guardian #1 last name",
                        "parent guardian #1 last name",
                        "parent/guardian 1 last name",
                        "parent 1 last name",
                        "last name",
                    ],
                    parent_last,
                    "text",
                )
                phone_result = await _fill_input_by_label_fragments(
                    [
                        "parent/guardian #1 phone number",
                        "parent guardian #1 phone number",
                        "parent/guardian 1 phone",
                        "parent 1 phone",
                        "phone number",
                    ],
                    parent_phone_fmt,
                    "tel",
                )

                parent_address = (student_data.get("ADDRESS1") or "").strip()
                address_result = await _fill_input_by_label_fragments(
                    [
                        "parent/guardian #1 address",
                        "parent guardian #1 address",
                        "parent/guardian 1 address",
                        "parent 1 address",
                        "parent address",
                        "address",
                    ],
                    parent_address,
                    "text",
                )

                self.logger.info(f"  > Parent first-name fill: {first_result}")
                self.logger.info(f"  > Parent last-name fill: {last_result}")
                self.logger.info(f"  > Parent phone fill: {phone_result}")
                self.logger.info(f"  > Parent address fill: {address_result}")
            except Exception as e:
                self.logger.warning(f"  X Parent/Guardian #1 fill step failed: {e}")
            
            # Step 36: SSN
            self.logger.info("[Step 36] Entering SSN...")
            try:
                await self._human_delay(200, 400)
                ssn_digits = re.sub(r"[^0-9]", "", ssn)[:9]
                success, method = await self._forced_input_text(page, "input[name='input_25']", ssn_digits)
                if success:
                    self.logger.info(f"  > SSN: ***-**-{ssn_digits[-4:]} ({method})")
                else:
                    raise Exception(f"SSN entry failed: {method}")
            except Exception as e:
                self.logger.error(f"  X SSN entry failed: {e}")
                raise
            
            # Step 37: Previous Education - Select "No"
            self.logger.info("[Step 37] Selecting Previous College Education: No...")
            try:
                await self._human_delay(300, 600)
                success, method = await self._forced_select_option(page, "select[name='input_29']", label="No")
                if success:
                    self.logger.info(f"  > Previous College Education: No ({method})")
                else:
                    raise Exception(f"Previous Education selection failed: {method}")
            except Exception as e:
                self.logger.warning(f"  X Previous Education selection failed: {e}")
            
            # Step 38: Employment Status - Not Employed
            self.logger.info("[Step 38] Selecting Employment Status: Not Employed...")
            try:
                await self._human_delay(300, 600)
                # Force visibility on the radio button's container
                await page.evaluate("""
                    () => {
                        const radios = document.querySelectorAll("input[name='input_369']");
                        radios.forEach(r => {
                            let el = r;
                            while (el && el !== document.body) {
                                el.style.display = 'block';
                                el.style.visibility = 'visible';
                                el = el.parentElement;
                            }
                        });
                    }
                """)
                await page.wait_for_timeout(300)
                
                # Try Playwright first
                try:
                    employment_radio = page.locator("label:has(input[name='input_369'][value='Not Employed']), label[for*='_369_0']").first
                    await employment_radio.wait_for(state="visible", timeout=3000)
                    await employment_radio.click()
                    self.logger.info("  > Employment Status: Not Employed (playwright)")
                except:
                    # Fallback to JS
                    js_result = await page.evaluate("""
                        () => {
                            const radio = document.querySelector("input[name='input_369'][value='Not Employed']");
                            if (radio) {
                                radio.checked = true;
                                radio.dispatchEvent(new Event('change', { bubbles: true }));
                                return { success: true };
                            }
                            return { success: false };
                        }
                    """)
                    if js_result.get("success"):
                        self.logger.info("  > Employment Status: Not Employed (javascript)")
                    else:
                        self.logger.warning("  X Employment Status selection failed")
            except Exception as e:
                self.logger.warning(f"  X Employment Status selection failed: {e}")
            
            # Step 40: Military Affiliation - No affiliation
            self.logger.info("[Step 40] Selecting Military Affiliation: No affiliation...")
            try:
                await self._human_delay(300, 600)
                # Force visibility
                await page.evaluate("""
                    () => {
                        const radios = document.querySelectorAll("input[name='input_202']");
                        radios.forEach(r => {
                            let el = r;
                            while (el && el !== document.body) {
                                el.style.display = 'block';
                                el.style.visibility = 'visible';
                                el = el.parentElement;
                            }
                        });
                    }
                """)
                await page.wait_for_timeout(300)
                
                # Try Playwright first
                try:
                    military_radio = page.locator("input[name='input_202'][value='No affiliation'], input[id*='_202_0']").first
                    await military_radio.wait_for(state="visible", timeout=3000)
                    await military_radio.click(force=True)
                    self.logger.info("  > Military Affiliation: No affiliation (playwright)")
                except:
                    # Fallback to JS
                    js_result = await page.evaluate("""
                        () => {
                            const radio = document.querySelector("input[name='input_202'][value='No affiliation']");
                            if (radio) {
                                radio.checked = true;
                                radio.dispatchEvent(new Event('change', { bubbles: true }));
                                return { success: true };
                            }
                            return { success: false };
                        }
                    """)
                    if js_result.get("success"):
                        self.logger.info("  > Military Affiliation: No affiliation (javascript)")
                    else:
                        self.logger.warning("  X Military Affiliation selection failed")
            except Exception as e:
                self.logger.warning(f"  X Military Affiliation selection failed: {e}")
            
            # Final Submit
            self.logger.info("[Final] Looking for Next/Submit button...")
            try:
                await self._human_delay(500, 1000)

                # Scroll to bottom so button is in view
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(1000)

                # All possible button selectors: Next pages + final submit
                submit_selectors = [
                    "input#gform_next_button_46_169",
                    "input[id^='gform_next_button_'][data-submission-type='next']",
                    "input[type='submit']",
                    "button[type='submit']",
                    "input.gform_button",
                    "button.gform_button",
                    "input.gform_next_button",
                    "button.gform_next_button",
                    "input[value='Submit']",
                    "button:has-text('Submit')",
                    "button:has-text('Next')",
                ]

                clicked = False
                for selector in submit_selectors:
                    try:
                        btns = page.locator(selector)
                        count = await btns.count()
                        for i in range(count):
                            btn = btns.nth(i)
                            try:
                                await btn.scroll_into_view_if_needed()
                                await page.wait_for_timeout(300)
                                await self._human_delay(300, 600)
                                await btn.click(force=True, timeout=4000)
                                self.logger.info(f"  ✓ Clicked button: {selector}")
                                clicked = True
                                break
                            except:
                                continue
                        if clicked:
                            break
                    except:
                        continue

                if not clicked:
                    js_next = await page.evaluate(
                        """
                        () => {
                            const btn = document.querySelector(
                                "input#gform_next_button_46_169, input[id^='gform_next_button_'][data-submission-type='next'], input.gform_next_button[data-submission-type='next'], input.gform_next_button, input[type='submit'], button[type='submit']"
                            );
                            if (!btn) return { success: false, reason: 'button not found' };
                            btn.scrollIntoView({ behavior: 'instant', block: 'center' });
                            btn.click();
                            return { success: true, id: btn.id || null, value: btn.value || null };
                        }
                        """
                    )
                    if js_next.get("success"):
                        self.logger.info(f"  ✓ Clicked button via JS fallback: {js_next}")
                        clicked = True

                if not clicked:
                    self.logger.error("  ✗ Could not find visible Next/Submit button — raising error")
                    raise Exception("Submit button not found or not visible")

                await page.wait_for_timeout(8000)
            except Exception as e:
                self.logger.warning(f"  ⚠ Submit button click failed: {e}")
                raise

            # Continue to the next page: Previous Education / Educational Background
            await self.stage5_previous_education(page, student_data)

            self.logger.info("\n✅ Stage 5 completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"\n❌ Stage 5 failed: {e}")
            raise

    async def stage5_previous_education(self, page, student_data: Dict[str, str]):
        """Handle the Previous Education page variant using question-text matching."""
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 5B: PREVIOUS EDUCATION")
        self.logger.info("="*60)

        async def _select_by_question(question_text: str, preferred_answers: List[str]):
            result = await self._safe_page_evaluate(
                page,
                """
                ({ questionText, preferredAnswers }) => {
                    const norm = (s) => (s || '').replace(/\\s+/g, ' ').trim().toLowerCase();
                    const q = norm(questionText);
                    const labels = Array.from(document.querySelectorAll('label'));

                    const findSelectForLabel = (label) => {
                        if (!label) return null;
                        if (label.htmlFor) {
                            const linked = document.getElementById(label.htmlFor);
                            if (linked && linked.tagName === 'SELECT') return linked;
                        }
                        const field = label.closest('.gfield, fieldset, .gform_body, .gform_page');
                        if (field) {
                            const inField = field.querySelector('select');
                            if (inField) return inField;
                        }
                        let sib = label.nextElementSibling;
                        while (sib) {
                            const candidate = sib.matches && sib.matches('select') ? sib : sib.querySelector ? sib.querySelector('select') : null;
                            if (candidate) return candidate;
                            sib = sib.nextElementSibling;
                        }
                        return null;
                    };

                    const labelMatch = labels.find((l) => norm(l.textContent).includes(q));
                    if (!labelMatch) {
                        return { success: false, reason: 'label not found' };
                    }

                    const select = findSelectForLabel(labelMatch);
                    if (!select) {
                        return { success: false, reason: 'select not found' };
                    }

                    const options = Array.from(select.options || []);
                    const placeholders = ['please choose', 'please select', 'select', 'choose'];

                    let target = null;
                    for (const wantedRaw of preferredAnswers || []) {
                        const wanted = norm(wantedRaw);
                        target = options.find((o) => {
                            const text = norm(o.text);
                            return text === wanted || text.includes(wanted);
                        });
                        if (target) break;
                    }

                    if (!target) {
                        target = options.find((o) => {
                            const text = norm(o.text);
                            return o.value && !placeholders.some((p) => text.includes(p));
                        });
                    }

                    if (!target) {
                        return { success: false, reason: 'no valid option found' };
                    }

                    select.value = target.value;
                    select.dispatchEvent(new Event('input', { bubbles: true }));
                    select.dispatchEvent(new Event('change', { bubbles: true }));
                    return { success: true, selected: target.text, value: target.value };
                }
                """,
                {"questionText": question_text, "preferredAnswers": preferred_answers},
            )
            return result

        async def _choose_radio_no(question_text: str):
            result = await self._safe_page_evaluate(
                page,
                """
                ({ questionText }) => {
                    const norm = (s) => (s || '').replace(/\\s+/g, ' ').trim().toLowerCase();
                    const q = norm(questionText);
                    const labels = Array.from(document.querySelectorAll('label'));

                    const questionLabel = labels.find((l) => norm(l.textContent).includes(q));
                    const scope = questionLabel ? (questionLabel.closest('.gfield, fieldset, .gform_page') || document) : document;

                    const noLabel = Array.from(scope.querySelectorAll('label')).find((l) => {
                        const t = norm(l.textContent);
                        return t === 'no' || t.endsWith(' no') || t.includes(' no ');
                    });

                    if (noLabel) {
                        if (noLabel.htmlFor) {
                            const input = document.getElementById(noLabel.htmlFor);
                            if (input && input.type === 'radio') {
                                input.checked = true;
                                input.dispatchEvent(new Event('change', { bubbles: true }));
                                return { success: true, method: 'input' };
                            }
                        }
                        noLabel.click();
                        return { success: true, method: 'label' };
                    }

                    const noRadio = Array.from(scope.querySelectorAll('input[type="radio"]')).find((r) => {
                        const val = norm(r.value);
                        return val === 'no' || val.includes('no');
                    });
                    if (noRadio) {
                        noRadio.checked = true;
                        noRadio.dispatchEvent(new Event('change', { bubbles: true }));
                        return { success: true, method: 'radio' };
                    }

                    return { success: false, reason: 'no radio option found' };
                }
                """,
                {"questionText": question_text},
            )
            return result

        try:
            await page.wait_for_timeout(1200)

            self.logger.info("[Step PE-1] Highest Level of Education Completed...")
            await self._human_delay(200, 500)
            highest = await _select_by_question(
                "Highest Level of Education Completed",
                [
                    "High School Diploma",
                    "High School",
                    "GED",
                ],
            )
            self.logger.info(f"  > Highest Level result: {highest}")

            self.logger.info("[Step PE-2] Graduated high school within the last year...")
            await self._human_delay(200, 500)
            recent_grad = await _select_by_question(
                "Have you graduated high school within the last year",
                ["No", "N"],
            )
            self.logger.info(f"  > Recent graduation result: {recent_grad}")

            self.logger.info("[Step PE-3] Plan on transferring in credits...")
            await self._human_delay(200, 500)
            transfer = await _select_by_question(
                "Do you plan on transferring in credits",
                ["No", "N"],
            )
            self.logger.info(f"  > Transfer credits result: {transfer}")

            self.logger.info("[Step PE-4] College State...")
            await self._human_delay(200, 500)
            state_value = (student_data.get("ADDRESS_STATE", "") or "").strip()
            state_choices = [state_value] if state_value else []
            state_choices.extend(["Connecticut", "CT", "Florida", "FL"])  # fallback options
            college_state = await _select_by_question("College State", state_choices)
            self.logger.info(f"  > College state result: {college_state}")

            self.logger.info("[Step PE-5] Did you attend another college? -> No")
            await self._human_delay(200, 500)
            another_college = await _choose_radio_no("Did you attend another college")
            self.logger.info(f"  > Another college result: {another_college}")

            self.logger.info("[Step PE-Final] Clicking Next...")
            await self._human_delay(300, 700)
            next_selectors = [
                "input#gform_next_button_46_169",
                "input[id^='gform_next_button_'][data-submission-type='next']",
                "input.gform_next_button",
                "button.gform_next_button",
                "input[value*='Next']",
                "button:has-text('Next')",
            ]
            clicked = False
            for selector in next_selectors:
                btn = page.locator(selector).first
                try:
                    if await btn.count() > 0:
                        await btn.scroll_into_view_if_needed()
                        await page.wait_for_timeout(250)
                        await btn.click(force=True, timeout=4000)
                        self.logger.info(f"  > Clicked Next using {selector}")
                        clicked = True
                        break
                except Exception:
                    continue

            if not clicked:
                js_next = await self._safe_page_evaluate(
                    page,
                    """
                    () => {
                        const btn = document.querySelector(
                            "input#gform_next_button_46_169, input[id^='gform_next_button_'][data-submission-type='next'], input.gform_next_button[data-submission-type='next'], input.gform_next_button"
                        );
                        if (!btn) return { success: false, reason: 'button not found' };
                        btn.scrollIntoView({ behavior: 'instant', block: 'center' });
                        btn.click();
                        return { success: true, id: btn.id || null, value: btn.value || null };
                    }
                    """,
                )
                if js_next.get("success"):
                    self.logger.info(f"  > Clicked Next via JS fallback: {js_next}")
                    clicked = True

            if not clicked:
                raise Exception("Could not click Next on Previous Education page")

            await page.wait_for_timeout(5000)
            self.logger.info("\n✅ Stage 5B (Previous Education) completed successfully")

            # Continue to the Disclosures + Signature + Submit page
            await self.stage7_disclosures(page, student_data)
            return True
        except Exception as e:
            self.logger.error(f"\n❌ Stage 5B failed: {e}")
            raise

    async def stage7_disclosures(self, page, student_data: Dict[str, str]):
        """
        Handle the Confirmation and Disclosures page:
        - Scroll and accept Terms 1 (Transfer Credit / FA Advisor disclosures)
        - Scroll and accept Terms 2 (High School Attestation)
        - Draw initials signature on canvas
        - Click Submit
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 7: DISCLOSURES & SUBMISSION")
        self.logger.info("="*60)

        try:
            await page.wait_for_timeout(3000)

            # Step D-1: Scroll Terms 1 container and check its checkbox
            self.logger.info("[Step D-1] Scrolling and accepting Transfer Credit / FA Advisor disclosures...")
            await self._human_delay(500, 1000)
            await self._safe_page_evaluate(page, """
                () => {
                    const container = document.getElementById('gw_terms_175');
                    if (container) {
                        container.scrollTop = container.scrollHeight;
                    }
                }
            """)
            await page.wait_for_timeout(2000)
            try:
                cb1 = page.locator("input#choice_46_175_1")
                await cb1.wait_for(state="attached", timeout=5000)
                # Force-enable if still disabled, then click
                await self._safe_page_evaluate(page, """
                    () => {
                        const cb = document.getElementById('choice_46_175_1');
                        if (cb) { cb.disabled = false; cb.removeAttribute('disabled'); }
                    }
                """)
                await cb1.click(force=True)
                self.logger.info("  ✓ Terms 1 checkbox accepted")
            except Exception as e:
                self.logger.warning(f"  ! Terms 1 checkbox via JS fallback ({e})")
                await self._safe_page_evaluate(page, """
                    () => {
                        const cb = document.getElementById('choice_46_175_1');
                        if (cb) {
                            cb.disabled = false;
                            cb.removeAttribute('disabled');
                            cb.checked = true;
                            cb.dispatchEvent(new Event('change', { bubbles: true }));
                        }
                    }
                """)
                self.logger.info("  ✓ Terms 1 checkbox accepted (JS)")

            await self._human_delay(400, 800)

            # Step D-2: Scroll Terms 2 container and check its checkbox
            self.logger.info("[Step D-2] Scrolling and accepting High School Attestation disclosure...")
            await self._human_delay(500, 1000)
            await self._safe_page_evaluate(page, """
                () => {
                    const container = document.getElementById('gw_terms_276');
                    if (container) {
                        container.scrollTop = container.scrollHeight;
                    }
                }
            """)
            await page.wait_for_timeout(2000)
            try:
                cb2 = page.locator("input#choice_46_276_1")
                await cb2.wait_for(state="attached", timeout=5000)
                await self._safe_page_evaluate(page, """
                    () => {
                        const cb = document.getElementById('choice_46_276_1');
                        if (cb) { cb.disabled = false; cb.removeAttribute('disabled'); }
                    }
                """)
                await cb2.click(force=True)
                self.logger.info("  ✓ Terms 2 checkbox accepted")
            except Exception as e:
                self.logger.warning(f"  ! Terms 2 checkbox via JS fallback ({e})")
                await self._safe_page_evaluate(page, """
                    () => {
                        const cb = document.getElementById('choice_46_276_1');
                        if (cb) {
                            cb.disabled = false;
                            cb.removeAttribute('disabled');
                            cb.checked = true;
                            cb.dispatchEvent(new Event('change', { bubbles: true }));
                        }
                    }
                """)
                self.logger.info("  ✓ Terms 2 checkbox accepted (JS)")

            await self._human_delay(400, 800)

            # Step D-3: Draw signature (initials) on the canvas
            first_name = (student_data.get("FIRST_NAME") or "").strip()
            last_name = (student_data.get("LAST_NAME") or "").strip()
            self.logger.info(f"[Step D-3] Drawing signature for {first_name} {last_name}...")
            await self._draw_canvas_signature(page, first_name, last_name)

            await self._human_delay(500, 1000)

            # Step D-4: Click Submit
            self.logger.info("[Step D-4] Clicking Submit button...")
            await self._human_delay(300, 700)
            submit_clicked = False
            submit_selectors = [
                "input#gform_submit_button_46",
                "input[type='submit'][id*='gform_submit']",
                "input[type='submit']",
                "button[type='submit']",
            ]
            for sel in submit_selectors:
                try:
                    btn = page.locator(sel).first
                    if await btn.count() > 0:
                        await btn.scroll_into_view_if_needed()
                        await page.wait_for_timeout(300)
                        await btn.click(force=True, timeout=5000)
                        self.logger.info(f"  ✓ Submit clicked: {sel}")
                        submit_clicked = True
                        break
                except Exception:
                    continue

            if not submit_clicked:
                js_result = await self._safe_page_evaluate(page, """
                    () => {
                        const btn = document.getElementById('gform_submit_button_46')
                            || document.querySelector("input[type='submit']")
                            || document.querySelector("button[type='submit']");
                        if (!btn) return { success: false };
                        btn.scrollIntoView({ behavior: 'instant', block: 'center' });
                        btn.click();
                        return { success: true };
                    }
                """)
                if js_result.get("success"):
                    self.logger.info("  ✓ Submit clicked (JS fallback)")
                    submit_clicked = True

            if not submit_clicked:
                raise Exception("Could not find or click Submit button")

            # Wait for submit outcome: confirmation message, URL change, or validation error.
            self.logger.info("  > Waiting for post-submit confirmation...")
            submit_confirmed = False
            max_wait_seconds = int(self.config.get("SUBMIT_CONFIRM_TIMEOUT_SECONDS", "30"))
            for elapsed in range(max_wait_seconds):
                # Success indicators for Gravity Forms and generic thank-you pages.
                success_found = await self._safe_page_evaluate(
                    page,
                    """
                    () => {
                        const selectors = [
                            '#gform_confirmation_message_46',
                            '.gform_confirmation_message',
                            '.gform_confirmation_wrapper',
                            '#gform_confirmation_wrapper_46',
                        ];
                        if (selectors.some(sel => document.querySelector(sel))) return true;
                        const text = (document.body && document.body.innerText || '').toLowerCase();
                        return text.includes('thank you')
                            || text.includes('application submitted')
                            || text.includes('submission received')
                            || text.includes('we received your application');
                    }
                            """,
                )
                if success_found:
                    submit_confirmed = True
                    break

                # Detect form validation errors quickly so row gets a meaningful failure reason.
                validation_msg = await self._safe_page_evaluate(
                    page,
                    r"""
                    () => {
                        const errSel = [
                            '.validation_error',
                            '.gform_validation_errors',
                            '.gfield_validation_message',
                            '.validation_message',
                        ];
                        for (const sel of errSel) {
                            const el = document.querySelector(sel);
                            if (el && (el.textContent || '').trim()) {
                                return (el.textContent || '').replace(/\s+/g, ' ').trim();
                            }
                        }
                        return '';
                    }
                    """,
                )
                if validation_msg:
                    raise Exception(f"Submission blocked by validation: {validation_msg[:180]}")

                if elapsed in (4, 9, 14, 19, 24):
                    self.logger.info(f"  > Still waiting for confirmation... ({elapsed + 1}s)")
                await asyncio.sleep(1)

            if not submit_confirmed:
                self.logger.warning(
                    f"  ⚠ No explicit confirmation detected after {max_wait_seconds}s; continuing"
                )

            self.logger.info("\n✅ Stage 7 (Disclosures) completed — application submitted!")
            return True

        except Exception as e:
            self.logger.error(f"\n❌ Stage 7 (Disclosures) failed: {e}")
            raise

    async def _draw_canvas_signature(self, page, first_name: str, last_name: str):
        """
        Draw the first and last initials on the Gravity Forms signature canvas.
        Uses JS canvas 2D API directly — immune to scroll-coordinate drift.
        E.g. "John Smith" → draws 'J' on left half, 'S' on right half.
        """
        first_initial = (first_name[0].upper() if first_name else 'X')
        last_initial  = (last_name[0].upper()  if last_name  else 'X')

        # Stroke paths: list-of-strokes, each stroke is list of [x,y] in unit space (0-1)
        LETTER_STROKES = {
            'A': [[[0.50,0.05],[0.15,0.95]],[[0.50,0.05],[0.85,0.95]],[[0.28,0.60],[0.72,0.60]]],
            'B': [[[0.22,0.05],[0.22,0.95]],[[0.22,0.05],[0.68,0.05],[0.84,0.15],[0.84,0.42],[0.68,0.50],[0.22,0.50]],[[0.22,0.50],[0.72,0.50],[0.90,0.60],[0.90,0.82],[0.72,0.95],[0.22,0.95]]],
            'C': [[[0.85,0.22],[0.70,0.08],[0.50,0.05],[0.25,0.10],[0.10,0.30],[0.10,0.50],[0.10,0.70],[0.25,0.90],[0.50,0.95],[0.70,0.92],[0.85,0.78]]],
            'D': [[[0.22,0.05],[0.22,0.95]],[[0.22,0.05],[0.55,0.05],[0.85,0.20],[0.92,0.50],[0.85,0.80],[0.55,0.95],[0.22,0.95]]],
            'E': [[[0.80,0.05],[0.22,0.05],[0.22,0.95],[0.80,0.95]],[[0.22,0.50],[0.65,0.50]]],
            'F': [[[0.80,0.05],[0.22,0.05],[0.22,0.95]],[[0.22,0.50],[0.68,0.50]]],
            'G': [[[0.85,0.22],[0.70,0.08],[0.50,0.05],[0.25,0.10],[0.10,0.30],[0.10,0.50],[0.10,0.70],[0.25,0.90],[0.50,0.95],[0.70,0.92],[0.85,0.78],[0.85,0.55],[0.55,0.55]]],
            'H': [[[0.22,0.05],[0.22,0.95]],[[0.78,0.05],[0.78,0.95]],[[0.22,0.50],[0.78,0.50]]],
            'I': [[[0.30,0.05],[0.70,0.05]],[[0.50,0.05],[0.50,0.95]],[[0.30,0.95],[0.70,0.95]]],
            'J': [[[0.30,0.05],[0.70,0.05]],[[0.55,0.05],[0.55,0.75],[0.50,0.88],[0.36,0.95],[0.22,0.88],[0.18,0.75]]],
            'K': [[[0.22,0.05],[0.22,0.95]],[[0.82,0.05],[0.22,0.52]],[[0.22,0.52],[0.82,0.95]]],
            'L': [[[0.22,0.05],[0.22,0.95],[0.82,0.95]]],
            'M': [[[0.10,0.95],[0.10,0.05],[0.50,0.58],[0.90,0.05],[0.90,0.95]]],
            'N': [[[0.15,0.95],[0.15,0.05],[0.85,0.95],[0.85,0.05]]],
            'O': [[[0.50,0.05],[0.80,0.10],[0.95,0.30],[0.95,0.50],[0.95,0.70],[0.80,0.90],[0.50,0.95],[0.20,0.90],[0.05,0.70],[0.05,0.50],[0.05,0.30],[0.20,0.10],[0.50,0.05]]],
            'P': [[[0.22,0.05],[0.22,0.95]],[[0.22,0.05],[0.68,0.05],[0.86,0.18],[0.86,0.42],[0.68,0.52],[0.22,0.52]]],
            'Q': [[[0.50,0.05],[0.80,0.10],[0.95,0.30],[0.95,0.50],[0.95,0.70],[0.80,0.90],[0.50,0.95],[0.20,0.90],[0.05,0.70],[0.05,0.50],[0.05,0.30],[0.20,0.10],[0.50,0.05]],[[0.62,0.72],[0.88,0.95]]],
            'R': [[[0.22,0.05],[0.22,0.95]],[[0.22,0.05],[0.68,0.05],[0.86,0.18],[0.86,0.42],[0.68,0.52],[0.22,0.52]],[[0.50,0.52],[0.88,0.95]]],
            'S': [[[0.82,0.20],[0.70,0.07],[0.50,0.05],[0.28,0.10],[0.18,0.25],[0.22,0.42],[0.40,0.50],[0.60,0.58],[0.78,0.73],[0.78,0.85],[0.65,0.93],[0.50,0.95],[0.28,0.92],[0.18,0.80]]],
            'T': [[[0.10,0.05],[0.90,0.05]],[[0.50,0.05],[0.50,0.95]]],
            'U': [[[0.15,0.05],[0.15,0.70],[0.20,0.85],[0.35,0.95],[0.50,0.95],[0.65,0.95],[0.80,0.85],[0.85,0.70],[0.85,0.05]]],
            'V': [[[0.10,0.05],[0.50,0.95],[0.90,0.05]]],
            'W': [[[0.05,0.05],[0.25,0.95],[0.50,0.52],[0.75,0.95],[0.95,0.05]]],
            'X': [[[0.15,0.05],[0.85,0.95]],[[0.85,0.05],[0.15,0.95]]],
            'Y': [[[0.15,0.05],[0.50,0.52]],[[0.85,0.05],[0.50,0.52]],[[0.50,0.52],[0.50,0.95]]],
            'Z': [[[0.15,0.05],[0.85,0.05],[0.15,0.95],[0.85,0.95]]],
        }

        import json
        strokes_a = json.dumps(LETTER_STROKES.get(first_initial, LETTER_STROKES['A']))
        strokes_b = json.dumps(LETTER_STROKES.get(last_initial,  LETTER_STROKES['A']))

        try:
            # Scroll canvas into view and wait for scroll to settle
            await page.evaluate("""
                () => {
                    const c = document.getElementById('input_46_68')
                        || document.querySelector('canvas.gfield_signature_canvas')
                        || document.querySelector('.gfield_signature canvas')
                        || document.querySelector('canvas[id*="_68"]');
                    if (c) c.scrollIntoView({ behavior: 'instant', block: 'center' });
                }
            """)
            await page.wait_for_timeout(1200)

            result = await page.evaluate(f"""
                () => {{
                    const canvas = document.getElementById('input_46_68')
                        || document.querySelector('canvas.gfield_signature_canvas')
                        || document.querySelector('.gfield_signature canvas')
                        || document.querySelector('canvas[id*="_68"]');
                    if (!canvas) return {{ ok: false, err: 'canvas not found' }};

                    const ctx = canvas.getContext('2d');
                    const W = canvas.width  || canvas.offsetWidth  || 300;
                    const H = canvas.height || canvas.offsetHeight || 150;

                    ctx.clearRect(0, 0, W, H);
                    ctx.strokeStyle = '#111111';
                    ctx.lineWidth   = Math.max(2, W / 120);
                    ctx.lineCap     = 'round';
                    ctx.lineJoin    = 'round';

                    function drawLetter(strokes, ox, lw, lh, padTop) {{
                        for (const stroke of strokes) {{
                            if (!stroke || stroke.length < 2) continue;
                            ctx.beginPath();
                            ctx.moveTo(ox + stroke[0][0] * lw, padTop + stroke[0][1] * lh);
                            for (let i = 1; i < stroke.length; i++) {{
                                // Catmull-Rom-style smooth segment
                                const prev = stroke[Math.max(0, i-1)];
                                const cur  = stroke[i];
                                const next = stroke[Math.min(stroke.length-1, i+1)];
                                const cpx1 = ox + (prev[0] + (cur[0]-prev[0])*0.5) * lw;
                                const cpy1 = padTop + (prev[1] + (cur[1]-prev[1])*0.5) * lh;
                                const cpx2 = ox + (cur[0]  - (next[0]-cur[0])*0.15) * lw;
                                const cpy2 = padTop + (cur[1] - (next[1]-cur[1])*0.15) * lh;
                                ctx.bezierCurveTo(cpx1, cpy1, cpx2, cpy2,
                                    ox + cur[0] * lw, padTop + cur[1] * lh);
                            }}
                            ctx.stroke();
                        }}
                    }}

                    const padTop  = H * 0.12;
                    const letterH = H * 0.76;
                    const letterW = W * 0.32;

                    drawLetter({strokes_a}, W * 0.08, letterW, letterH, padTop);
                    drawLetter({strokes_b}, W * 0.54, letterW, letterH, padTop);

                    // Fire pointer/mouse events so signature-pad library registers the canvas as filled
                    const rect = canvas.getBoundingClientRect();
                    const cx = rect.left + rect.width  / 2;
                    const cy = rect.top  + rect.height / 2;
                    for (const evtName of ['pointerdown','pointermove','pointerup','mousedown','mouseup']) {{
                        canvas.dispatchEvent(new PointerEvent(evtName, {{
                            bubbles: true, cancelable: true,
                            clientX: cx, clientY: cy, pressure: evtName.endsWith('up') ? 0 : 0.5
                        }}));
                    }}

                    // Also attempt to set hidden input used by GF signature addon
                    const dataURL = canvas.toDataURL('image/png');
                    const fieldNum = (canvas.id || '').split('_').pop();
                    const formId   = (canvas.id || '').split('_')[1];
                    const hiddenCandidates = [
                        document.getElementById('input_' + formId + '_' + fieldNum + '_value'),
                        document.querySelector('input[name="input_' + fieldNum + '"]'),
                        document.querySelector('input[id*="input_"][id*="_' + fieldNum + '"][type="hidden"]'),
                    ];
                    let saved = false;
                    for (const inp of hiddenCandidates) {{
                        if (inp) {{ inp.value = dataURL; saved = true; break; }}
                    }}

                    return {{ ok: true, W, H, saved }};
                }}
            """)

            if result and result.get('ok'):
                self.logger.info(
                    f"  ✓ Signature drawn ({first_initial}{last_initial}) "
                    f"on {result['W']}×{result['H']} canvas "
                    f"(hidden input saved: {result.get('saved', False)})"
                )
            else:
                self.logger.warning(f"  ! Signature canvas not found: {result}")

        except Exception as e:
            self.logger.error(f"  ✗ Signature drawing failed: {e}")
            raise

    # ==========================================================================
    # Helper Methods
    # ==========================================================================
    
    async def _keepalive(self, page, interval: int = 20):
        """Ping the page periodically to prevent CDP connection/proxy timeout."""
        try:
            while True:
                await asyncio.sleep(interval)
                try:
                    await page.evaluate("1")
                except Exception:
                    break  # Browser closed — stop silently
        except asyncio.CancelledError:
            pass

    async def _humanized_typing(self, locator, text: str, delay_range=(60, 110)):
        """Type text character-by-character with human-like behavior."""
        try:
            if self.humanization_manager and self.humanization_manager.humanization:
                await self.humanization_manager.type_humanized(locator, text)
                return
            
            i = 0
            while i < len(text):
                char = text[i]
                
                if random.random() < self.pause_chance:
                    await asyncio.sleep(random.uniform(0.3, 0.8))
                
                if char.isalpha() and random.random() < self.typo_chance:
                    typo_char = self._get_typo_char(char)
                    await locator.type(typo_char, delay=random.randint(*delay_range))
                    await asyncio.sleep(random.uniform(0.03, 0.08))
                    await asyncio.sleep(random.uniform(0.2, 0.5))
                    await locator.press("Backspace")
                    await asyncio.sleep(random.uniform(0.05, 0.15))
                
                await locator.type(char, delay=random.randint(*delay_range))
                await asyncio.sleep(random.uniform(0.02, 0.06))
                i += 1
        except Exception as e:
            self.logger.warning(f"Humanized typing error: {e}, using simple typing")
            for ch in text:
                await locator.type(ch, delay=random.randint(*delay_range))
                await asyncio.sleep(0.03)

    async def _get_current_ip(self, context) -> str:
        """Fetch current IP by navigating in the browser."""
        try:
            temp_page = await context.new_page()
            services = [
                "https://api.ipify.org?format=json",
                "https://ipinfo.io/json",
            ]
            
            for service in services:
                try:
                    await temp_page.goto(service, timeout=10000, wait_until="load")
                    content = await temp_page.content()
                    
                    match = re.search(r'"ip"\s*:\s*"([^"]+)"', content)
                    if match:
                        ip = match.group(1)
                        await temp_page.close()
                        self.logger.info(f"✅ IP detected: {ip}")
                        return ip
                except Exception as e:
                    self.logger.warning(f"⚠️ Service {service} failed: {e}")
                    continue
            
            await temp_page.close()
        except Exception as e:
            self.logger.warning(f"⚠️ Could not fetch current IP: {e}")
        
        return ""

    async def _clear_browser_data_context(self, context, page=None) -> None:
        """Clear cookies/storage/cache in the current browser context."""
        try:
            await context.clear_cookies()
            self.logger.info("🧹 Cleared all cookies from context")
        except Exception as e:
            self.logger.warning(f"⚠️ Failed clearing cookies: {e}")

    async def _maximize_page(self, page) -> None:
        """Maximize the browser window and set zoom to 100%."""
        try:
            # Get screen dimensions via CDP
            try:
                cdp = await page.context.new_cdp_session(page)
                await cdp.send("Browser.setWindowBounds", {
                    "windowId": 1,
                    "bounds": {"windowState": "maximized"}
                })
                # Reset zoom to 100% via CDP
                await cdp.send("Emulation.setPageScaleFactor", {"pageScaleFactor": 1})
            except Exception:
                pass
            
            # Set viewport size as fallback
            await page.set_viewport_size({"width": 1920, "height": 1080})
            
            # Reset zoom to 100% via JavaScript as additional fallback
            await page.evaluate("document.body.style.zoom = '100%'")
            
            self.logger.info("🖥️  Set viewport size to 1920x1080 (maximized, 100% zoom)")
        except Exception as e:
            self.logger.warning(f"⚠️  Could not set viewport size: {e}")

    def _stop_adspower_profile(self, profile_id: Optional[str]) -> None:
        if not profile_id:
            return
        try:
            headers = {}
            if self.adspower_api_key:
                headers["Authorization"] = f"Bearer {self.adspower_api_key}"
            requests.get(
                f"{self.adspower_api_url}/api/v1/browser/stop",
                params={"user_id": profile_id},
                headers=headers,
                timeout=10
            )
            self.logger.info(f"🛑 Closed AdsPower profile {profile_id}")
        except Exception as e:
            self.logger.warning(f"⚠️ Failed to stop AdsPower profile {profile_id}: {e}")

    async def _get_or_create_page(self, context, browser=None, max_retries: int = 3, delay: float = 2.0):
        """Return an existing page or create a new one."""
        try:
            if context.pages:
                return context.pages[0]
        except Exception:
            pass

        last_error = None
        for attempt in range(1, max_retries + 1):
            try:
                return await context.new_page()
            except Exception as e:
                last_error = e
                self.logger.warning(f"⚠️ New tab failed (attempt {attempt}/{max_retries}): {e}")
                await asyncio.sleep(delay)

        try:
            if context.pages:
                return context.pages[0]
        except Exception:
            pass

        raise RuntimeError(f"Failed to open a new tab: {last_error}")

    # ==========================================================================
    # Main Processing Function
    # ==========================================================================
    
    async def process_row(self, row_num: int, is_retry: bool = False):
        """Process a single row from the sheet"""
        try:
            self.current_row = row_num
            self.current_program = None
            self.current_degree = None
            app_start_ts = time.perf_counter()

            def _elapsed_runtime_text() -> str:
                elapsed = max(0, int(time.perf_counter() - app_start_ts))
                mins = elapsed // 60
                secs = elapsed % 60
                return f"{mins}m {secs}s"
            
            if self.current_profile_id:
                self._stop_adspower_profile(self.current_profile_id)

            print(f"\n{'='*70}")
            print(f">>> STARTING ROW {row_num}")
            print(f"{'='*70}\n")

            row = self._sheet_row_values(row_num)

            # Skip if already has a Post ID
            comment_col_a = 1
            try:
                row_comment = self._sheet_cell_value(row_num, comment_col_a) or ""
                status_col_t = 20  # Column T
                row_status = self._sheet_cell_value(row_num, status_col_t) or ""

                comment_l = row_comment.strip().lower()
                status_l = row_status.strip().lower()
                already_success = (
                    "post application submitted" in comment_l
                    or comment_l.startswith("✅")
                    or "success" in status_l
                )

                if already_success:
                    self.logger.info(
                        f"✅ Row {row_num} already successful - SKIPPING | "
                        f"Comment: {row_comment[:120]}"
                    )
                    return True
            except Exception as e:
                self.logger.warning(f"⚠️ Could not check status: {e}")
            
            # Mark in progress
            try:
                timestamp_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                self._sheet_update_cell(row_num, comment_col_a, f"🔄 Post Application In Progress - {timestamp_now}")
                self._sheet_format(f'A{row_num}:W{row_num}', {
                    'backgroundColor': {'red': 1.0, 'green': 0.95, 'blue': 0.70}
                })
            except Exception as e:
                self.logger.warning(f"⚠️ Could not update in-progress status: {e}")
            
            # Extract student data from row
            # Column mapping: 0=COMMENT, 1=ADSP, 2=SSN, 3=DOB, 4=F.NAME, 5=M.NAME, 6=L.NAME,
            # 7=ADDRESS, 8=CITY, 9=STATE, 10=ZIP, 11=USERNAME, 12=F_EMAIL, 13=AUTHENTICATOR,
            # 14=BACKUP_CODE, 15=PHONE NO., 16=GENDER, 17=HighSchool, 18=HS Grad Year,
            # 19=STATUS, 20=Program Applied, 21=IP Used, ..., 27=Parent1 First Name, 28=Parent1 Last Name
            student_data = {
                "SSN": row[2].strip() if len(row) > 2 and row[2] else "",
                "DOB": row[3].strip() if len(row) > 3 and row[3] else "",
                "FIRST_NAME": row[4].strip() if len(row) > 4 and row[4] else "",
                "MIDDLE_NAME": row[5].strip() if len(row) > 5 and row[5] else "",
                "LAST_NAME": row[6].strip() if len(row) > 6 and row[6] else "",
                "ADDRESS1": row[7].strip() if len(row) > 7 and row[7] else "",
                "ADDRESS_CITY": row[8].strip() if len(row) > 8 and row[8] else "",
                "ADDRESS_STATE": row[9].strip() if len(row) > 9 and row[9] else "",
                "ADDRESS_ZIP": row[10].strip() if len(row) > 10 and row[10] else "",
                "EMAIL": row[12].strip() if len(row) > 12 and row[12] else "",
                "PHONE": row[15].strip() if len(row) > 15 and row[15] else "",
                "GENDER": row[16].strip() if len(row) > 16 and row[16] else "",
                "PROGRAM": row[20].strip() if len(row) > 20 and row[20] else "Business Administration",
            }

            # Parent/Guardian fields are dynamic across sheet versions; map by header text when available.
            headers = self._sheet_row_values(1)
            parent1_first_from_header = self._value_from_header_candidates(
                row,
                headers,
                [
                    "parent/guardian #1 first name",
                    "parent guardian #1 first name",
                    "parent 1 first name",
                    "guardian 1 first name",
                    "parent first name",
                ],
            )
            parent1_last_from_header = self._value_from_header_candidates(
                row,
                headers,
                [
                    "parent/guardian #1 last name",
                    "parent guardian #1 last name",
                    "parent 1 last name",
                    "guardian 1 last name",
                    "parent last name",
                ],
            )
            parent1_phone_from_header = self._value_from_header_candidates(
                row,
                headers,
                [
                    "parent/guardian #1 phone",
                    "parent guardian #1 phone",
                    "parent 1 phone",
                    "guardian 1 phone",
                    "parent phone",
                ],
            )

            _RANDOM_FIRST_NAMES = [
                "James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda",
                "David", "Barbara", "William", "Susan", "Richard", "Jessica", "Joseph", "Karen",
                "Thomas", "Sarah", "Charles", "Lisa", "Christopher", "Nancy", "Daniel", "Betty",
                "Matthew", "Margaret", "Anthony", "Sandra", "Mark", "Ashley",
            ]
            _RANDOM_LAST_NAMES = [
                "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
                "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson",
                "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson",
                "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson",
            ]
            _p1_first_generated = not parent1_first_from_header
            _p1_last_generated = not parent1_last_from_header
            student_data["PARENT1_FIRST_NAME"] = (parent1_first_from_header or random.choice(_RANDOM_FIRST_NAMES)).strip()
            student_data["PARENT1_LAST_NAME"] = (parent1_last_from_header or random.choice(_RANDOM_LAST_NAMES)).strip()
            student_data["PARENT1_PHONE"] = (parent1_phone_from_header or student_data.get("PHONE", "")).strip()

            # Write random names back to Google Sheet so they're recorded
            if _p1_first_generated or _p1_last_generated:
                try:
                    def _find_or_create_header_col(headers: list, header_label: str) -> int:
                        """Return 1-based column index matching label, creating it if absent."""
                        norm = header_label.strip().lower()
                        for idx, h in enumerate(headers):
                            if (h or "").strip().lower() == norm:
                                return idx + 1  # 1-based
                        # Not found — append after last non-empty header
                        last_col = max((i + 1 for i, h in enumerate(headers) if (h or "").strip()), default=len(headers))
                        new_col = last_col + 1
                        self._sheet_update_cell(1, new_col, header_label)
                        return new_col

                    _hdr = self._sheet_row_values(1)
                    if _p1_first_generated:
                        _col_f = _find_or_create_header_col(_hdr, "Parent/Guardian #1 First Name")
                        self._sheet_update_cell(row_num, _col_f, student_data["PARENT1_FIRST_NAME"])
                        _hdr = self._sheet_row_values(1)  # refresh after possible new col
                    if _p1_last_generated:
                        _col_l = _find_or_create_header_col(_hdr, "Parent/Guardian #1 Last Name")
                        self._sheet_update_cell(row_num, _col_l, student_data["PARENT1_LAST_NAME"])
                    self.logger.info(
                        f"  > Saved random parent name to sheet: "
                        f"{student_data['PARENT1_FIRST_NAME']} {student_data['PARENT1_LAST_NAME']}"
                    )
                except Exception as _e:
                    self.logger.warning(f"  ⚠️ Could not save random parent name to sheet: {_e}")
            
            # Parse DOB
            dob_month, dob_day, dob_year = self._parse_dob_components(student_data.get("DOB", ""))
            student_data["DOB_MONTH"] = dob_month
            student_data["DOB_DAY"] = dob_day
            student_data["DOB_YEAR"] = dob_year
            
            self.logger.info(f"📋 Extracted from Sheet:")
            self.logger.info(f"   Name: {student_data['FIRST_NAME']} {student_data['LAST_NAME']}")
            self.logger.info(f"   Email: {student_data['EMAIL']}")
            
            # Validate required fields
            required_fields = {
                'EMAIL': student_data.get('EMAIL', ''),
                'ADDRESS1': student_data.get('ADDRESS1', ''),
                'ADDRESS_ZIP': student_data.get('ADDRESS_ZIP', '')
            }
            
            missing_fields = [field for field, value in required_fields.items() if not value.strip()]
            
            if missing_fields:
                self.logger.warning(f"⚠️ Missing required fields: {', '.join(missing_fields)}")
                try:
                    timestamp_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    self._sheet_update_cell(row_num, 1, f"⏭️ Skipped. Missing: {', '.join(missing_fields)} - {timestamp_now}")
                    self._sheet_format(f'A{row_num}:W{row_num}', {
                        'backgroundColor': {'red': 0.9, 'green': 0.9, 'blue': 0.9}
                    })
                except Exception as e:
                    self.logger.error(f"✗ Could not update skip status: {e}")
                return False
            
            # BROWSER LAUNCH AND APPLICATION WORKFLOW
            print(f"[STEP 1/6] LAUNCHING BROWSER")
            print(f"-" * 70)
            
            try:
                async with self._get_playwright() as p:
                    browser = None
                    context = None
                    page = None
                    keepalive_task = None
                    current_ip = ""

                    max_browser_attempts = 3 if self.proxy_enabled else 1
                    for browser_attempt in range(1, max_browser_attempts + 1):
                        self.logger.info(
                            f"🌐 Launching AdsPower browser (attempt {browser_attempt}/{max_browser_attempts})..."
                        )

                        debug_port = await self.start_adspower_browser()
                        if not debug_port:
                            self.logger.error("❌ Failed to start browser")
                            return False

                        browser = await p.chromium.connect_over_cdp(f"http://{debug_port}")
                        context = browser.contexts[0] if browser.contexts else await browser.new_context()

                        await self._clear_browser_data_context(context)

                        page = await self._get_or_create_page(context, browser)
                        self._init_humanization(page)
                        await self._maximize_page(page)

                        current_ip = await self._get_current_ip(context)
                        if current_ip:
                            print(f"  > IP Detected: {current_ip}")
                        else:
                            self.logger.warning("⚠️ Could not detect current IP address")
                            if context and self.current_profile_id:
                                await self.cleanup_browser_completely(context, self.current_profile_id)
                            try:
                                await browser.close()
                            except Exception:
                                pass
                            self._stop_adspower_profile(self.current_profile_id)
                            if browser_attempt == max_browser_attempts:
                                return False
                            continue

                        if self.proxy_enabled:
                            is_ip_used, used_in_row = self.check_ip_already_used(current_ip)
                            if is_ip_used:
                                print(f"  > Duplicate IP detected in row {used_in_row}; rotating before application")
                                self.logger.warning(
                                    f"⚠️ IP {current_ip} already used in row {used_in_row} - rotating and relaunching"
                                )
                                if context and self.current_profile_id:
                                    await self.cleanup_browser_completely(context, self.current_profile_id)
                                try:
                                    await browser.close()
                                except Exception:
                                    pass
                                self._stop_adspower_profile(self.current_profile_id)
                                await self.rotate_ip()
                                await asyncio.sleep(10)
                                if browser_attempt == max_browser_attempts:
                                    self.logger.error("❌ Could not acquire a unique IP for this application")
                                    return False
                                continue

                        try:
                            ip_col = 23
                            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            self._sheet_update_cell(row_num, ip_col, f"{current_ip} | {timestamp}")
                        except Exception as e:
                            self.logger.warning(f"⚠️ Failed to record IP: {e}")

                        # Start keepalive only after the application IP is finalized.
                        keepalive_task = asyncio.create_task(self._keepalive(page))
                        break

                    if not page or not context:
                        self.logger.error("❌ Failed to initialize browser context")
                        return False

                    try:
                        # Navigate directly to apply.post.edu application form
                        print(f"\n[STEP 2/4] NAVIGATING TO APPLICATION")
                        print(f"-" * 70)
                        await page.goto(APPLICATION_URL, wait_until="domcontentloaded", timeout=90000)
                        await page.wait_for_timeout(5000)
                        print(f"  > Loaded application page\n")
                        
                        # Stage 1 (was Stage 3): Program Info
                        print(f"[STEP 3/4] PROGRAM INFORMATION")
                        print(f"-" * 70)
                        await self.stage3_program_info(page, student_data)
                        print(f"  > Program info completed\n")
                        
                        # Stage 2 (was Stage 4): Contact Info
                        print(f"[STEP 4/4] CONTACT INFORMATION")
                        print(f"-" * 70)
                        await self.stage4_contact_info(page, student_data)
                        print(f"  > Contact info completed\n")
                        
                        # Stage 3 (was Stage 5): Personal Info
                        print(f"[BONUS] PERSONAL INFORMATION")
                        print(f"-" * 70)
                        await self.stage5_personal_info(page, student_data)
                        print(f"  > Personal info completed\n")
                        
                        # Update success status
                        try:
                            timestamp_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            duration_text = _elapsed_runtime_text()
                            status_col = 20
                            program_text = (self.current_program or "Program").strip()
                            degree_text = (self.current_degree or "").strip()
                            if degree_text:
                                submitted_text = (
                                    f"✅ Post Application Submitted - {program_text} "
                                    f"({degree_text}) - {timestamp_now} ({duration_text})"
                                )
                            else:
                                submitted_text = (
                                    f"✅ Post Application Submitted - {program_text} "
                                    f"- {timestamp_now} ({duration_text})"
                                )
                            self._sheet_update_cell(
                                row_num,
                                comment_col_a,
                                submitted_text
                            )
                            self._sheet_update_cell(row_num, status_col, f"SUCCESS | {timestamp_now}")
                            self._sheet_format(f'A{row_num}:W{row_num}', {
                                'backgroundColor': {'red': 0.72, 'green': 0.88, 'blue': 0.72}
                            })
                        except Exception as e:
                            self.logger.warning(f"⚠️ Failed to update success status: {e}")
                        
                        print(f"\n{'='*70}")
                        print(f"[SUCCESS] APPLICATION SUBMITTED SUCCESSFULLY!")
                        print(f"   Program: {self.current_program}")
                        print(f"{'='*70}\n")
                        
                        return True
                        
                    except Exception as stage_err:
                        self.logger.error(f"❌ Application failed: {stage_err}")
                        if isinstance(stage_err, IneligibleProgramRetryNeeded):
                            if is_retry:
                                try:
                                    timestamp_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                                    duration_text = _elapsed_runtime_text()
                                    self._sheet_update_cell(
                                        row_num,
                                        comment_col_a,
                                        f"❌ Post Application Failed - {str(stage_err)[:80]} - {timestamp_now} ({duration_text})"
                                    )
                                except Exception:
                                    pass
                            raise
                        try:
                            timestamp_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            duration_text = _elapsed_runtime_text()
                            self._sheet_update_cell(
                                row_num,
                                comment_col_a,
                                f"❌ Post Application Failed - {str(stage_err)[:50]} - {timestamp_now} ({duration_text})"
                            )
                            self._sheet_format(f'A{row_num}:W{row_num}', {
                                'backgroundColor': {'red': 0.96, 'green': 0.76, 'blue': 0.76}
                            })
                        except:
                            pass
                        raise
                    finally:
                        # Cancel keepalive background task
                        keepalive_task.cancel()
                        try:
                            await keepalive_task
                        except asyncio.CancelledError:
                            pass
                        try:
                            if self.keep_browser_open:
                                print("\n" + "="*70)
                                print("🔍 KEEP_BROWSER_OPEN=true, leaving browser open for inspection")
                                print("="*70 + "\n")
                                await asyncio.sleep(999999)
                            else:
                                await browser.close()
                                self._stop_adspower_profile(self.current_profile_id)
                        except:
                            pass
                        
            except Exception as e:
                if isinstance(e, IneligibleProgramRetryNeeded) and not is_retry:
                    self.logger.warning(
                        f"🔁 Retrying row {row_num} with flagged ineligible programs excluded..."
                    )
                    try:
                        timestamp_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        self._sheet_update_cell(
                            row_num,
                            comment_col_a,
                            f"🔁 Retrying row after excluding ineligible course(s) - {timestamp_now}"
                        )
                    except Exception:
                        pass
                    return await self.process_row(row_num, is_retry=True)
                self.logger.error(f"❌ Browser error: {e}")
                return False
                
        except Exception as e:
            self.logger.error(f"❌ Row processing error: {e}")
            return False

    async def run(self, start_row: int, end_row: int):
        """Run the bot for the specified range of rows"""
        self.logger.info(f"🚀 Starting Post University bot for rows {start_row} to {end_row}")
        
        for row_num in range(start_row, end_row + 1):
            try:
                success = await self.process_row(row_num)
                if success:
                    self.logger.info(f"✅ Row {row_num} completed successfully")
                else:
                    self.logger.warning(f"⚠️ Row {row_num} had issues")
                
                # Delay between applications
                delay = random.randint(10, 30)
                self.logger.info(f"⏳ Waiting {delay} seconds before next application...")
                await asyncio.sleep(delay)
                
            except Exception as e:
                self.logger.error(f"❌ Error processing row {row_num}: {e}")
                continue
        
        self.logger.info("🏁 Bot run completed")


async def main():
    """Main entry point"""
    import argparse
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('bot_output.txt', mode='a', encoding='utf-8')
        ]
    )
    
    parser = argparse.ArgumentParser(description="Post University Application Bot")
    parser.add_argument("--config", default="config.txt", help="Config file path")
    parser.add_argument("--sheet", default=None, help="Google Sheet name")
    parser.add_argument("--start", type=int, default=None, help="Starting row")
    parser.add_argument("--end", type=int, default=None, help="Ending row")
    args = parser.parse_args()
    
    bot = PostBotPlaywright(config_file=args.config)
    
    # Load config values
    sheet_name = args.sheet or bot.config.get("SHEET_NAME", "apply_post")
    start_row = args.start or int(bot.config.get("START_ROW", "2"))
    end_row = args.end or int(bot.config.get("END_ROW", "2"))
    
    try:
        # Connect to Google Sheets
        bot.logger.info("📡 Pre-flight: connecting to Google Sheets before launching AdsPower...")
        bot.connect_sheets(sheet_name)
    except Exception as e:
        bot.logger.error(f"❌ Startup blocked before AdsPower launch: {e}")
        return 1

    try:
        # Run the bot
        await bot.run(start_row, end_row)
        return 0
    except Exception as e:
        bot.logger.error(f"❌ Bot run failed: {e}")
        return 1


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except SystemExit:
        raise
    except Exception as e:
        logger = logging.getLogger("PostBotPlaywright")
        logger.error(f"❌ Fatal startup error: {e}")
        logger.error("💡 Launcher stopped cleanly. Check network/SSL, then retry.")
        raise SystemExit(1)
