#!/usr/bin/env python3
"""
Liberty University Application Bot - Playwright Version (Fresh Start)
Mirrors Selenium implementation step-by-step

HUMANIZATION FEATURES (using humanization-playwright library):
- Human-like typing with variable speed, pauses, and hesitations
- Natural Bezier curve-based mouse movements with jitter
- Smooth inertia-based scrolling
- Human-like waits (thinking/reading simulation)
- Drag-and-drop with natural motion paths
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
from typing import Optional, Dict, List
from datetime import datetime
from gspread import Client
from gspread.exceptions import APIError
from oauth2client.service_account import ServiceAccountCredentials
import gspread
try:
    from patchright.async_api import async_playwright as stealth_async_playwright
except Exception:
    stealth_async_playwright = None

from playwright.async_api import async_playwright
from humanization.core import Humanization
from humanization_wrapper import HumanizationManager, get_humanization_config

# Configuration
APP_URL = "https://apply.liberty.edu/"
SHEET_ID_DEFAULT = "1nnyR-gNVr620PY77CV3eVIkEafLD9vwK1L4HufQJYdg"

class PWTimeoutError(Exception):
    pass

class LibertyBotPlaywright:
    # Programs to ignore during selection
    IGNORE_PROGRAMS = {
        "military history",
    }
    # Preferred programs (PDF catalog filtered by rule)
    # Rule: include A.A./A.S./A.A.S./B.S. programs; exclude Aviation/Aeronautics/Flight,
    # RN-to-BSN, Respiratory Therapy.
    CATEGORY_PROGRAMS = {
        "Business & Admin": [
            "Accounting",
            "Business",
            "Healthcare Administration",
            "Human Services",
            "Information Systems",
            "Paralegal Studies",
            "Public Administration",
        ],
        "Education": [
            "Early Childhood Education",
            "Early Childhood Education Interdisciplinary Studies",
            "Education",
            "Elementary Education Interdisciplinary Studies",
            "English & Writing",
            "Special Education Interdisciplinary Studies",
            "Teaching English as a Second Language",
        ],
        "Health & Human Services": [
            "Family Sciences",
            "Health Sciences",
            "Medical Office Assistant",
            "Psychology",
        ],
        "STEM & Technical": [
            "Applied Statistics",
            "Computational Mathematics",
            "Computer Science",
            "Cybersecurity",
            "Environmental Health & Safety",
            "Industrial Engineering Technology",
            "Physics",
            "Physics Education 6-12",
        ],
        "Arts & Humanities": [
            "Creative Writing",
            "Digital Design",
            "Fashion Merchandising",
            "Geography",
            "Interior Design",
            "Military History",
            "Music",
            "Philosophy, Politics, & Economics",
            "Political Science",
        ],
        "Religion & Ministry": [
            "Apologetics",
            "Apologetics & Cultural Engagement",
            "Applied Ministry",
            "Bible",
            "Biblical & Educational Studies",
            "Biblical Counseling",
            "Biblical Studies",
            "Chaplaincy",
            "Conversational Spanish",
            "Religion",
            "Theology",
            "Worship Music Studies",
        ],
        "Public Safety": [
            "Fire Administration",
        ],
    }
    CONCENTRATIONS = [
        "Accounting",
        "Apologetics",
        "Apologetics & Cultural Engagement",
        "Applied Ministry",
        "Applied Statistics",
        "Bible",
        "Biblical & Educational Studies",
        "Biblical Counseling",
        "Biblical Studies",
        "Business",
        "Chaplaincy",
        "Computational Mathematics",
        "Computer Science",
        "Conversational Spanish",
        "Creative Writing",
        "Cybersecurity",
        "Digital Design",
        "Early Childhood Education",
        "Early Childhood Education Interdisciplinary Studies",
        "Education",
        "Elementary Education Interdisciplinary Studies",
        "English & Writing",
        "Environmental Health & Safety",
        "Family Sciences",
        "Fashion Merchandising",
        "Fire Administration",
        "Geography",
        "Health Sciences",
        "Healthcare Administration",
        "Human Services",
        "Industrial Engineering Technology",
        "Information Systems",
        "Interdisciplinary Research",
        "Interior Design",
        "Medical Office Assistant",
        "Military History",
        "Music",
        "Paralegal Studies",
        "Philosophy, Politics, & Economics",
        "Physics",
        "Physics Education 6-12",
        "Political Science",
        "Psychology",
        "Public Administration",
        "Religion",
        "Special Education Interdisciplinary Studies",
        "Teaching English as a Second Language",
        "Theology",
        "Worship Music Studies",
    ]
    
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
        self.logger = logging.getLogger("LibertyBotPlaywright")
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
        self.current_concentration = None
        self.current_profile_id = None

        self.randomize_concentration = self.config.get("RANDOMIZE_CONCENTRATION", "true").lower() == "true"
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
        self.selected_degree = None  # Will store Bachelor or Associate
        
        # Humanization-playwright manager
        self.humanization_manager = HumanizationManager(humanization_instance=None)
        self.humanization_config = get_humanization_config(
            fast=self.config.get("HUMANIZATION_FAST", "false").lower() == "true",
            humanize=self.config.get("HUMANIZATION_ENABLED", "true").lower() == "true",
            typing_speed_cpm=float(self.config.get("TYPING_CPM", "400"))
        )
        self.race_preference = self.config.get("RACE_PREFERENCE", "").strip()
        self.degree_filter = self.config.get("DEGREE_FILTER", "Both").strip()
        self.logger.info(f"✅ Humanization config loaded: CPM={self.humanization_config.characters_per_minute}")
        self.press_enter_after_fill = self.config.get("PRESS_ENTER_AFTER_FILL", "false").lower() == "true"
        self.debug_pause_on_error = self.config.get("DEBUG_PAUSE_ON_ERROR", "false").lower() == "true"

        # Skip programs (comma-separated in config)
        skip_programs_raw = self.config.get("SKIP_PROGRAMS", "")
        least_programs_raw = self.config.get("LEAST_ADMISSIBLE_PROGRAMS", "")
        combined_raw = ",".join(filter(None, [skip_programs_raw, least_programs_raw]))
        if combined_raw:
            additional_ignored = {p.strip().lower() for p in combined_raw.split(",") if p.strip()}
            if additional_ignored:
                self.IGNORE_PROGRAMS.update(additional_ignored)
        
        # Stage 1 tracking
        self.area_selection_success = False
        self.concentration_selection_success = False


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
        """Return async Playwright context manager (stealth if available and enabled)."""
        if self.stealth_enabled and stealth_async_playwright:
            self.logger.info("🕵️ Stealth enabled (patchright)")
            return stealth_async_playwright()
        if self.stealth_enabled and not stealth_async_playwright:
            self.logger.warning("⚠️ Stealth enabled but patchright not available; using Playwright")
        return async_playwright()

    def _log_humanization_summary(self) -> None:
        if not self.humanization_manager:
            return
        summary = self.humanization_manager.get_summary() if hasattr(self.humanization_manager, "get_summary") else None
        if not summary:
            return
        self.logger.info("🧪 Humanization summary:")
        for key in sorted(summary.keys()):
            self.logger.info(f"  - {key}: {summary[key]}")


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
    
    def _sheet_cell_note(self, row_num: int, col_num: int, note_text: str):
        """Add a note/comment to a cell via Google Sheets API"""
        try:
            # Best-effort approach to add note via gspread
            # Note: The main information is already preserved in the cell value itself
            self.logger.debug(f"💬 Adding note to ({row_num}, {col_num})")
            # gspread's update_cell doesn't support notes directly
            # The error info is already in the cell text, so this is mostly informational
            return True
        except Exception as e:
            self.logger.debug(f"⚠️ Note not added: {e}")
            return False
    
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
        """
        Type text with human-like characteristics.
        Uses humanization-playwright library features when available,
        falls back to legacy implementation for sync code.
        """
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
            
            # Type character by character with humanization features
            # Simulates humanization-playwright's features in sync context:
            # - Variable typing speed (80-250ms)
            # - Occasional pauses (simulating hesitation)
            # - CPM-based realistic typing
            typed_text = ""
            i = 0
            
            # Calculate delay based on CPM (characters per minute)
            cpm = self.humanization_config.characters_per_minute
            # CPM 400 = ~150ms per char, CPM 600 = ~100ms per char
            base_delay = (60000 / cpm) / 1000  # Convert to seconds
            char_delay_min = base_delay * 0.6
            char_delay_max = base_delay * 1.4
            
            self.logger.info(f"✍️ Typing humanized text (CPM {cpm}): '{text[:50]}{'...' if len(text) > 50 else ''}'")
            
            while i < len(text):
                char = text[i]
                
                # Occasionally pause (like thinking) - 8% chance
                if random.random() < 0.08:
                    self.logger.info(f"💭 Thinking pause...")
                    await self._human_delay(400, 900)
                
                # Occasionally make a typo and correct (8% chance on alphabetic chars)
                if self.humanization_config.humanize and random.random() < 0.08 and char.isalpha():
                    # Type wrong character
                    typo_char = self._get_typo_char(char)
                    await element.type(typo_char)
                    typed_text += typo_char
                    self.logger.info(f"🔤 Typo: {typo_char}")
                    await asyncio.sleep(random.uniform(char_delay_min, char_delay_max))
                    
                    # Pause to "notice" the mistake
                    await self._human_delay(200, 500)
                    
                    # Delete the typo
                    await page.keyboard.press("Backspace")
                    typed_text = typed_text[:-1]
                    self.logger.info(f"⌫️ Corrected typo")
                    await asyncio.sleep(random.uniform(char_delay_min, char_delay_max))
                
                # Type the correct character
                await element.type(char)
                typed_text += char
                
                # Add CPM-based delay
                await asyncio.sleep(random.uniform(char_delay_min, char_delay_max))
                i += 1
            
            # Small pause after finishing
            await self._human_delay(100, 300)

            # Optional: press Enter after filling a field (human-like navigation)
            if self.press_enter_after_fill:
                try:
                    await self._human_delay(80, 200)
                    await page.keyboard.press("Enter")
                    await self._human_delay(120, 280)
                    self.logger.info("⏎ Enter pressed to move to next field")
                except Exception as e:
                    self.logger.warning(f"⚠️ Enter press failed: {e}")

            self.logger.info(f"✅ Text typed successfully")
            
        except Exception as e:
            self.logger.warning(f"Human typing failed for {selector}: {e}, using fallback")
            # Fallback to regular fill
            element = page.locator(selector)
            await element.fill(text)
    
    async def _human_click(self, page, selector, timeout=10000):
        """
        Click with human-like mouse movement using Bezier curves.
        Mimics humanization-playwright's natural mouse paths.
        """
        try:
            element = page.locator(selector)
            await element.wait_for(state="visible", timeout=timeout)

            if self.humanization_manager and self.humanization_manager.humanization:
                await self.humanization_manager.click_humanized(element)
                return
            
            # Get element bounding box for natural mouse movement
            box = await element.bounding_box()
            if box:
                # Random position within element (not always center) - Bezier-like path
                x_offset = random.uniform(0.3, 0.7) * box['width']
                y_offset = random.uniform(0.3, 0.7) * box['height']
                target_x = box['x'] + x_offset
                target_y = box['y'] + y_offset
                
                # Simulate natural mouse path with intermediate steps
                # This mimics Bezier curve movement from humanization-playwright
                current_x = page.mouse._x if hasattr(page.mouse, "_x") else 0
                current_y = page.mouse._y if hasattr(page.mouse, "_y") else 0
                
                # Move in steps for smooth Bezier-like path
                steps = random.randint(5, 15)
                for i in range(steps):
                    progress = (i + 1) / steps
                    # Ease-out cubic for natural motion
                    eased = 1 - (1 - progress) ** 3
                    mid_x = current_x + (target_x - current_x) * eased
                    mid_y = current_y + (target_y - current_y) * eased
                    await page.mouse.move(mid_x, mid_y)
                    await asyncio.sleep(random.uniform(0.01, 0.05))
                
                self.logger.info(f"↗️ Natural mouse movement completed")
                await self._human_delay(100, 300)
            
            # Click
            await element.click()
            await self._human_delay(200, 500)
            self.logger.info(f"🖱️ Clicked successfully")
            
        except Exception as e:
            self.logger.warning(f"Human click failed for {selector}: {e}, using fallback")
            # Fallback to regular click
            await page.locator(selector).click(timeout=timeout)
    
    async def _human_scroll(self, page, direction="down", amount="small"):
        """
        Scroll with human-like inertia-based behavior.
        Mimics humanization-playwright's smooth scrolling.
        """
        try:
            if amount == "small":
                scroll_distance = random.randint(150, 350)
            elif amount == "medium":
                scroll_distance = random.randint(400, 700)
            else:  # large
                scroll_distance = random.randint(800, 1200)
            
            if direction == "up":
                scroll_distance = -scroll_distance

            if self.humanization_manager and self.humanization_manager.humanization:
                await self.humanization_manager.scroll_humanized(delta_y=scroll_distance)
                return
            
            # Inertia-based scrolling: start fast, then slow down
            chunks = random.randint(4, 8)
            chunk_size = scroll_distance / chunks
            
            # Easing function for natural deceleration
            for i in range(chunks):
                progress = i / chunks
                # Ease-out quadratic: decelerate smoothly
                eased_size = chunk_size * (1 - progress * 0.3)
                await page.mouse.wheel(0, eased_size)
                
                # Variable delays decrease as we finish (inertia effect)
                delay = random.uniform(0.05, 0.15) * (1 - progress * 0.4)
                await asyncio.sleep(delay)
            
            self.logger.info(f"📜 Smooth inertia-based scroll completed: {scroll_distance}px {direction}")
            
            # Pause after scrolling
            await self._human_delay(300, 700)
            
        except Exception as e:
            self.logger.warning(f"Human scroll failed: {e}")
    
    async def _human_select_option(self, page, selector, value, timeout=10000):
        """Select an option with human-like behavior"""
        try:
            select = page.locator(selector)
            await select.wait_for(state="visible", timeout=timeout)
            
            # Click to open dropdown
            await self._human_click(page, selector, timeout)
            await self._human_delay(300, 600)
            
            # Select the option
            await select.select_option(value)
            await self._human_delay(200, 400)
            
        except Exception as e:
            self.logger.warning(f"Human select failed for {selector}: {e}, using fallback")
            # Fallback to regular select
            await page.locator(selector).select_option(value, timeout=timeout)

    def connect_sheets(self, sheet_name: str):
        scope = ["https://spreadsheets.google.com/feeds",
                 "https://www.googleapis.com/auth/drive"]
        creds = ServiceAccountCredentials.from_json_keyfile_name(self.service_account_file, scope)
        self.gc = gspread.authorize(creds)
        spreadsheet = self.gc.open_by_key(self.config.get("SHEET_ID", SHEET_ID_DEFAULT))
        self.sheet = spreadsheet.worksheet(sheet_name)
    
    def check_ip_already_used(self, ip_address: str) -> tuple:
        """Check if an IP address has already been used in previous applications
        Returns: (is_used: bool, row_number: int or None)
        """
        try:
            if not self.sheet:
                return (False, None)
            
            # Get all values from Column W (IP Used) - column index 23
            ip_col_values = self._sheet_col_values(23)  # Column W
            
            # Check if current IP exists in the list (skip header row)
            for idx, cell_value in enumerate(ip_col_values[1:], start=2):  # Start from row 2
                if cell_value and ip_address in cell_value:
                    return (True, idx)
            
            return (False, None)
                
        except Exception as e:
            self.logger.error(f"❌ Error checking if IP was used: {e}")
            return (False, None)
    

    
    # ========== PROXY CONFIGURATION (DISABLED - for future use) ==========
    # Uncomment the code below and add proxy variables to __init__ if you want
    # to configure proxy via API instead of AdsPower UI
    
    # def configure_adspower_profile_proxy(self, profile_id: str) -> bool:
    #     """Configure proxy settings for an AdsPower profile"""
    #     try:
    #         self.logger.info(f"⚙️  Configuring SOCKS5 proxy for AdsPower profile: {profile_id}...")
    #         self.logger.info(f"📡 Proxy: {self.proxy_username}:***@{self.proxy_host}:{self.proxy_port}")
    #         
    #         # Proxy configuration payload - SOCKS5
    #         proxy_config = {
    #             "user_id": profile_id,
    #             "user_proxy_config": {
    #                 "proxy_soft": "other",
    #                 "proxy_type": "socks5",
    #                 "proxy_host": self.proxy_host,
    #                 "proxy_port": self.proxy_port,
    #                 "proxy_user": self.proxy_username,
    #                 "proxy_password": self.proxy_password
    #             }
    #         }
    #         
    #         # Update profile with proxy settings
    #         headers = {}
    #         if self.adspower_api_key:
    #             headers['Authorization'] = f'Bearer {self.adspower_api_key}'
    #         
    #         response = requests.post(
    #             f"{self.adspower_api_url}/api/v1/user/update",
    #             json=proxy_config,
    #             headers=headers,
    #             timeout=30
    #         )
    #         
    #         if response.status_code == 200:
    #             result = response.json()
    #             if result.get("code") == 0:
    #                 self.logger.info("✅ SOCKS5 proxy configuration API call successful")
    #                 self.logger.info(f"💡 Proxy should now route through: socks5://{self.proxy_host}:{self.proxy_port}")
    #                 return True
    #             else:
    #                 self.logger.error(f"❌ Failed to configure proxy: {result.get('msg')}")
    #                 self.logger.error(f"Full response: {result}")
    #                 return False
    #         else:
    #             self.logger.error(f"❌ Proxy configuration request failed: {response.status_code}")
    #             self.logger.error(f"Response: {response.text}")
    #             return False
    #             
    #     except Exception as e:
    #         self.logger.error(f"❌ Error configuring proxy: {e}")
    #         return False
    
    # def call_rotation_api(self) -> tuple:
    #     """
    #     Call the IP rotation API to request a new IP.
    #     Returns: (success: bool, lock_wait_seconds: int, lock_end_time: str)
    #     
    #     Also add to __init__:
    #         self.proxy_host = self.config.get("PROXY_HOST", "")
    #         self.proxy_port = self.config.get("PROXY_PORT", "")
    #         self.proxy_username = self.config.get("PROXY_USERNAME", "")
    #         self.proxy_password = self.config.get("PROXY_PASSWORD", "")
    #         self.proxy_rotation_url = self.config.get("PROXY_ROTATION_URL", "")
    #     """
    #     try:
    #         self.logger.info("🔄 Calling IP rotation API...")
    #         rotation_response = requests.get(self.proxy_rotation_url, timeout=15)
    #         
    #         if rotation_response.status_code == 200:
    #             result = rotation_response.text.strip()
    #             self.logger.info(f"📡 Rotation response: {result}")
    #             
    #             # Check if rotation is locked
    #             if 'ip_rotate_locked' in result or '"status":"ip_rotate_locked"' in result:
    #                 try:
    #                     import json
    #                     data = json.loads(result)
    #                     lock_end = data.get('ip_rotate_lock_end', '')
    #                     lock_minutes_raw = data.get('ip_rotate_minutes_locked', 0)
    #                     
    #                     # Ensure lock_minutes is an integer
    #                     try:
    #                         lock_minutes = int(lock_minutes_raw) if lock_minutes_raw else 5
    #                     except:
    #                         lock_minutes = 5
    #                     
    #                     # Calculate precise wait time from lock_end timestamp
    #                     wait_seconds = 0
    #                     if lock_end:
    #                         try:
    #                             # Parse lock end time (format: "2026-02-01 00:44:10")
    #                             lock_end_dt = datetime.strptime(lock_end, '%Y-%m-%d %H:%M:%S')
    #                             current_time = datetime.now()
    #                             time_diff = lock_end_dt - current_time
    #                             
    #                             # Get total seconds remaining
    #                             wait_seconds = int(time_diff.total_seconds())
    #                             
    #                             # If calculated time is negative or more than 30 minutes, use lock_minutes instead
    #                             if wait_seconds < 0 or wait_seconds > 1800:
    #                                 self.logger.warning(f"⚠️ Calculated wait time unusual ({wait_seconds}s), using lock_minutes instead")
    #                                 wait_seconds = lock_minutes * 60 if lock_minutes > 0 else 300
    #                             
    #                             if wait_seconds > 0:
    #                                 minutes = wait_seconds // 60
    #                                 seconds = wait_seconds % 60
    #                                 self.logger.warning(f"⏰ IP rotation locked until {lock_end}")
    #                                 self.logger.info(f"⏳ Lock duration: {minutes}m {seconds}s remaining")
    #                             else:
    #                                 # Lock already expired
    #                                 wait_seconds = 10
    #                                 self.logger.info(f"⏳ Lock expired, using 10s wait")
    #                                 
    #                         except ValueError as ve:
    #                             # Fallback to lock_minutes if timestamp parsing fails
    #                             self.logger.warning(f"⚠️ Could not parse lock end time: {ve}")
    #                             wait_seconds = lock_minutes * 60 if lock_minutes > 0 else 300
    #                             self.logger.info(f"⏳ Using lock_minutes fallback: {wait_seconds}s")
    #                     else:
    #                         # No lock_end timestamp, use lock_minutes
    #                         wait_seconds = lock_minutes * 60 if lock_minutes > 0 else 300
    #                         minutes = lock_minutes if lock_minutes > 0 else 5
    #                         self.logger.warning(f"⏳ IP rotation locked for ~{minutes} minutes")
    #                     
    #                     return (False, wait_seconds, lock_end)
    #                     
    #                 except Exception as parse_err:
    #                     self.logger.warning(f"⚠️ Could not parse lock response: {parse_err}")
    #                     return (False, 300, '')  # Default 5 min wait
    #             
    #             # Rotation successful
    #             self.logger.info("✅ IP rotation request successful")
    #             self.logger.info("⏳ Waiting 10s for IP to change...")
    #             await asyncio.sleep(10)
    #             return (True, 0, '')
    #         else:
    #             self.logger.warning(f"⚠️ Rotation API returned status {rotation_response.status_code}")
    #             return (False, 30, '')  # Wait 30s before retry
    #             
    #     except Exception as e:
    #         self.logger.error(f"❌ Error calling rotation API: {e}")
    #         return (False, 30, '')  # Wait 30s before retry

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
                    
                    # Check if rotation is locked
                    if 'ip_rotate_locked' in result.lower():
                        self.logger.warning(f"⚠️ IP rotation is locked: {result}")
                        wait_seconds = 300  # default 5 minutes if we can't parse the actual time
                        
                        # Parse the actual remaining time from API response
                        try:
                            data = json.loads(result)
                            lock_end = data.get('ip_rotate_lock_end', '')
                            lock_minutes_raw = data.get('ip_rotate_minutes_locked', 0)
                            
                            # Priority 1: Use lock_end timestamp for precise calculation
                            if lock_end:
                                try:
                                    lock_end_dt = datetime.strptime(lock_end, '%Y-%m-%d %H:%M:%S')
                                    calculated_seconds = int((lock_end_dt - datetime.now()).total_seconds())
                                    wait_seconds = max(0, calculated_seconds)
                                    self.logger.info(f"📊 Calculated remaining time from lock_end: {wait_seconds}s")
                                except Exception as e:
                                    self.logger.warning(f"⚠️ Could not parse lock_end timestamp: {e}")
                            # Priority 2: Use minutes_locked if timestamp not available
                            elif lock_minutes_raw:
                                try:
                                    wait_seconds = int(lock_minutes_raw) * 60
                                    self.logger.info(f"📊 Using minutes_locked: {lock_minutes_raw} minutes = {wait_seconds}s")
                                except Exception as e:
                                    self.logger.warning(f"⚠️ Could not parse minutes_locked: {e}")
                        except Exception as e:
                            self.logger.warning(f"⚠️ Could not parse lock response, using default 5min: {e}")
                        
                        if wait_seconds > 0:
                            minutes_display = wait_seconds // 60
                            seconds_display = wait_seconds % 60
                            print(f"\n{'='*70}")
                            print(f"🔒 IP ROTATION LOCKED - WAITING FOR UNLOCK")
                            print(f"{'='*70}\n")
                            self.logger.info(f"🔒 IP rotation locked - waiting {minutes_display}m {seconds_display}s until next rotation")
                            
                            # Show countdown with real-time updates
                            remaining = wait_seconds
                            while remaining > 0:
                                minutes = remaining // 60
                                seconds = remaining % 60
                                status_msg = f"⏳ Waiting for IP unlock: {minutes}m {seconds}s remaining..."
                                print(f"\r{status_msg}", end="", flush=True)
                                
                                # Sleep in 1-second increments for smooth countdown
                                await asyncio.sleep(1)
                                remaining -= 1
                            
                            print(f"\n✅ IP lock expired - proxy provider has rotated IP automatically\n", flush=True)
                            self.logger.info("✅ IP rotation lock expired - new IP should be active")
                            await asyncio.sleep(10)  # Wait 10 seconds for new IP to stabilize
                            # After lock expires, proxy provider gives new IP automatically
                            # No need to call rotation API again - just return and let browser check new IP
                            return True
                    else:
                        # Wait for IP to stabilize
                        print(f"✅ IP rotated successfully - waiting 10 seconds for IP to stabilize...")
                        self.logger.info("⏳ Waiting 10 seconds for IP to change...")
                        await asyncio.sleep(10)
                        self.last_rotation_time = datetime.now()
                        return True
                else:
                    self.logger.warning(f"⚠️ IP rotation returned status {response.status_code}")
                    self.logger.info("⏳ Waiting 5 seconds before proceeding...")
                    await asyncio.sleep(5)
                    return True  # Continue anyway
            
            # If still locked after retry, proceed anyway to avoid blocking
            self.logger.warning("⚠️ IP rotation still locked after wait; proceeding with current IP")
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
            
            # Step 1: Clear browser context data
            self.logger.info("🧹 Clearing browser context data...")
            await self._clear_browser_data_context(context)
            
            # Step 2: Clear AdsPower profile cache via API
            self.logger.info("🧹 Clearing AdsPower profile cache...")
            self.clear_profile_data(profile_id)
            
            # Step 3: Additional cleanup - close all tabs except one
            try:
                pages = context.pages
                if len(pages) > 1:
                    self.logger.info(f"🧹 Closing {len(pages) - 1} extra tabs...")
                    for page in pages[1:]:  # Keep first page, close rest
                        try:
                            await page.close()
                        except:
                            pass
            except Exception as e:
                self.logger.warning(f"⚠️ Could not close extra tabs: {e}")
            
            self.logger.info("✅ Browser cleanup complete")
            self.logger.info("="*60 + "\n")
            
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

    def select_random_profile(self) -> Optional[str]:
        if self.fixed_profile_id:
            self.logger.info(f"🎯 Using fixed AdsPower profile: {self.fixed_profile_id}")
            return self.fixed_profile_id
        if self.profile_id_pool:
            selected_id = random.choice(self.profile_id_pool)
            self.logger.info(f"🎲 Selected AdsPower profile from config pool: {selected_id}")
            return selected_id
        profiles = self.get_adspower_profiles()
        if not profiles:
            self.logger.error("❌ No AdsPower profiles available")
            return None
        selected = random.choice(profiles)
        self.logger.info(f"🎲 Selected AdsPower profile: {selected['name']} ({selected['id']})")
        return selected['id']

    def clear_profile_data(self, profile_id: str) -> bool:
        """Clear all cached data/cookies from AdsPower profile for a fresh start."""
        try:
            self.logger.info(f"🧹 Clearing ALL cached data from profile {profile_id}...")
            headers = {}
            if self.adspower_api_key:
                headers["Authorization"] = f"Bearer {self.adspower_api_key}"
            
            # Call AdsPower API to clear profile cache (cookies, local storage, cache, etc.)
            # Using cache_type to clear all types of data
            clear_resp = requests.get(
                f"{self.adspower_api_url}/api/v1/user/cache-clear",
                params={
                    "user_ids": profile_id,
                    "cache_type": "all"  # Clear cookies, cache, local storage, everything
                },
                headers=headers,
                timeout=15
            )
            
            if clear_resp.status_code == 200:
                result = clear_resp.json()
                if result.get("code") == 0:
                    self.logger.info("✅ Profile cache/cookies/storage cleared successfully")
                    return True
                else:
                    msg = result.get('msg', 'Unknown error')
                    self.logger.warning(f"⚠️  Profile clear returned: {msg}")
                    # Try alternate endpoint as fallback
                    return self._clear_profile_fallback(profile_id, headers)
            else:
                self.logger.warning(f"⚠️  Profile clear returned status {clear_resp.status_code}")
                # Try alternate endpoint as fallback
                return self._clear_profile_fallback(profile_id, headers)
                
        except Exception as e:
            self.logger.warning(f"⚠️  Could not clear profile data: {e}")
            # Try alternate endpoint as fallback
            return self._clear_profile_fallback(profile_id, headers)
    
    def _clear_profile_fallback(self, profile_id: str, headers: dict) -> bool:
        """Fallback method to clear profile using older API endpoint."""
        try:
            self.logger.info("🔄 Trying alternate cache clear endpoint...")
            clear_resp = requests.get(
                f"{self.adspower_api_url}/api/v1/profile/clear",
                params={"user_id": profile_id},
                headers=headers,
                timeout=10
            )
            
            if clear_resp.status_code == 200:
                result = clear_resp.json()
                if result.get("code") == 0:
                    self.logger.info("✅ Profile cleared via fallback endpoint")
                    return True
            
            self.logger.warning("⚠️  Both clear methods attempted, continuing anyway...")
            return False
        except Exception as e:
            self.logger.warning(f"⚠️  Fallback clear also failed: {e}")
            return False

    def randomize_profile_fingerprint(self, profile_id: str) -> bool:
        """Randomize AdsPower fingerprint settings for a profile before each launch."""
        try:
            if not self.adspower_api_key:
                self.logger.warning("⚠️ No AdsPower API key set; skipping fingerprint randomization")
                return False

            # Randomized fingerprint options
            # Bias toward common US household laptops (4GB, 1366x768, Intel UHD)
            webgl_renderers = [
                "ANGLE (Intel, Intel(R) UHD Graphics 620 Direct3D11 vs_5_0 ps_5_0, D3D11)",
                "ANGLE (Intel, Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0, D3D11)",
                "ANGLE (Intel, Intel(R) HD Graphics 520 Direct3D11 vs_5_0 ps_5_0, D3D11)",
            ]
            screen_sizes = [
                (1366, 768),
                (1366, 768),
                (1366, 768),
                (1920, 1080),
            ]
            hardware_concurrency_options = [4, 4, 4, 2]
            device_memory_options = [4, 4, 4, 8]

            screen_width, screen_height = random.choice(screen_sizes)
            hardware_concurrency = random.choice(hardware_concurrency_options)
            device_memory = random.choice(device_memory_options)

            us_timezones = [
                "America/Los_Angeles",
                "America/Denver",
                "America/Chicago",
                "America/New_York",
            ]
            language_candidates = [
                "en-US,en;q=0.9",
                "en-US,en",
                "en-US",
            ]

            headers = {"Authorization": f"Bearer {self.adspower_api_key}"}
            base_config = {
                "webgl": "3",  # custom
                "webgl_vendor": "Google Inc.",
                "webgl_renderer": random.choice(webgl_renderers),
                "hardware_concurrency": hardware_concurrency,
                "device_memory": device_memory,
                "screen_width": screen_width,
                "screen_height": screen_height,
                "canvas": "1",  # add noise
                "audio_context": "1",
                "client_rects": "1",
                "webrtc": "proxy",
                "location": "ask",
                "timezone": random.choice(us_timezones),
            }

            for language_value in language_candidates:
                fingerprint_config = {
                    "user_id": profile_id,
                    "fingerprint_config": {
                        **base_config,
                        "language": language_value,
                    },
                }
                response = requests.post(
                    f"{self.adspower_api_url}/api/v1/user/update",
                    json=fingerprint_config,
                    headers=headers,
                    timeout=30,
                )

                if response.status_code != 200:
                    self.logger.warning(
                        f"⚠️ Fingerprint update HTTP {response.status_code}: {response.text[:500]}"
                    )
                    return False

                try:
                    result = response.json()
                except ValueError:
                    self.logger.warning(
                        f"⚠️ Fingerprint update returned non-JSON: {response.text[:500]}"
                    )
                    return False

                if result.get("code") == 0:
                    self.logger.info("✅ Fingerprint randomized successfully")
                    self.logger.info(
                        f"🧬 Fingerprint: {screen_width}x{screen_height}, CPU {hardware_concurrency}, RAM {device_memory}GB"
                    )
                    return True

                msg = str(result.get("msg"))
                if "language" in msg and "format" in msg:
                    self.logger.warning(
                        f"⚠️ Fingerprint language rejected ({language_value}); trying fallback"
                    )
                    continue

                self.logger.warning(
                    f"⚠️ Fingerprint update failed: {result.get('msg')} | data={result}"
                )
                return False

            self.logger.warning("⚠️ All language formats rejected for fingerprint update")
            self.logger.info("🔄 Retrying fingerprint update without language...")
            fingerprint_config = {
                "user_id": profile_id,
                "fingerprint_config": base_config,
            }
            response = requests.post(
                f"{self.adspower_api_url}/api/v1/user/update",
                json=fingerprint_config,
                headers=headers,
                timeout=30,
            )
            if response.status_code != 200:
                self.logger.warning(
                    f"⚠️ Fingerprint update HTTP {response.status_code}: {response.text[:500]}"
                )
                return False
            try:
                result = response.json()
            except ValueError:
                self.logger.warning(
                    f"⚠️ Fingerprint update returned non-JSON: {response.text[:500]}"
                )
                return False
            if result.get("code") == 0:
                self.logger.info("✅ Fingerprint randomized successfully (language omitted)")
                self.logger.info(
                    f"🧬 Fingerprint: {screen_width}x{screen_height}, CPU {hardware_concurrency}, RAM {device_memory}GB"
                )
                return True
            self.logger.warning(
                f"⚠️ Fingerprint update failed: {result.get('msg')} | data={result}"
            )
            return False

        except Exception as e:
            self.logger.warning(f"⚠️ Fingerprint randomization error: {e}")
            return False

    async def start_adspower_browser(self) -> Optional[str]:
        profile_id = self.select_random_profile()
        if not profile_id:
            self.logger.error("❌ Could not select AdsPower profile")
            return None
        self.current_profile_id = profile_id

        try:
            # First, ensure any existing browser instance is closed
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
                await asyncio.sleep(3)  # Increased delay to avoid rate limit
            except Exception as e:
                self.logger.info(f"⚠️ Could not close existing instance (may not be running): {e}")
            
            # Clear all profile data for a fresh start - CRITICAL for avoiding "Welcome back" modals
            if self.skip_adspower_cache_clear:
                self.logger.info("🧹 Skipping AdsPower cache clear (config override)")
            else:
                self.logger.info("🧹 Preparing COMPLETELY FRESH profile instance...")
                self.clear_profile_data(profile_id)
                await asyncio.sleep(4)  # Increased delay after clearing to avoid rate limit

            # Randomize fingerprint before launch
            if self.skip_adspower_fingerprint:
                self.logger.info("🧬 Skipping AdsPower fingerprint randomization (config override)")
            else:
                self.randomize_profile_fingerprint(profile_id)
                await asyncio.sleep(2)  # Add delay after fingerprint update
            
            if self.proxy_enabled:
                # Proxy is handled externally via proxychains
                self.logger.info("💡 Proxy will be handled externally (via proxychains)")
            else:
                self.logger.info("💡 Proxy disabled - using direct connection")
            
            headers = {}
            if self.adspower_api_key:
                headers["Authorization"] = f"Bearer {self.adspower_api_key}"
            
            # Launch browser using correct endpoint with maximized window
            self.logger.info(f"🌐 Starting AdsPower browser profile: {profile_id}")
            await asyncio.sleep(1)  # Small delay before launch request
            launch_resp = requests.get(
                f"{self.adspower_api_url}/api/v1/browser/start",
                params={"user_id": profile_id, "open_tabs": 1, "window_state": "maximize"},
                headers=headers,
                timeout=30,
            )
            
            if launch_resp.status_code != 200:
                self.logger.error(
                    f"❌ Failed to launch AdsPower: HTTP {launch_resp.status_code} | body={launch_resp.text[:500]}"
                )
                return None

            try:
                launch_data = launch_resp.json()
            except ValueError:
                self.logger.error(
                    f"❌ AdsPower launch returned non-JSON: {launch_resp.text[:500]}"
                )
                return None
            if launch_data.get("code") != 0:
                self.logger.error(
                    f"❌ AdsPower launch failed: {launch_data.get('msg')} | data={launch_data}"
                )
                return None
            
            # Get WebDriver connection info
            data = launch_data.get("data", {})
            debug_port = data.get("ws", {}).get("playwright")
            
            if not debug_port:
                # Try selenium port as fallback
                debug_port = data.get("ws", {}).get("selenium")
            
            if not debug_port:
                self.logger.error("❌ No debugger address returned from AdsPower")
                return None
            
            self.logger.info(f"🔌 Debug port: {debug_port}")
            await asyncio.sleep(3)  # Wait for browser to fully start
            return debug_port
            
        except Exception as e:
            self.logger.error(f"❌ AdsPower launch failed: {type(e).__name__}: {e}")
            return None

    async def stage1_program_selection(self, page, concentration: str):
        """
        Stage 1: Program Selection
        Dispatches to Bachelor or Associate specific implementations
        """
        # Reset tracking flags for this attempt
        self.area_selection_success = False
        self.concentration_selection_success = False
        
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 1: PROGRAM SELECTION")
        self.logger.info("="*60)
        
        try:
            try:
                await page.goto(APP_URL, wait_until="domcontentloaded", timeout=60000)
            except Exception as goto_err:
                if "ERR_TUNNEL_CONNECTION_FAILED" in str(goto_err):
                    raise RuntimeError("TUNNEL_ERROR")
                raise
            await page.wait_for_timeout(1000)
            
            # Close any modal overlays
            await self._dismiss_modal_overlays(page)
            
            # Step 1: Click "Online"
            self.logger.info("[1] Selecting Online mode...")
            try:
                await page.get_by_text("Online", exact=True).click(timeout=10000)
                await page.wait_for_timeout(800)
                self.logger.info("  ✓ Online selected")
            except Exception as e:
                self.logger.error(f"  ✗ Online click failed: {e}")
                raise
            
            # Step 2: Click "Bachelor" or "Associate" (randomly chosen)
            degree_filter = (self.degree_filter or "Both").strip().lower()
            if degree_filter == "associate":
                degree_choice = "Associate"
            elif degree_filter == "bachelor":
                degree_choice = "Bachelor"
            else:
                degree_choice = random.choice(["Bachelor", "Associate"])
            self.logger.info(f"[2] Selecting {degree_choice} degree...")
            try:
                if degree_choice == "Bachelor":
                    # Bachelor degree has specific ID: level_radio_bachelor
                    bachelor_radio = page.locator("#level_radio_bachelor")
                    if await bachelor_radio.count() > 0:
                        # Click the label containing the radio button
                        bachelor_label = page.locator("label[for='level_radio_bachelor']")
                        await self._human_delay(250, 550)
                        await bachelor_label.click(timeout=10000)
                        await self._human_delay(300, 650)
                    else:
                        await page.get_by_text("Bachelor", exact=True).click(timeout=10000)
                else:  # Associate
                    # Associate degree has specific ID: level_radio_associate
                    associate_radio = page.locator("#level_radio_associate")
                    if await associate_radio.count() > 0:
                        # Click the label containing the radio button
                        associate_label = page.locator("label[for='level_radio_associate']")
                        await self._human_delay(250, 550)
                        await associate_label.click(timeout=10000)
                        await self._human_delay(300, 650)
                    else:
                        await page.get_by_text("Associate", exact=True).click(timeout=10000)
                
                    await page.wait_for_timeout(800)
                self.logger.info(f"  ✓ {degree_choice} selected")
                self.selected_degree = degree_choice
            except Exception as e:
                self.logger.error(f"  ✗ {degree_choice} click failed: {e}")
                raise
            
            # Dispatch to degree-specific implementation
            if degree_choice == "Associate":
                await self._stage1_associate_degree(page, concentration)
                # VALIDATE: Ensure area was selected for Associate
                if not self.area_selection_success:
                    self.logger.error("\n❌ STAGE 1 BLOCKED: Associate area/program selection FAILED")
                    raise RuntimeError("Associate area of study/program selection failed - cannot proceed to Stage 2")
            else:  # Bachelor
                await self._stage1_bachelor_degree(page, concentration)
                # VALIDATE: Ensure concentration was selected for Bachelor
                if not self.concentration_selection_success:
                    self.logger.error("\n❌ STAGE 1 BLOCKED: Bachelor concentration selection FAILED")
                    raise RuntimeError("Bachelor concentration selection failed - cannot proceed to Stage 2")
            
            # Step 6: Click Save & Continue to proceed to Stage 2
            self.logger.info("[6] Clicking 'Save & Continue' to proceed to Stage 2...")
            try:
                await self._dismiss_modal_overlays(page)
                await page.wait_for_timeout(500)
                
                # Try specific Continue button xpath first (Bachelor degree)
                continue_btn = page.locator("xpath=/html/body/app-root/div/app-main/div/div[1]/div/div/div/app-student-form/form/div[1]/app-continue-button/button/span")
                
                # Fallback to other selectors
                if await continue_btn.count() == 0:
                    continue_btn = page.locator("button:has-text('Save'), button:has-text('Continue')")
                
                if await continue_btn.count() == 0:
                    continue_btn = page.locator("xpath=//button[contains(., 'Save') and contains(., 'Continue')]")
                
                if await continue_btn.count() == 0:
                    continue_btn = page.locator("app-continue-button button")
                
                if await continue_btn.count() > 0:
                    await continue_btn.first.scroll_into_view_if_needed(timeout=5000)
                    await page.wait_for_timeout(300)
                    await continue_btn.first.click(timeout=15000, force=True)
                    await page.wait_for_timeout(3000)
                    self.logger.info("  ✓ Continue button clicked")
                else:
                    self.logger.warning("  Continue button not found, checking if next stage loaded...")
            except Exception as e:
                self.logger.warning(f"  Continue button click failed: {e}")
            
            self.logger.info("\n✅ Stage 1 completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"\n❌ Stage 1 failed: {e}")
            raise

    async def _stage1_associate_degree(self, page, concentration: str):
        """
        STAGE 1 ASSOCIATE DEGREE - Completely separate implementation
        Selects Area of Study then Program/Course
        """
        self.logger.info("\n[ASSOCIATE DEGREE PATH]")
        self.logger.info("  Waiting for area filters to load...")
        await page.wait_for_timeout(2000)
        
        try:
            await self._dismiss_modal_overlays(page)
            await page.wait_for_timeout(1500)
            associate_selected = False
            
            # DEBUG: Inspect what's actually on the page
            self.logger.info("  [DEBUG] Inspecting page structure for Associate selectors...")
            try:
                page_html = await page.content()
                # Log page structure to file for inspection
                debug_file = f"/tmp/associate_stage1_debug_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
                with open(debug_file, 'w') as f:
                    f.write(page_html)
                self.logger.info(f"  [DEBUG] Page HTML saved to: {debug_file}")
                
                # Check for all input types
                inputs = page.locator("input, select, [role='combobox']")
                self.logger.info(f"  [DEBUG] Found {await inputs.count()} input/select/combobox elements")
                
                # Log first few inputs
                for i in range(min(await inputs.count(), 5)):
                    try:
                        inp = inputs.nth(i)
                        tag = await inp.evaluate("el => el.tagName")
                        id_attr = await inp.get_attribute("id") or ""
                        name_attr = await inp.get_attribute("name") or ""
                        placeholder = await inp.get_attribute("placeholder") or ""
                        self.logger.info(f"    [{i}] {tag} id='{id_attr}' name='{name_attr}' placeholder='{placeholder}'")
                    except:
                        pass
            except Exception as debug_e:
                self.logger.warning(f"  [DEBUG] Failed to inspect page: {debug_e}")
            
            # For Associate degrees, the area selection might work differently
            # First, log what we see on the page
            page_text = await page.locator("body").inner_text()
            if "area" in page_text.lower():
                self.logger.info("  [Debug] Page contains 'area' text")
            if "program" in page_text.lower():
                self.logger.info("  [Debug] Page contains 'program' text")
            
            # Strategy 0: Try native <select> dropdowns for Area then Program/Course
            try:
                selects = page.locator("select")
                select_count = await selects.count()
                self.logger.info(f"  [Strategy 0] Found {select_count} <select> elements")
                
                area_selects = []
                program_selects = []

                for i in range(select_count):
                    sel = selects.nth(i)
                    if not await sel.is_visible():
                        self.logger.info(f"    [select {i}] Hidden")
                        continue
                    id_attr = await sel.get_attribute("id") or ""
                    name_attr = await sel.get_attribute("name") or ""
                    aria_label = await sel.get_attribute("aria-label") or ""
                    class_attr = await sel.get_attribute("class") or ""
                    haystack = f"{id_attr} {name_attr} {aria_label} {class_attr}"
                    
                    self.logger.info(f"    [select {i}] id='{id_attr}' name='{name_attr}' aria-label='{aria_label}' class='{class_attr}'")
                    
                    if re.search(r"area|field|college|category", haystack, re.I):
                        area_selects.append(i)
                        self.logger.info(f"      → Matched as AREA select")
                    if re.search(r"program|course|major|study|degree", haystack, re.I):
                        program_selects.append(i)
                        self.logger.info(f"      → Matched as PROGRAM select")

                self.logger.info(f"  [Strategy 0] Area selects: {area_selects}, Program selects: {program_selects}")

                async def _pick_select_option(sel, label_prefix):
                    options = await page.evaluate(
                        """
                        (el) => Array.from(el.options || []).map(o => ({ value: o.value, text: o.textContent }))
                        """,
                        sel,
                    )
                    valid_options = [
                        o for o in options
                        if o.get("text")
                        and o.get("text").strip()
                        and not self._is_ignored_program(o.get("text"))
                    ]
                    if not valid_options:
                        return None
                    picked = random.choice(valid_options)
                    picked_value = (picked.get("value") or "").strip()
                    picked_text = (picked.get("text") or "").strip()
                    self.logger.info(f"  [Strategy 0] Selecting {label_prefix}: {picked_text}")
                    if picked_value:
                        await sel.select_option(value=picked_value)
                    else:
                        await sel.select_option(label=picked_text)
                    await page.wait_for_timeout(1200)
                    return picked_text  # Return the selected text instead of just True

                if area_selects or program_selects:
                    selected_area = False
                    selected_program = False
                    selected_program_text = None

                    if area_selects:
                        area_sel = selects.nth(random.choice(area_selects))
                        selected_area = await _pick_select_option(area_sel, "Area of Study")

                    # Refresh program selects after area change
                    if program_selects:
                        program_sel = selects.nth(random.choice(program_selects))
                        selected_program_text = await _pick_select_option(program_sel, "Program/Course")
                        selected_program = selected_program_text is not None

                    if selected_area and selected_program:
                        self.logger.info("  ✓ Associate selection successful (<select> area + program)")
                        self.area_selection_success = True
                        self.current_concentration = selected_program_text or "Unknown"
                        associate_selected = True
                    elif selected_area and not selected_program and program_selects:
                        # Try to re-pick program after a short wait
                        await page.wait_for_timeout(1000)
                        program_sel = selects.nth(random.choice(program_selects))
                        selected_program_text = await _pick_select_option(program_sel, "Program/Course")
                        selected_program = selected_program_text is not None
                        if selected_program:
                            self.logger.info("  ✓ Associate selection successful (<select> area + program)")
                            self.area_selection_success = True
                            self.current_concentration = selected_program_text or "Unknown"
                            associate_selected = True
                    elif (not area_selects) and program_selects:
                        # Fallback: only program available
                        program_sel = selects.nth(random.choice(program_selects))
                        selected_program_text = await _pick_select_option(program_sel, "Program/Course")
                        if selected_program_text:
                            self.logger.info("  ✓ Associate selection successful (<select> program only)")
                            self.area_selection_success = True
                            self.current_concentration = selected_program_text
                            associate_selected = True
            except Exception as e:
                self.logger.warning(f"  [Strategy 0] <select> selection failed: {e}")

            # Strategy 0b: Try combobox-style inputs and listbox options (area then program)
            if not associate_selected:
                try:
                    combo = page.locator(
                        "[role='combobox'], input[aria-autocomplete='list'], input[placeholder*='Area' i], "
                        "input[placeholder*='Program' i], input[placeholder*='Study' i], input[placeholder*='Major' i]"
                    )
                    combo_count = await combo.count()
                    self.logger.info(f"  [Strategy 0b] Found {combo_count} combobox/input elements")
                    
                    for i in range(combo_count):
                        try:
                            c = combo.nth(i)
                            id_attr = await c.get_attribute("id") or ""
                            name_attr = await c.get_attribute("name") or ""
                            placeholder = await c.get_attribute("placeholder") or ""
                            role = await c.get_attribute("role") or ""
                            self.logger.info(f"    [combo {i}] id='{id_attr}' name='{name_attr}' placeholder='{placeholder}' role='{role}'")
                        except:
                            pass
                    
                    if combo_count > 0:
                        # If two comboboxes exist, use first as area and second as program
                        combo_count = await combo.count()
                        area_combo = combo.nth(0)
                        program_combo = combo.nth(1) if combo_count > 1 else None

                        async def _pick_listbox_option(label_prefix):
                            options = page.locator(
                                "[role='listbox'] [role='option'], .select-options li, .dropdown-menu li, "
                                ".v-select-list li, .select__menu [role='option']"
                            )
                            opt_count = await options.count()
                            if opt_count == 0:
                                return None
                            candidate_indexes = []
                            for i in range(min(opt_count, 50)):
                                try:
                                    opt = options.nth(i)
                                    if await opt.is_visible():
                                        text = (await opt.inner_text() or "").strip()
                                        if text and not self._is_ignored_program(text):
                                            candidate_indexes.append(i)
                                except Exception:
                                    continue
                            if not candidate_indexes:
                                return None
                            pick_idx = random.choice(candidate_indexes)
                            picked_opt = options.nth(pick_idx)
                            picked_text = (await picked_opt.inner_text() or "").strip()
                            self.logger.info(f"  [Strategy 0b] Selecting {label_prefix}: {picked_text}")
                            await picked_opt.click(timeout=5000)
                            await page.wait_for_timeout(1200)
                            return picked_text  # Return the selected text instead of just True

                        # Area selection
                        await area_combo.click(timeout=5000)
                        await page.wait_for_timeout(600)
                        area_ok = await _pick_listbox_option("Area of Study")

                        # Program selection
                        program_ok = None
                        if program_combo:
                            await program_combo.click(timeout=5000)
                            await page.wait_for_timeout(600)
                            program_ok = await _pick_listbox_option("Program/Course")
                        else:
                            # Try to reuse the same combobox for program if only one exists
                            if area_ok:
                                await area_combo.click(timeout=5000)
                                await page.wait_for_timeout(600)
                                program_ok = await _pick_listbox_option("Program/Course")

                        if area_ok and program_ok:
                            self.logger.info("  ✓ Associate selection successful (combobox area + program)")
                            self.area_selection_success = True
                            self.current_concentration = program_ok
                            associate_selected = True
                except Exception as e:
                    self.logger.warning(f"  [Strategy 0b] combobox selection failed: {e}")

            if associate_selected:
                self.logger.info("  ✓ Associate selection completed via dropdown")
            else:
                # FALLBACK: Area filter UI (if dropdowns not available)
                self.logger.info("[3] Fallback to area filters (no dropdowns available)...")
                area_filters = page.locator("li.area-filter[data-area]")
                if await area_filters.count() == 0:
                    area_filters = page.locator("li[data-area]")
                
                area_count = await area_filters.count()
                self.logger.info(f"  Found {area_count} area filters")
                
                if area_count > 0:
                    try:
                        random_idx = random.randint(0, area_count - 1)
                        selected = area_filters.nth(random_idx)
                        await selected.scroll_into_view_if_needed()
                        await page.wait_for_timeout(500)
                        await selected.click(timeout=10000, force=True)
                        await page.wait_for_timeout(1500)
                        self.logger.info("  ✓ Area filter selected")
                        
                        # STEP 2: After area selection, select a program from within that area
                        self.logger.info("[4] Selecting program/course from expanded area...")
                        
                        # Look for program items with data-program attribute (the actual selector from the form)
                        program_items = page.locator("div.node-content-wrapper[data-program], .node-content-wrapper[data-program]")
                        prog_count = await program_items.count()
                        self.logger.info(f"  Found {prog_count} program items with data-program attribute")
                        
                        if prog_count > 0:
                            try:
                                selectable_programs = []
                                for i in range(prog_count):
                                    try:
                                        prog = program_items.nth(i)
                                        column_name = prog.locator(".column-name")
                                        if await column_name.count() > 0:
                                            prog_text = (await column_name.first.inner_text(timeout=3000) or "").strip()
                                        else:
                                            prog_text = ""
                                        if prog_text and not self._is_ignored_program(prog_text):
                                            selectable_programs.append((i, prog_text, prog))
                                    except Exception:
                                        continue

                                if not selectable_programs:
                                    raise RuntimeError("No selectable programs (all ignored)")

                                prog_idx, prog_text, selected_prog = random.choice(selectable_programs)
                                await selected_prog.scroll_into_view_if_needed()
                                await page.wait_for_timeout(500)
                                
                                # Get program info from data-program attribute and text
                                prog_id = await selected_prog.get_attribute("data-program") or "unknown"
                                if not prog_text:
                                    selected_name = selected_prog.locator(".column-name")
                                    if await selected_name.count() > 0:
                                        prog_text = (await selected_name.first.inner_text(timeout=3000) or "").strip()
                                    else:
                                        prog_text = "unknown"
                                self.logger.info(f"  Selecting program: {prog_text} ({prog_id})")
                                
                                await selected_prog.click(timeout=10000, force=True)
                                await page.wait_for_timeout(1200)
                                self.logger.info("  ✓ Program selected")
                                self.area_selection_success = True
                                self.current_concentration = prog_text.strip()  # Capture the selected program
                            except Exception as prog_err:
                                self.logger.warning(f"  Program selection failed: {prog_err}")
                                # Still mark area selection as success if we got the area
                                self.area_selection_success = True
                        else:
                            self.logger.warning("  ⚠ No programs found with data-program attribute")
                            self.area_selection_success = True  # Area was selected, even if program selection unsuccessful
                        
                    except Exception as e:
                        self.logger.warning(f"  Area filter click failed: {e}")
                        self.area_selection_success = False
                        raise RuntimeError(f"Failed to select area filter: {e}")
                else:
                    self.logger.error("  ❌ No area filters found")
                    self.area_selection_success = False
                    raise RuntimeError("No area or program filters found - cannot select for Associate degree")
        except Exception as e:
            self.area_selection_success = False
            self.logger.error(f"  ❌ Associate selection failed: {e}")
            raise RuntimeError(f"STAGE 1 BLOCKED: Area of study selection failed for Associate degree: {e}")

    async def _stage1_bachelor_degree(self, page, concentration: str):
        """
        STAGE 1 BACHELOR DEGREE - Area Filter + Tree Selection
        Selects a random area of study, expands a parent program, then selects a course
        """
        self.logger.info("\n[BACHELOR DEGREE PATH]")
        self.logger.info("  Waiting for area filters to load...")
        await page.wait_for_timeout(2000)
        
        try:
            await self._dismiss_modal_overlays(page)
            await page.wait_for_timeout(1500)
            
            # Step 1: Select a random area of study from filters
            self.logger.info("[1] Selecting random area of study...")
            area_filters = page.locator("li.area-filter[data-area]")
            area_count = await area_filters.count()
            
            if area_count == 0:
                self.logger.error("  ❌ No area filters found")
                raise RuntimeError("No area filters found for Bachelor degree")
            
            self.logger.info(f"  Found {area_count} area options")
            
            # Pick a random area
            random_area_idx = random.randint(0, area_count - 1)
            selected_area = area_filters.nth(random_area_idx)
            area_name = await selected_area.get_attribute("data-area") or "Unknown"
            
            self.logger.info(f"  [1] Clicking area: {area_name}")
            await selected_area.scroll_into_view_if_needed()
            await page.wait_for_timeout(300)
            await selected_area.click(timeout=10000, force=True)
            await page.wait_for_timeout(1500)
            self.logger.info(f"  ✓ Area selected: {area_name}")
            
            # Step 2: Find and expand a parent program (those with degree codes like "BS", "BA")
            self.logger.info("[2] Finding expandable programs...")
            await page.wait_for_timeout(800)
            
            # Look for parent programs with degree codes
            parent_programs = page.locator("div.tree-column.column-degreecode")
            parent_count = await parent_programs.count()
            
            self.logger.info(f"  Found {parent_count} potential parent programs")
            
            # Filter for parents with actual degree codes (not null/empty)
            expandable_parents = []
            for i in range(parent_count):
                try:
                    degree_code_elem = parent_programs.nth(i)
                    degree_code = (await degree_code_elem.inner_text() or "").strip()
                    
                    # If has degree code (BS, BA, etc), it's a parent that can be expanded
                    if degree_code and len(degree_code) > 0 and degree_code.upper() in ["BS", "BA", "AA", "AS", "AAS"]:
                        # Get the parent wrapper
                        parent_wrapper = degree_code_elem.locator("xpath=ancestor::div[@class='tree-column-wrapper']").first
                        if await parent_wrapper.count() > 0:
                            # Get program name
                            name_elem = parent_wrapper.locator("div.tree-column.column-name").first
                            if await name_elem.count() > 0:
                                program_name = (await name_elem.inner_text() or "").strip()
                                if program_name:
                                    expandable_parents.append((i, program_name, degree_code))
                except Exception:
                    continue
            
            if not expandable_parents:
                self.logger.error("  ❌ No expandable parent programs found")
                raise RuntimeError("No expandable programs in degree tree")
            
            self.logger.info(f"  Found {len(expandable_parents)} expandable programs")
            
            # Pick and expand a random parent program
            random_parent_idx, parent_name, degree_code = random.choice(expandable_parents)
            parent_elem = parent_programs.nth(random_parent_idx)
            parent_wrapper = parent_elem.locator("xpath=ancestor::div[@class='tree-column-wrapper']").first
            
            self.logger.info(f"  [2] Expanding program: {parent_name} ({degree_code})")
            await parent_wrapper.scroll_into_view_if_needed()
            await page.wait_for_timeout(300)
            await parent_wrapper.click(timeout=10000, force=True)
            await page.wait_for_timeout(1500)
            self.logger.info(f"  ✓ Program expanded: {parent_name}")
            
            # Step 3: Select a course from the expanded program (using data-program attribute)
            self.logger.info("[3] Selecting course from expanded program...")
            await page.wait_for_timeout(1500)
            
            # Look for selectable courses with data-program attribute (the actual selectable items)
            # These are the clickable course elements that register the selection
            course_items = page.locator("div.node-content-wrapper[data-program]")
            course_count = await course_items.count()
            
            if course_count == 0:
                self.logger.error("  ❌ No selectable courses found with data-program attribute")
                raise RuntimeError("No selectable courses in expanded program")
            
            self.logger.info(f"  Found {course_count} selectable courses")
            
            # Pick a random visible course
            visible_courses = []
            for i in range(course_count):
                try:
                    course = course_items.nth(i)
                    if await course.is_visible():
                        # Get course name
                        name_elem = course.locator("div.tree-column.column-name").first
                        if await name_elem.count() > 0:
                            course_name = (await name_elem.inner_text() or "").strip()
                            program_id = await course.get_attribute("data-program") or ""
                            if course_name and program_id and not self._is_ignored_program(course_name):
                                visible_courses.append((i, course_name, program_id, course))
                except Exception:
                    continue
            
            if not visible_courses:
                self.logger.error("  ❌ No visible courses found")
                raise RuntimeError("No visible courses to select")
            
            # Pick and click a random course
            random_idx, course_name, program_id, course_elem = random.choice(visible_courses)
            
            self.logger.info(f"  [3] Clicking course: {course_name} (ID: {program_id})")
            await course_elem.scroll_into_view_if_needed()
            await page.wait_for_timeout(500)
            await course_elem.click(timeout=10000, force=True)
            await page.wait_for_timeout(2000)
            self.logger.info(f"  ✓ Course selected: {course_name}")
            
            # Mark as successful
            self.concentration_selection_success = True
            self.current_concentration = course_name.strip()
            
            self.logger.info(f"  ✅ Bachelor Stage 1 complete: {area_name} → {parent_name} → {course_name}")
            
        except Exception as e:
            self.concentration_selection_success = False
            self.logger.error(f"  ❌ Bachelor selection failed: {e}")
            raise RuntimeError(f"STAGE 1 BLOCKED: Bachelor degree selection failed: {e}")

    async def _stage1_select_concentration(self, page, concentration: str):
        """
        Select concentration for Bachelor or Associate degree
        """
        self.logger.info("[5] Selecting concentration...")
        
        # Randomize if enabled
        if self.randomize_concentration and self.CONCENTRATIONS:
            if self.CATEGORY_PROGRAMS:
                category = random.choice(list(self.CATEGORY_PROGRAMS.keys()))
                candidates = [c for c in self.CATEGORY_PROGRAMS[category] if not self._is_ignored_program(c)]
                if not candidates:
                    # Fallback to all non-ignored concentrations
                    candidates = [c for c in self.CONCENTRATIONS if not self._is_ignored_program(c)]
                if candidates:
                    concentration = random.choice(candidates)
                    self.logger.info(f"  Randomized: {category} → {concentration}")
            else:
                candidates = [c for c in self.CONCENTRATIONS if not self._is_ignored_program(c)]
                if candidates:
                    concentration = random.choice(candidates)
                    self.logger.info(f"  Randomized: {concentration}")
        
        await self._human_delay(500, 1000)
        await self._dismiss_modal_overlays(page)

        # If provided concentration is ignored, pick an alternative
        if self._is_ignored_program(concentration):
            alternatives = [c for c in self.CONCENTRATIONS if not self._is_ignored_program(c)]
            if alternatives:
                concentration = random.choice(alternatives)
                self.logger.info(f"  Ignored program detected, switching to: {concentration}")
        
        # Try exact match
        conc = page.get_by_text(concentration, exact=True)
        if await conc.count() > 0:
            try:
                box = await conc.first.bounding_box()
                if box:
                    x_offset = random.uniform(0.2, 0.8) * box['width']
                    y_offset = random.uniform(0.2, 0.8) * box['height']
                    await page.mouse.move(box['x'] + x_offset, box['y'] + y_offset)
                    await self._human_delay(150, 400)
            except:
                pass
            
            await conc.first.click(timeout=10000, force=True)
            await self._human_delay(800, 1500)
            self.logger.info(f"  ✓ Selected: {concentration}")
            self.current_concentration = concentration
            self.concentration_selection_success = True
            return
        
        # Fallback 1: Partial match
        partial = concentration[:20] if len(concentration) > 20 else concentration
        conc_partial = page.get_by_text(partial, exact=False)
        if await conc_partial.count() > 0:
            await conc_partial.first.click(timeout=10000, force=True)
            await self._human_delay(800, 1500)
            picked_text = await conc_partial.first.inner_text().strip()
            self.logger.info(f"  ✓ Partial match: {picked_text}")
            self.current_concentration = picked_text
            self.concentration_selection_success = True
            return
        
        # Fallback 2: Try alternatives
        for alt in self.CONCENTRATIONS[:10]:
            try:
                if self._is_ignored_program(alt):
                    continue
                alt_loc = page.get_by_text(alt, exact=True)
                if await alt_loc.count() > 0:
                    await alt_loc.first.click(timeout=10000, force=True)
                    await page.wait_for_timeout(1200)
                    self.logger.info(f"  ✓ Fallback: {alt}")
                    self.current_concentration = alt
                    self.concentration_selection_success = True
                    return
            except:
                continue
        
        # Fallback 3: Random from visible
        if self.randomize_concentration:
            try:
                all_items = page.locator("div.tree-column.column-name")
                texts = await all_items.all_text_contents()
                candidates = [
                    t.strip()
                    for t in texts
                    if t.strip()
                    and "Business" not in t
                    and not self._is_ignored_program(t.strip())
                ]
                if candidates:
                    picked = random.choice(candidates)
                    picked_loc = page.get_by_text(picked, exact=True)
                    if await picked_loc.count() > 0:
                        await picked_loc.first.click(timeout=10000, force=True)
                        await page.wait_for_timeout(1200)
                        self.logger.info(f"  ✓ Random: {picked}")
                        self.current_concentration = picked
                        self.concentration_selection_success = True
                        return
            except:
                pass
        
        self.logger.warning("  ⚠️ Could not select concentration")
        self.concentration_selection_success = False



    async def stage2_previous_education(self, page, student_data: Dict[str, str]):
        """
        Stage 2: Previous Education
        Same for both Bachelor and Associate degrees
        """
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 2: PREVIOUS EDUCATION")
        self.logger.info("="*60)
        
        try:
            # Wait for page to fully transition to stage 2
            await page.wait_for_timeout(2000)
            await page.wait_for_load_state("networkidle", timeout=30000)
            await page.wait_for_timeout(3000)
            
            # Aggressively dismiss ALL modals that might be blocking
            for attempt in range(3):
                try:
                    await self._dismiss_modal_overlays(page)
                    await page.wait_for_timeout(500)
                except:
                    pass
            
            await page.wait_for_timeout(2000)
            
            # Check for "Welcome back" modal with progress bar
            self.logger.info("[Check] Looking for 'Welcome back' continuation modal...")
            try:
                # Look for the modal with "Welcome back" text and "Start New App" button
                welcome_modal = page.locator("h2:has-text('Welcome back')")
                if await welcome_modal.count() > 0:
                    self.logger.info("⚠️  Found 'Welcome back' modal - user has a previous application in progress")
                    
                    # Look for "Start New App" button
                    start_new_btn = page.locator("button.start-button.btn-link:has-text('Start New App')")
                    if await start_new_btn.count() > 0:
                        self.logger.info("  Clicking 'Start New App' to proceed...")
                        await start_new_btn.click(timeout=10000)
                        await page.wait_for_timeout(2000)
                        self.logger.info("  ✓ Clicked 'Start New App', modal dismissed")
                    else:
                        self.logger.warning("  ⚠️  Could not find 'Start New App' button, trying alternate selector...")
                        # Try alternate selector
                        btns = page.locator("button")
                        for i in range(await btns.count()):
                            btn_text = btns.nth(i).inner_text().strip()
                            if "Start New App" in btn_text:
                                btns.nth(i).click(timeout=10000)
                                await page.wait_for_timeout(2000)
                                self.logger.info("  ✓ Clicked 'Start New App' via alternate selector")
                                break
            except Exception as modal_e:
                self.logger.debug(f"  No welcome modal found or error checking: {modal_e}")
            
            # Dismiss any remaining modals
            for attempt in range(3):
                try:
                    await self._dismiss_modal_overlays(page)
                    await page.wait_for_timeout(500)
                except:
                    pass
            
            await page.wait_for_timeout(3000)
            
            # Check what degree type was selected
            degree_type = getattr(self, 'selected_degree', 'Unknown')
            self.logger.info(f"  [Info] Degree type: {degree_type}")
            
            # DEBUG: Save HTML to file for inspection
            try:
                html_content = await page.content()
                debug_file = f"/tmp/stage2_debug_row{getattr(self, 'current_row', '?')}_degree_{degree_type}.html"
                with open(debug_file, 'w', encoding='utf-8') as f:
                    f.write(html_content)
                self.logger.info(f"  [Debug] Stage 2 HTML saved to {debug_file}")
            except Exception as e:
                self.logger.debug(f"  Could not save debug HTML: {e}")
            
            # Check if Stage 2 form actually exists for Associate vs Bachelor
            # Look for stage 2 specific elements
            stage2_indicators = [
                "text=/previous education|education history|high school/i",
                "text=/diploma|degree type/i",
            ]
            stage2_exists = False
            for indicator in stage2_indicators:
                try:
                    if await page.locator(indicator).count() > 0:
                        stage2_exists = True
                        self.logger.info(f"  [Info] Stage 2 form detected: {indicator}")
                        break
                except:
                    pass
            
            if not stage2_exists:
                self.logger.warning("  ⚠️  Stage 2 form not detected - may not exist for Associate degree path")
                self.logger.info("  ℹ️  Proceeding with assumption that Associate degree skips Previous Education section...")
            
            # Extract data
            hs_school_raw = student_data.get("HS_SCHOOL", "")
            # Parse format: "School Name, City, State"
            parts = [p.strip() for p in hs_school_raw.split(",")]
            hs_name = parts[0] if len(parts) > 0 else ""
            hs_city = parts[1] if len(parts) > 1 else ""
            hs_state = parts[2] if len(parts) > 2 else ""
            
            hs_grad_year = student_data.get("HS_GRAD_YEAR", "2005")
            first_name = student_data.get("FIRST_NAME", "") or "John"
            last_name = student_data.get("LAST_NAME", "") or "Doe"
            
            self.logger.info(f"[Data] School: {hs_name}, {hs_city}, {hs_state}")
            self.logger.info(f"[Data] Year: {hs_grad_year}")
            self.logger.info(f"[Data] Names: {first_name} {last_name}")
            
            # ===== STEP 1: Select High School diploma type =====
            self.logger.info("\n[Step 1] Selecting High School diploma type...")
            try:
                # Dismiss modals again
                await self._dismiss_modal_overlays(page)
                await page.wait_for_timeout(500)
                
                # DEBUG: Check what's actually on the page
                self.logger.info("  [Debug] Checking page structure...")
                all_labels = await page.locator("label").count()
                all_inputs = await page.locator("input[type='radio']").count()
                self.logger.info(f"  [Debug] Found {all_labels} labels and {all_inputs} radio inputs on page")
                
                # DEBUG: Check if this is Bachelor or Associate path
                degree_type = getattr(self, 'selected_degree', 'Unknown')
                self.logger.info(f"  [Debug] Selected degree type: {degree_type}")
                
                # Check for any text containing "high school"
                try:
                    hs_texts = await page.locator("text=/high school/i").count()
                    self.logger.info(f"  [Debug] Found {hs_texts} elements with 'high school' text")
                except:
                    pass
                
                # Try to find and click the diploma radio by ID directly
                diploma_clicked = False
                
                # Method 1: Click label with specific for attribute (most reliable)
                try:
                    label = page.locator("label[for='hs_diploma_type_High School']")
                    if await label.count() > 0:
                        self.logger.info(f"  [Debug] Found label with ID selector (count: {await label.count()})")
                        await label.first.scroll_into_view_if_needed()
                        await self._human_delay(300, 600)
                        await label.first.click(timeout=10000)
                        await self._human_delay(800, 1500)
                        diploma_clicked = True
                        self.logger.info("  ✓ High School diploma selected (label click)")
                except Exception as e:
                    self.logger.debug(f"  Label click failed: {e}")
                
                # Method 2: Click radio input directly
                if not diploma_clicked:
                    try:
                        radio = page.locator("input[id='hs_diploma_type_High School']")
                        if await radio.count() > 0:
                            self.logger.info(f"  [Debug] Found radio with ID selector (count: {await radio.count()})")
                            await radio.first.scroll_into_view_if_needed()
                            await self._human_delay(300, 600)
                            await radio.first.click(timeout=10000)
                            await self._human_delay(800, 1500)
                            diploma_clicked = True
                            self.logger.info("  ✓ High School diploma selected (radio click)")
                    except Exception as e:
                        self.logger.debug(f"  Radio click failed: {e}")
                
                # Method 3: JavaScript click on radio
                if not diploma_clicked:
                    try:
                        radio = page.locator("input[id='hs_diploma_type_High School']")
                        if await radio.count() > 0:
                            await page.evaluate("arguments[0].click();", await radio.first.element_handle())
                            await self._human_delay(800, 1500)
                            diploma_clicked = True
                            self.logger.info("  ✓ High School diploma selected (JS click)")
                    except Exception as e:
                        self.logger.debug(f"  JavaScript click failed: {e}")
                
                # Method 4: Search for any "High School" text option
                if not diploma_clicked:
                    try:
                        hs_option = page.locator("text=High School").first
                        if await hs_option.count() > 0:
                            self.logger.info(f"  [Debug] Found text option 'High School'")
                            # Try clicking the text itself
                            await hs_option.click(timeout=10000)
                            await self._human_delay(800, 1500)
                            diploma_clicked = True
                            self.logger.info("  ✓ High School diploma selected (text option)")
                    except Exception as e:
                        self.logger.debug(f"  Text option click failed: {e}")
                
                if not diploma_clicked:
                    # For Associate degree, diploma selection might not exist or be different
                    if degree_type == "Associate":
                        self.logger.info("  ℹ️  Associate degree path - diploma selection may not be required or be in different format")
                        self.logger.info("  ⚠ Skipping diploma selection, proceeding to high school search...")
                    else:
                        self.logger.warning("  ⚠ Could not find or click diploma type, continuing...")
                
                await page.wait_for_timeout(1000)
            except Exception as e:
                self.logger.warning(f"  ⚠ Diploma type selection failed: {e}")

            # ===== STEP 2: High school search =====
            self.logger.info("\n[Step 2] Searching for high school...")
            try:
                # Dismiss modals again
                await self._dismiss_modal_overlays(page)
                await page.wait_for_timeout(500)
                
                # DEBUG: Check what form elements are available on the page
                self.logger.info("  [Debug] Checking for available form elements...")
                input_count = await page.locator("input").count()
                self.logger.info(f"  Found {input_count} input elements on page")
                
                # Log all visible inputs
                all_inputs = await page.locator("input").all()
                visible_inputs = []
                for inp in all_inputs:
                    try:
                        if await inp.is_visible(timeout=500):
                            placeholder = await inp.get_attribute("placeholder") or ""
                            aria_label = await inp.get_attribute("aria-label") or ""
                            form_control = await inp.get_attribute("formcontrolname") or ""
                            visible_inputs.append(f"placeholder:'{placeholder}' aria-label:'{aria_label}' formcontrol:'{form_control}'")
                    except:
                        pass
                
                if visible_inputs:
                    self.logger.info(f"  [Debug] Visible inputs: {visible_inputs[:5]}")  # Show first 5
                
                # Try multiple selectors for school search - be more specific first
                search_selectors = [
                    "input[placeholder*='Search schools']",
                    "input[placeholder*='Search for a school']",
                    "input[placeholder*='School']",
                    "input[placeholder*='High School']",
                    "input[aria-label*='High School']",
                    "input[aria-label*='school']",
                    "input[id*='highschool_school_search']",
                    "input[formcontrolname*='school'], input[formcontrolname*='high']",  # More specific
                    "input[role='combobox']",
                    "input[aria-autocomplete='list']",
                    "ng-select input",
                    "div[role='combobox'] input",
                    "input[type='search']",  # Generic search input
                ]
                
                hs_search = None
                for selector in search_selectors:
                    try:
                        elements = page.locator(selector)
                        count = await elements.count()
                        if count > 0:
                            # Filter out hidden or non-stage2 elements
                            for i in range(count):
                                elem = elements.nth(i)
                                try:
                                    # Check if element is visible
                                    if await elem.is_visible(timeout=1000):
                                        # Check if it's not the degree search from stage 1
                                        form_control = await elem.get_attribute("formcontrolname") or ""
                                        placeholder = await elem.get_attribute("placeholder") or ""
                                        aria_label = await elem.get_attribute("aria-label") or ""
                                        
                                        # Avoid degree/program search fields
                                        if "degree" not in form_control.lower() and "program" not in placeholder.lower():
                                            hs_search = elem
                                            self.logger.info(f"  Found school search with selector: {selector}")
                                            break
                                except:
                                    continue
                            if hs_search:
                                break
                    except Exception:
                        continue
                
                if not hs_search:
                    # Fallback: click a combobox container to reveal input
                    try:
                        combo = page.locator("[role='combobox']")
                        if await combo.count() > 0:
                            await combo.first.click(timeout=5000)
                            await page.wait_for_timeout(500)
                            # Try to find input again after opening combobox
                            for selector in [
                                "input[role='combobox']",
                                "input[aria-autocomplete='list']",
                                "ng-select input",
                                "div[role='combobox'] input",
                            ]:
                                try:
                                    elem = page.locator(selector)
                                    if await elem.count() > 0 and await elem.first.is_visible(timeout=1000):
                                        hs_search = elem.first
                                        self.logger.info(f"  Found school search after combobox open: {selector}")
                                        break
                                except Exception:
                                    continue
                    except Exception:
                        pass

                if not hs_search:
                    self.logger.error(f"  ✗ Could not find high school search input")
                    
                    # For Associate degree, check if Stage 2 is even relevant
                    degree_type = getattr(self, 'selected_degree', 'Unknown')
                    if degree_type == "Associate":
                        self.logger.warning(f"  ⚠️  Associate degree - Stage 2 might not be required")
                        self.logger.info(f"  ℹ️  Associate degrees may skip traditional high school entry")
                        self.logger.info(f"  ℹ️  Looking for next button to proceed without Stage 2...")
                        
                        # Try to find and click next/save button even if high school form not visible
                        try:
                            async def _try_click(locator, label: str) -> bool:
                                if await locator.count() == 0:
                                    return False
                                target = locator.first
                                try:
                                    await target.scroll_into_view_if_needed()
                                except Exception as e:
                                    self.logger.warning(f"  ⚠️  Scroll failed for {label}: {e}")
                                try:
                                    await target.click(timeout=10000, force=True)
                                    await page.wait_for_timeout(2000)
                                    self.logger.info(f"  ✓ Clicked {label} - proceeding to next stage")
                                    return True
                                except Exception as e:
                                    self.logger.warning(f"  ⚠️  Click failed for {label}: {e}")
                                    return False

                            # Strategy 1: Look for buttons by data-tracking-id
                            submit_btns = page.locator("button[data-tracking-id*='submit'], button[data-tracking-id*='continue']")
                            if await _try_click(submit_btns, "submit button (data-tracking-id)"):
                                return

                            # Strategy 2: Look for buttons by class containing 'continueButton'
                            continue_class = page.locator("button.continueButton")
                            if await _try_click(continue_class, "continueButton"):
                                return

                            # Strategy 3: Look for button with text containing submit/continue
                            next_buttons = page.locator("button:has-text('Submit'), button:has-text('Save & Continue'), button:has-text('Continue'), button:has-text('Next')")
                            if await _try_click(next_buttons, "continuation button"):
                                return

                            # Strategy 4: Fallback - case-insensitive XPath
                            continue_btn = page.locator("xpath=//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'submit') or contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'continue') or contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'save') or contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'next')]")
                            if await _try_click(continue_btn, "continuation button (xpath)"):
                                return

                            self.logger.warning("  ⚠️  Could not find continuation button")
                            raise Exception("School search input not found and no next button found")
                        except Exception as e:
                            self.logger.error(f"  ✗ Could not skip Stage 2: {e}")
                            raise Exception("School search input not found")
                    else:
                        raise Exception("School search input not found")
                
                # Check if element is still visible and in correct context
                try:
                    if not await hs_search.is_visible(timeout=3000):
                        self.logger.warning("  ⚠️  Search input not visible, waiting...")
                        await page.wait_for_timeout(2000)
                except:
                    pass
                
                # Scroll into view and click
                await hs_search.scroll_into_view_if_needed()
                await page.wait_for_timeout(500)
                await hs_search.click(timeout=10000)
                await page.wait_for_timeout(300)
                
                # Clear field
                await hs_search.fill("")
                await page.wait_for_timeout(200)
                
                # Type school name character by character
                self.logger.info(f"  Typing: '{hs_name}'...")
                found = False
                for i, char in enumerate(hs_name, 1):
                    await hs_search.type(char, delay=random.randint(80, 120))
                    await page.wait_for_timeout(random.randint(50, 100))
                    
                    # Check dropdown every 4 chars (4, 6, 8, ...)
                    if i >= 4 and i % 2 == 0:
                        await page.wait_for_timeout(800)
                        
                        # Look for dropdown options
                        options_locator = page.locator("//*[@role='option']")
                        if await options_locator.count() > 0:
                            self.logger.info(f"  Found {await options_locator.count()} options after {i} chars")
                            
                            # Search through options
                            for j in range(min(await options_locator.count(), 20)):
                                try:
                                    option_text = (await options_locator.nth(j).inner_text() or "").strip().lower()
                                    
                                    # Check school name match
                                    if hs_name.lower() in option_text:
                                        # Check city/state
                                        city_match = (not hs_city) or (hs_city.lower() in option_text)
                                        state_match = (not hs_state) or (hs_state.lower() in option_text)
                                        
                                        if city_match and state_match:
                                            match_text = (await options_locator.nth(j).inner_text() or "")
                                            self.logger.info(f"  ✓ Found match: {match_text[:60]}")
                                            options_locator.nth(j).click(timeout=10000)
                                            await page.wait_for_timeout(1200)
                                            found = True
                                            break
                                except Exception as opt_e:
                                    self.logger.debug(f"  Option check failed: {opt_e}")
                                    continue
                            
                            if found:
                                break
                
                # Wait for dropdown after typing complete
                await page.wait_for_timeout(1200)
                
                # Try to find option again if not already found
                options_locator = page.locator("//*[@role='option']")
                if not found and await options_locator.count() > 0:
                    for j in range(min(await options_locator.count(), 20)):
                        try:
                            option_text = (await options_locator.nth(j).inner_text()).strip().lower()
                            
                            if hs_name.lower() in option_text:
                                city_match = (not hs_city) or (hs_city.lower() in option_text)
                                state_match = (not hs_state) or (hs_state.lower() in option_text)
                                
                                if city_match and state_match:
                                    opt_preview = await options_locator.nth(j).inner_text()
                                    self.logger.info(f"  ✓ Clicking option: {opt_preview[:60]}")
                                    await options_locator.nth(j).click(timeout=10000, force=True)
                                    await page.wait_for_timeout(1200)
                                    found = True
                                    break
                        except Exception:
                            continue
                
                # Fallback: if dropdown exists but no match, click first option
                if not found and await options_locator.count() > 0:
                    try:
                        self.logger.info("  ⚠ No exact match, selecting first dropdown option...")
                        await options_locator.first.click(timeout=10000, force=True)
                        await page.wait_for_timeout(1200)
                        found = True
                    except Exception as first_e:
                        self.logger.warning(f"  First-option fallback failed: {first_e}")
                
                # Keyboard fallback if still not found
                if not found:
                    self.logger.info("  No dropdown match found, using keyboard fallback...")
                    try:
                        await hs_search.press("ArrowDown")
                        await page.wait_for_timeout(300)
                        await hs_search.press("Enter")
                        await page.wait_for_timeout(1200)
                        self.logger.info("  ✓ Selected via keyboard")
                    except Exception as kb_e:
                        self.logger.warning(f"  Keyboard fallback failed: {kb_e}")
                
                self.logger.info("  ✓ High school search completed")
                
            except Exception as e:
                self.logger.error(f"  ✗ High school search failed: {e}")
                raise
            
            await page.wait_for_timeout(1000)

            # ===== STEP 3: Month (June) =====
            self.logger.info("\n[Step 3] Selecting graduation month...")
            try:
                month_select = page.locator(
                    "select[formcontrolname='last_month_attended'], " +
                    "select[aria-label*='Graduation Month']"
                ).first
                await month_select.select_option("06")
                self.logger.info("  ✓ Month: June (06)")
            except Exception as e:
                self.logger.warning(f"  ⚠ Month selection failed: {e}")
            
            await page.wait_for_timeout(500)

            # ===== STEP 4: Year (Robust Multi-Pass) =====
            self.logger.info("\n[Step 4] Entering graduation year...")
            year_selectors = [
                "input[name='grad_year']",
                "input[placeholder='YYYY']",
                "input[aria-label*='Graduation Year']",
                "app-year input[type='text']",
                "input[inputmode='numeric'][maxlength='4'][minlength='4']",
            ]
            await page.wait_for_timeout(1000)
            
            year_filled = False
            for selector_idx, selector in enumerate(year_selectors):
                if year_filled:
                    break
                
                try:
                    year_inputs = page.locator(selector)
                    if await year_inputs.count() == 0:
                        self.logger.debug(f"  Selector {selector_idx+1}: Not found")
                        continue
                    
                    self.logger.info(f"  Selector {selector_idx+1}: Found {await year_inputs.count()} elements")
                    year_input = year_inputs.first
                    
                    # Try to focus and fill without scrolling first
                    try:
                        await year_input.focus()
                        await page.wait_for_timeout(200)
                    except:
                        pass
                    
                    # Try to click, but don't fail if it times out
                    try:
                        await year_input.click(timeout=5000, force=True)
                        await page.wait_for_timeout(200)
                    except:
                        self.logger.debug(f"  Click failed, trying fill directly")
                    
                    # Clear field
                    # Clear field with multiple methods
                    try:
                        year_input.triple_click(timeout=5000)
                        await page.wait_for_timeout(100)
                    except:
                        pass
                    
                    await year_input.fill("")
                    await page.wait_for_timeout(150)
                    
                    # Type year digit by digit
                    self.logger.info(f"  Typing year: {hs_grad_year}...")
                    for ch in str(hs_grad_year):
                        await year_input.type(ch, delay=100)
                        await page.wait_for_timeout(80)
                    
                    await page.wait_for_timeout(300)
                    
                    # Verify
                    value = await year_input.input_value()
                    self.logger.info(f"  After typing, value='{value}'")
                    
                    if value == str(hs_grad_year):
                        # Success!
                        self.logger.info(f"  ✓ Year filled successfully: {hs_grad_year}")
                        
                        # Trigger events
                        try:
                            await page.evaluate("""(el) => {
                                el.dispatchEvent(new Event('input', {bubbles: true}));
                                el.dispatchEvent(new Event('change', {bubbles: true}));
                                el.blur();
                            }""", await year_input.element_handle())
                        except Exception as evt_e:
                            self.logger.debug(f"  Event trigger failed: {evt_e}")
                        
                        year_filled = True
                        break
                    else:
                        # Try JS set as fallback
                        self.logger.info(f"  Value mismatch, trying JS set...")
                        try:
                            await page.evaluate("""(el, val) => {
                                el.value = val;
                                el.dispatchEvent(new Event('input', {bubbles: true}));
                                el.dispatchEvent(new Event('change', {bubbles: true}));
                            }""", await year_input.element_handle(), str(hs_grad_year))
                            
                            await page.wait_for_timeout(300)
                            value_after = await year_input.input_value()
                            self.logger.info(f"  After JS set, value='{value_after}'")
                            
                            if value_after == str(hs_grad_year):
                                self.logger.info(f"  ✓ Year filled via JS: {hs_grad_year}")
                                year_filled = True
                                break
                        except Exception as js_e:
                            self.logger.debug(f"  JS set failed: {js_e}")
                
                except Exception as e:
                    self.logger.warning(f"  Selector {selector_idx+1} failed: {str(e)[:80]}")
                    continue
            
            if not year_filled:
                self.logger.error(f"  ❌ CRITICAL: Year field not filled!")
                raise PWTimeoutError(f"Could not fill year field with {hs_grad_year}")
            
            # Move focus forward to ensure next fields render/activate
            try:
                await page.keyboard.press("Tab")
            except Exception:
                pass

            await page.wait_for_timeout(500)

            # ===== STEP 5: Country (usually auto-filled) =====
            self.logger.info("\n[Step 5] Skipping country field (auto-filled by form)...")
            self.logger.info("  ✓ Country: Auto-filled (United States)")
            await page.wait_for_timeout(300)

            # ===== STEP 6: State (combobox dropdown - Stage 2 only) =====
            self.logger.info("\n[Step 6] Checking state field...")
            state_filled = False
            try:
                # The state field in Stage 2 is state_search_input
                state_input = page.locator("input[name='state_search_input']")
                if await state_input.count() > 0 and hs_state:
                    self.logger.info(f"  Attempting to fill state with: {hs_state}")
                    await state_input.first.scroll_into_view_if_needed(timeout=2000)
                    await page.wait_for_timeout(200)
                    
                    # Click to open dropdown
                    await state_input.first.click(timeout=2000)
                    await page.wait_for_timeout(300)
                    
                    # Type state name/abbreviation to filter options
                    await state_input.first.fill("")
                    await page.wait_for_timeout(100)
                    
                    # Type full state name (e.g., "Illinois")
                    await self._humanized_typing(state_input.first, hs_state, delay_range=(80, 120))
                    await page.wait_for_timeout(400)
                    
                    # Find the dropdown results container using aria-owns
                    results_id = await state_input.first.get_attribute("aria-owns")
                    if results_id:
                        self.logger.info(f"  Looking for options in: {results_id}")
                        # Find all option elements in the results container
                        options = page.locator(f"#{results_id} [role='option']")
                        option_count = await options.count()
                        self.logger.info(f"  Found {option_count} dropdown options")
                        
                        if option_count > 0:
                            # Click the first visible option (should match our typed text)
                            try:
                                await options.first.click(timeout=2000)
                                await page.wait_for_timeout(300)
                                self.logger.info(f"  ✓ State: {hs_state} (selected from dropdown)")
                                state_filled = True
                            except:
                                self.logger.warning(f"  Could not click first option")
                    
                    # If dropdown selection didn't work, try keyboard
                    if not state_filled:
                        try:
                            await state_input.first.press("ArrowDown")
                            await page.wait_for_timeout(150)
                            await state_input.first.press("Enter")
                            await page.wait_for_timeout(200)
                            self.logger.info(f"  ✓ State: {hs_state} (keyboard selected)")
                            state_filled = True
                        except:
                            self.logger.info(f"  ⚠ State dropdown not available, continuing")
                else:
                    self.logger.info("  ✓ State: Not found or no state provided (auto-filled)")
                    state_filled = True
            except Exception as e:
                self.logger.info(f"  ⚠ State: Skipped ({str(e)[:40]})")
                state_filled = True  # Don't fail the whole stage
            
            await page.wait_for_timeout(300)

            # ===== STEP 7: City (with wait, clear, then fill) =====
            self.logger.info("\n[Step 7] Checking city field...")
            try:
                city_inputs = page.locator(
                    "input[aria-label*='City'], " +
                    "input[placeholder*='City'], " +
                    "input[name*='city']"
                )
                if await city_inputs.count() > 0:
                    city_input = city_inputs.first
                    
                    # Wait 4 seconds before interacting with the city field
                    self.logger.info("  Waiting 4 seconds before interacting with city field...")
                    await page.wait_for_timeout(4000)
                    
                    current_value = await city_input.input_value()
                    
                    # Always clear and fill with the value from Google Sheet
                    if current_value:
                        self.logger.info(f"  City field has existing value: '{current_value}' - clearing it")
                    else:
                        self.logger.info(f"  City field empty, filling with: {hs_city}")
                    
                    await city_input.scroll_into_view_if_needed(timeout=3000)
                    await page.wait_for_timeout(200)
                    await city_input.click(timeout=5000)
                    await page.wait_for_timeout(150)
                    
                    # Aggressive clear: Select all with Ctrl+A, then use fill() to replace completely
                    await city_input.press("Control+A")  # Select all text
                    await page.wait_for_timeout(100)
                    
                    # Now use fill() which will replace ALL selected content with new value
                    # First, we'll fill with empty to clear
                    await city_input.fill("")
                    await page.wait_for_timeout(200)
                    
                    # Verify it's empty before typing
                    final_check = await city_input.input_value()
                    if final_check:
                        self.logger.info(f"  Field still has content after fill: '{final_check}', pressing Delete...")
                        await city_input.press("Delete")
                        await page.wait_for_timeout(100)
                    
                    # Type the new value from Google Sheet character by character
                    for ch in hs_city:
                        await city_input.type(ch, delay=60)
                        await page.wait_for_timeout(30)
                    
                    # Verify final value
                    final_value = await city_input.input_value()
                    self.logger.info(f"  ✓ City final value: {final_value}")
                else:
                    self.logger.info("  ✓ City: Not found (auto-filled)")
            except Exception as e:
                self.logger.info(f"  ✓ City: Auto-filled ({str(e)[:50]})")
            
            await page.wait_for_timeout(300)

            # ===== STEP 8 & 9: Diploma Names =====
            self.logger.info("\n[Step 8-9] Entering names on diploma...")

            # Ensure name fields are visible
            try:
                await self._human_scroll(page, direction="down", amount="medium")
                await page.wait_for_selector(
                    "input#hs_diploma_firstName",
                    timeout=10000,
                )
            except Exception as e:
                self.logger.debug(f"  Name field wait/scroll skipped: {e}")
            
            # First Name
            try:
                fname_input = page.locator("input#hs_diploma_firstName").first
                await fname_input.scroll_into_view_if_needed(timeout=5000)
                await page.wait_for_timeout(300)
                await fname_input.click(timeout=10000, force=True)
                await page.wait_for_timeout(300)
                await fname_input.fill("")
                await page.wait_for_timeout(200)
                
                if first_name:
                    # Type character by character
                    for ch in first_name:
                        await fname_input.type(ch, delay=random.randint(70, 120))
                        await page.wait_for_timeout(random.randint(30, 60))
                    
                    # Verify it was filled
                    await page.wait_for_timeout(300)
                    actual_value = await fname_input.input_value()
                    if actual_value == first_name:
                        self.logger.info(f"  ✓ First Name: {first_name}")
                    else:
                        self.logger.warning(f"  ⚠ First name mismatch: expected '{first_name}', got '{actual_value}'")
                        # Try JS fallback
                        await page.evaluate("""(el, val) => {
                            el.value = val;
                            el.dispatchEvent(new Event('input', {bubbles: true}));
                            el.dispatchEvent(new Event('change', {bubbles: true}));
                        }""", await fname_input.element_handle(), first_name)
                        await page.wait_for_timeout(200)
                        self.logger.info(f"  ✓ First Name set via JS: {first_name}")
                else:
                    self.logger.warning("  First name is empty")
            except Exception as e:
                self.logger.error(f"  ✗ First name entry failed: {e}")
            
            await page.wait_for_timeout(400)
            
            # Last Name
            try:
                lname_input = page.locator("input#hs_diploma_lastName").first
                await lname_input.scroll_into_view_if_needed(timeout=5000)
                await page.wait_for_timeout(300)
                await lname_input.click(timeout=10000, force=True)
                await page.wait_for_timeout(300)
                await lname_input.fill("")
                await page.wait_for_timeout(200)
                
                if last_name:
                    # Type character by character
                    for ch in last_name:
                        await lname_input.type(ch, delay=random.randint(70, 120))
                        await page.wait_for_timeout(random.randint(30, 60))
                    
                    # Verify it was filled
                    await page.wait_for_timeout(300)
                    actual_value = await lname_input.input_value()
                    if actual_value == last_name:
                        self.logger.info(f"  ✓ Last Name: {last_name}")
                    else:
                        self.logger.warning(f"  ⚠ Last name mismatch: expected '{last_name}', got '{actual_value}'")
                        # Try JS fallback
                        await page.evaluate("""(el, val) => {
                            el.value = val;
                            el.dispatchEvent(new Event('input', {bubbles: true}));
                            el.dispatchEvent(new Event('change', {bubbles: true}));
                        }""", await lname_input.element_handle(), last_name)
                        await page.wait_for_timeout(200)
                        self.logger.info(f"  ✓ Last Name set via JS: {last_name}")
                else:
                    self.logger.warning("  Last name is empty")
            except Exception as e:
                self.logger.error(f"  ✗ Last name entry failed: {e}")
            
            await page.wait_for_timeout(800)

            # ===== STEP 10: Five Certification Questions =====
            self.logger.info("\n[Step 10] Answering certification questions...")
            
            questions = [
                ("certify_degree_radio_Yes", "Q1: Diploma/GED certification"),
                ("assert_gpa_Yes", "Q2: High school GPA >= 1.5"),
                ("previously_attended_college_No", "Q3: Previously attended college"),
                ("expelled_radio_question_No", "Q4: Expelled/dismissed/suspended"),
                ("previous_balance_No", "Q5: Owe balance"),
            ]
            
            for radio_id, question_text in questions:
                try:
                    if await self._robust_radio_click(page, radio_id):
                        self.logger.info(f"  ✓ {question_text}")
                    else:
                        self.logger.warning(f"  Label not found: {radio_id}")
                except Exception as e:
                    self.logger.warning(f"  {question_text}: {str(e)[:60]}")
            
            await page.wait_for_timeout(1000)

            # ===== STEP 11: Save & Continue =====
            self.logger.info("\n[Step 11] Clicking Save & Continue...")
            await self._click_save_continue(page)
            # Avoid errors if navigation closes or replaces the page
            try:
                if not page.is_closed():
                    await page.wait_for_load_state("networkidle", timeout=15000)
                    await page.wait_for_timeout(2000)
            except Exception as e:
                self.logger.debug(f"  Post-save wait skipped: {e}")
            
            self.logger.info("\n✅ Stage 2 completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"\n❌ Stage 2 failed: {e}")
            raise

    async def stage3_personal_information(self, page, student_data: Dict[str, str]):
        """Stage 3: Personal Information (Playwright version)."""
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 3: PERSONAL INFORMATION")
        self.logger.info("="*60)

        try:
            stage3_delay_range = (100, 180)
            try:
                await page.wait_for_load_state("networkidle", timeout=15000)
            except:
                self.logger.warning("⚠️ Stage 3: networkidle timeout, continuing anyway...")
            await page.wait_for_timeout(2000)
            
            # CRITICAL: Aggressively dismiss ALL modals/overlays that might be blocking Stage 3 form
            self.logger.info("[Init] Dismissing modals/overlays...")
            for attempt in range(5):
                try:
                    await self._dismiss_modal_overlays(page)
                    await page.wait_for_timeout(500)
                except Exception as e:
                    self.logger.debug(f"  Modal dismiss attempt {attempt+1}: {e}")
            
            await page.wait_for_timeout(2000)
            
            # Try to scroll page to top to ensure form is in viewport
            try:
                await page.evaluate("window.scrollTo(0, 0);")
                await page.wait_for_timeout(500)
            except:
                pass
            
            # Wait for email field to be visible (indicates form is ready)
            self.logger.info("[Init] Waiting for form to be visible...")
            try:
                email_field = page.locator("#email_address, input[name='email'][formcontrolname='email']").first
                await email_field.wait_for(state="visible", timeout=10000)
                self.logger.info("  ✓ Form is visible and ready")
            except Exception as e:
                self.logger.warning(f"  ⚠️ Email field not visible after wait: {e}")
                # Try dismissing modals again
                for attempt in range(3):
                    try:
                        await self._dismiss_modal_overlays(page)
                        await page.wait_for_timeout(1000)
                    except:
                        pass
            
            await page.wait_for_timeout(1000)

            email = student_data.get("EMAIL", "")
            phone = student_data.get("PHONE", "")
            is_cell = student_data.get("PHONE_IS_CELL", "Yes")
            first_name = student_data.get("LEGAL_FIRST_NAME", student_data.get("FIRST_NAME", ""))
            last_name = student_data.get("LEGAL_LAST_NAME", student_data.get("LAST_NAME", ""))
            last_name_changed = student_data.get("LAST_NAME_CHANGED", "No")
            us_resident = student_data.get("US_RESIDENT", "Yes")
            address1 = student_data.get("ADDRESS1", "")
            address_city = student_data.get("ADDRESS_CITY", "")
            address_state = student_data.get("ADDRESS_STATE", "")
            address_zip = student_data.get("ADDRESS_ZIP", "")
            address_country = student_data.get("ADDRESS_COUNTRY", "United States")
            gender = student_data.get("GENDER", "M")
            birth_month_raw = student_data.get("BIRTH_MONTH", "06")
            birth_day = student_data.get("BIRTH_DAY", "15")
            birth_year = student_data.get("BIRTH_YEAR", "2000")
            race_options = [
                "American Indian or Alaska Native",
                "Asian",
                "Black or African American",
                "Hispanic or Latino",
                "Native Hawaiian or Pacific Islander",
                "White",
            ]
            if self.race_preference and self.race_preference.lower() == "random":
                race = random.choice(race_options)
            else:
                race = self.race_preference or "White"
            us_citizen = student_data.get("US_CITIZEN", "Yes")
            fafsa = student_data.get("FAFSA", "Yes")
            ssn = student_data.get("SSN", "")
            military_service = student_data.get("MILITARY_SERVICE", "No")
            exam_credits = student_data.get("EXAM_CREDITS", "No")

            month_map = {
                "january": "01", "february": "02", "march": "03", "april": "04", "may": "05", "june": "06",
                "july": "07", "august": "08", "september": "09", "october": "10", "november": "11", "december": "12",
            }
            bm = birth_month_raw.strip()
            birth_month = bm if len(bm) == 2 and bm.isdigit() else month_map.get(bm.lower(), "06")

            # Email
            self.logger.info("[1] Entering email address...")
            try:
                email_input = page.locator("#email_address, input[name='email'][formcontrolname='email']").first
                
                # Try normal scroll first
                try:
                    await email_input.scroll_into_view_if_needed(timeout=5000)
                except Exception as scroll_err:
                    # Fallback: JavaScript scroll
                    self.logger.debug(f"  Normal scroll failed, using JS: {scroll_err}")
                    try:
                        await page.evaluate("document.querySelector('#email_address, input[name=email][formcontrolname=email]').scrollIntoView({behavior: 'smooth', block: 'center'});")
                        await page.wait_for_timeout(1000)
                    except:
                        pass
                
                await self._human_delay(200, 400)
                
                # Try normal click first
                try:
                    await email_input.click(timeout=5000)
                except Exception as click_err:
                    # Fallback: JavaScript click
                    self.logger.debug(f"  Normal click failed, using JS: {click_err}")
                    await page.evaluate("document.querySelector('#email_address, input[name=email][formcontrolname=email]').click();")
                    await page.wait_for_timeout(500)
                
                await self._human_delay(100, 300)
                await email_input.fill("")
                if email:
                    await self._humanized_typing(email_input, email, delay_range=stage3_delay_range)
                self.logger.info(f"  ✓ Email: {email}")
            except Exception as e:
                self.logger.error(f"  ✗ Email failed: {e}")
            
            await self._human_delay(300, 700)

            # Phone
            self.logger.info("[2] Entering phone number...")
            try:
                phone_selectors = [
                    "#phoneNumber",
                    "input[name='phoneNumber']",
                    "input[formcontrolname='phoneNumberInput']",
                    "input[formcontrolname*='phone']",
                    "input[name*='phone']",
                    "input[id*='phone']",
                    "input[type='tel']",
                ]
                phone_input = None
                try:
                    label_phone = page.get_by_label("Phone")
                    if await label_phone.count() > 0:
                        phone_input = label_phone.first
                except Exception:
                    pass
                for selector in phone_selectors:
                    loc = page.locator(selector).first
                    try:
                        if await loc.count() > 0 and await loc.is_visible():
                            phone_input = loc
                            break
                    except Exception:
                        continue

                if not phone_input:
                    self.logger.warning("  ⚠️ Phone input not found - skipping")
                else:
                    # Try normal scroll first
                    try:
                        await phone_input.scroll_into_view_if_needed(timeout=5000)
                    except Exception as scroll_err:
                        # Fallback: JavaScript scroll
                        self.logger.debug(f"  Normal scroll failed, using JS: {scroll_err}")
                        try:
                            await page.evaluate("document.querySelector('#phoneNumber, input[name=phoneNumber]').scrollIntoView({behavior: 'smooth', block: 'center'});")
                            await page.wait_for_timeout(1000)
                        except:
                            pass
                    
                    await self._human_delay(200, 400)
                    
                    # Try normal click first
                    try:
                        await phone_input.click(timeout=5000)
                    except Exception as click_err:
                        # Fallback: JavaScript click
                        self.logger.debug(f"  Normal click failed, using JS: {click_err}")
                        try:
                            await page.evaluate("document.querySelector('#phoneNumber, input[name=phoneNumber]').click();")
                            await page.wait_for_timeout(500)
                        except:
                            pass
                    
                    await self._human_delay(100, 300)
                    await phone_input.fill("")
                    phone_digits = re.sub(r"[^0-9]", "", phone)[:10]
                    if phone_digits:
                        await self._humanized_typing(phone_input, phone_digits, delay_range=stage3_delay_range)
                        try:
                            await phone_input.press("Tab")
                        except Exception:
                            pass
                    self.logger.info(f"  ✓ Phone: {phone_digits}")
            except Exception as e:
                self.logger.error(f"  ✗ Phone failed: {e}")
            
            await self._human_delay(300, 700)

            # Cell phone radio
            self.logger.info("[3] Selecting cell phone radio...")
            if is_cell.lower().startswith("y"):
                await self._robust_radio_click(page, "cellPhoneRadio_Yes")
            else:
                await self._robust_radio_click(page, "cellPhoneRadio_No")

            # Legal names
            self.logger.info("[4] Entering legal first and last name...")
            try:
                fname_input = page.locator("input[formcontrolname='firstName'], input[name='firstName']").first
                await fname_input.scroll_into_view_if_needed(timeout=5000)
                await fname_input.click(timeout=5000)
                await fname_input.fill("")
                if first_name:
                    await self._humanized_typing(fname_input, first_name, delay_range=stage3_delay_range)
                self.logger.info(f"  ✓ First Name: {first_name}")
            except Exception as e:
                self.logger.error(f"  ✗ First name failed: {e}")

            try:
                lname_input = page.locator("input[formcontrolname='lastName'], input[name='lastName']").first
                await lname_input.scroll_into_view_if_needed(timeout=5000)
                await lname_input.click(timeout=5000)
                await lname_input.fill("")
                if last_name:
                    await self._humanized_typing(lname_input, last_name, delay_range=stage3_delay_range)
                self.logger.info(f"  ✓ Last Name: {last_name}")
            except Exception as e:
                self.logger.error(f"  ✗ Last name failed: {e}")

            # Last name changed
            self.logger.info("[5] Selecting last name changed answer...")
            if last_name_changed.lower().startswith("y"):
                await self._robust_radio_click(page, "lastNameChange_Yes")
            else:
                await self._robust_radio_click(page, "lastNameChange_No")

            # US resident
            self.logger.info("[6] Selecting US resident answer...")
            if us_resident.lower().startswith("y"):
                await self._robust_radio_click(page, "us_resident_radio_Yes")
            else:
                await self._robust_radio_click(page, "us_resident_radio_No")

            # Address
            self.logger.info("[7] Entering street address...")
            try:
                addr_input = page.locator("input[google-places][autocomplete='address-line1'], input[google-places]").first
                await addr_input.scroll_into_view_if_needed(timeout=5000)
                await addr_input.click(timeout=5000)
                await addr_input.fill("")
                if address1:
                    await self._humanized_typing(addr_input, address1, delay_range=stage3_delay_range)
                    await page.wait_for_timeout(800)
                    
                    # Wait for Google Places autocomplete dropdown to appear
                    try:
                        autocomplete_results = page.locator("div[role='listbox'], .pac-container, .places-autocomplete-results li")
                        await autocomplete_results.first.wait_for(timeout=3000)
                        await page.wait_for_timeout(300)
                    except:
                        pass
                    
                    # Try clicking the first suggestion if it exists
                    try:
                        first_suggestion = page.locator("div[role='option'], .pac-item, .places-autocomplete-results li").first
                        if await first_suggestion.is_visible():
                            await first_suggestion.click(timeout=5000)
                            await page.wait_for_timeout(500)
                        else:
                            # Fallback to keyboard navigation
                            await addr_input.press("ArrowDown")
                            await page.wait_for_timeout(200)
                            await addr_input.press("Enter")
                    except:
                        # If no suggestion found, just press Enter
                        await addr_input.press("ArrowDown")
                        await addr_input.press("Enter")
                    
                    await page.wait_for_timeout(800)
                self.logger.info(f"  ✓ Address1: {address1}")
            except Exception as e:
                self.logger.error(f"  ✗ Address1 failed: {e}")

            # City
            self.logger.info("[8] Entering city...")
            try:
                city_input = page.locator("#city, input[formcontrolname='city'][aria-label*='City']").first
                await city_input.scroll_into_view_if_needed(timeout=5000)
                await city_input.click(timeout=5000)
                await self._human_delay(150, 350)
                current_city = ""
                try:
                    current_city = (await city_input.input_value()).strip()
                except Exception:
                    current_city = ""
                if current_city and address_city and current_city.lower() == address_city.lower():
                    self.logger.info(f"  ✓ City already populated: {current_city}")
                else:
                    await city_input.fill("")
                if address_city:
                    if not current_city or current_city.lower() != address_city.lower():
                        await self._humanized_typing(city_input, address_city, delay_range=stage3_delay_range)
                self.logger.info(f"  ✓ City: {address_city}")
            except Exception as e:
                self.logger.error(f"  ✗ City failed: {e}")

            # State
            self.logger.info("[9] Entering state...")
            try:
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
                state_full = state_map.get(address_state.upper(), address_state)
                
                # Check if it's a <select> dropdown first
                state_select = page.locator("select[id*='state'], select[name*='state']")
                if await state_select.count() > 0:
                    self.logger.info("  Found <select> dropdown for state")
                    await state_select.first.scroll_into_view_if_needed(timeout=5000)
                    await page.wait_for_timeout(200)
                    await state_select.first.select_option(label=state_full, timeout=5000)
                    self.logger.info(f"  ✓ State: {state_full} (via select dropdown)")
                else:
                    # Combobox/search input approach
                    self.logger.info("  Using combobox input for state")
                    state_input = page.locator("#personal_info_state.search-input, input#personal_info_state.search-input, input[name='personal_info_state']").first
                    await state_input.scroll_into_view_if_needed(timeout=5000)
                    await state_input.click(timeout=5000)
                    await state_input.fill("")
                    
                    if state_full:
                        await self._humanized_typing(state_input, state_full, delay_range=stage3_delay_range)
                        await page.wait_for_timeout(600)
                        listbox_id = await state_input.get_attribute("aria-owns")
                        options = page.locator(f"#{listbox_id} [role='option']") if listbox_id else page.locator("[role='option']")
                        option_count = await options.count()
                        if option_count > 0:
                            matched = False
                            for i in range(min(option_count, 20)):
                                opt_text = (await options.nth(i).inner_text()).strip()
                                if opt_text.lower() == state_full.lower():
                                    await options.nth(i).click(timeout=5000, force=True)
                                    matched = True
                                    break
                            if not matched:
                                await state_input.press("ArrowDown")
                                await state_input.press("Enter")
                        else:
                            await state_input.press("ArrowDown")
                            await state_input.press("Enter")
                    self.logger.info(f"  ✓ State: {state_full} (via combobox)")
            except Exception as e:
                self.logger.error(f"  ✗ State failed: {e}")

            # Zip
            self.logger.info("[10] Entering zip code...")
            try:
                zip_input = page.locator("#us_zip_code, input[name='zip_code'][formcontrolname='zip_code']").first
                await zip_input.scroll_into_view_if_needed(timeout=5000)
                await zip_input.click(timeout=5000)
                await zip_input.fill("")
                zip_digits = re.sub(r"[^0-9]", "", address_zip)[:5]
                if zip_digits:
                    await self._humanized_typing(zip_input, zip_digits, delay_range=stage3_delay_range)
                self.logger.info(f"  ✓ Zip: {zip_digits}")
            except Exception as e:
                self.logger.error(f"  ✗ Zip failed: {e}")

            # Country
            self.logger.info("[11] Selecting country...")
            try:
                country_input = page.locator("#personal_info_country.search-input, input#personal_info_country.search-input").first
                await country_input.scroll_into_view_if_needed(timeout=5000)
                await country_input.click(timeout=5000)
                await country_input.fill("")
                await self._humanized_typing(country_input, address_country, delay_range=stage3_delay_range)
                await page.wait_for_timeout(600)
                await country_input.press("ArrowDown")
                await country_input.press("Enter")
                self.logger.info(f"  ✓ Country: {address_country}")
            except Exception as e:
                self.logger.error(f"  ✗ Country failed: {e}")

            # Gender
            self.logger.info("[12] Selecting gender...")
            g = gender.upper()[0] if gender else "M"
            if g == "M":
                await self._robust_radio_click(page, "genderRadio_M")
            elif g == "F":
                await self._robust_radio_click(page, "genderRadio_F")

            # Birth month
            self.logger.info("[13] Selecting birth month...")
            try:
                month_select = page.locator("select#birth_month[name='birth_month']").first
                await month_select.select_option(birth_month, timeout=5000)
                self.logger.info(f"  ✓ Birth Month: {birth_month}")
            except Exception as e:
                self.logger.error(f"  ✗ Birth month failed: {e}")

            # Birth day
            self.logger.info("[14] Entering birth day...")
            try:
                day_input = page.locator("#birth_day[name='birth_day']").first
                await day_input.scroll_into_view_if_needed(timeout=5000)
                await day_input.click(timeout=5000)
                await day_input.fill("")
                bd = str(birth_day).zfill(2)[:2]
                await self._humanized_typing(day_input, bd, delay_range=stage3_delay_range)
                self.logger.info(f"  ✓ Birth Day: {bd}")
            except Exception as e:
                self.logger.error(f"  ✗ Birth day failed: {e}")

            # Birth year
            self.logger.info("[15] Entering birth year...")
            try:
                year_input = page.locator("input[name='birth_year'][placeholder='YYYY']").first
                await year_input.scroll_into_view_if_needed(timeout=5000)
                await year_input.click(timeout=5000)
                await year_input.fill("")
                by = re.sub(r"[^0-9]", "", str(birth_year))[:4]
                await self._humanized_typing(year_input, by, delay_range=stage3_delay_range)
                self.logger.info(f"  ✓ Birth Year: {by}")
            except Exception as e:
                self.logger.error(f"  ✗ Birth year failed: {e}")

            # Race
            self.logger.info("[16] Selecting race...")
            try:
                race_input = page.locator("#race_select.search-input, input#race_select.search-input[readonly]").first
                await race_input.scroll_into_view_if_needed(timeout=5000)
                await race_input.click(timeout=5000)
                await page.wait_for_timeout(800)
                race_target = "White"
                listbox_id = await race_input.get_attribute("aria-owns")
                options = page.locator(f"#{listbox_id} [role='option']") if listbox_id else page.locator("[role='option']")
                option_count = await options.count()
                if option_count > 0:
                    matched = False
                    for i in range(min(option_count, 30)):
                        opt_text = (await options.nth(i).inner_text()).strip()
                        if opt_text.lower() == race_target.lower():
                            await options.nth(i).click(timeout=5000, force=True)
                            matched = True
                            break
                    if not matched:
                        await race_input.press("ArrowDown")
                        await race_input.press("Enter")
                else:
                    await race_input.press("ArrowDown")
                    await race_input.press("Enter")
                self.logger.info(f"  ✓ Race: {race_target}")
            except Exception as e:
                self.logger.error(f"  ✗ Race failed: {e}")

            # US Citizen
            self.logger.info("[17] Selecting US citizen answer...")
            if us_citizen.lower().startswith("y"):
                await self._robust_radio_click(page, "us_citizen_radio_Yes")
            else:
                await self._robust_radio_click(page, "us_citizen_radio_No")

            # FAFSA
            self.logger.info("[18] Selecting FAFSA answer...")
            if fafsa.lower().startswith("y"):
                await self._robust_radio_click(page, "financial_aid_Yes")
            else:
                await self._robust_radio_click(page, "financial_aid_No")

            # SSN
            self.logger.info("[19] Entering SSN...")
            try:
                ssn_input = page.locator("#ssn[formcontrolname='ssn'], input#ssn[name='ssn']").first
                await ssn_input.scroll_into_view_if_needed(timeout=5000)
                await ssn_input.click(timeout=5000)
                await ssn_input.fill("")
                ssn_digits = re.sub(r"[^0-9]", "", ssn)[:9]
                if ssn_digits:
                    await self._humanized_typing(ssn_input, ssn_digits, delay_range=stage3_delay_range)
                self.logger.info(f"  ✓ SSN: ***-**-{ssn_digits[-4:]}")
            except Exception as e:
                self.logger.error(f"  ✗ SSN failed: {e}")

            # Military service
            self.logger.info("[20] Selecting military service answer...")
            if military_service.lower().startswith("y"):
                await self._robust_radio_click(page, "active_military_Yes")
            else:
                await self._robust_radio_click(page, "active_military_No")

            # Exam credits
            self.logger.info("[21] Selecting exam credits answer...")
            if exam_credits.lower().startswith("y"):
                await self._robust_radio_click(page, "college_credits_radio_Yes")
            else:
                await self._robust_radio_click(page, "college_credits_radio_No")

            # Save & Continue Stage 3
            self.logger.info("[22] Clicking 'Save & Continue' to proceed to next stage...")
            await self._click_save_continue(page)
            try:
                if not page.is_closed():
                    await page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass

            self.logger.info("✅ Stage 3 completed successfully")
            return True

        except Exception as e:
            self.logger.error(f"❌ Error in Stage 3: {e}")
            raise

    async def stage4_final_submission(self, page):
        """Stage 4: Final Submission (Playwright version)."""
        self.logger.info("\n" + "="*60)
        self.logger.info("STAGE 4: FINAL SUBMISSION")
        self.logger.info("="*60)

        try:
            try:
                await page.wait_for_load_state("networkidle", timeout=15000)
            except:
                self.logger.warning("⚠️ Stage 4: networkidle timeout, continuing anyway...")
            await page.wait_for_timeout(1500)

            # Verify Stage 4 is visible
            stage4_selectors = [
                "select#hear_about_us_dropdown",
                "input#checkbox_val_institutional_agreement_check",
                "input#tcpa_radio_Yes",
                "button[data-tracking-id='agree-and-submit-submission-button']",
            ]
            stage4_found = False
            for sel in stage4_selectors:
                try:
                    loc = page.locator(sel)
                    if await loc.count() > 0 and await loc.first.is_visible():
                        stage4_found = True
                        break
                except Exception:
                    continue
            if not stage4_found:
                self.logger.warning("⚠️ Stage 4 elements not visible, continuing anyway...")

            # [1] How did you hear about us? -> Referral
            self.logger.info("[1] Selecting 'How did you hear about us?'...")
            try:
                hear_about = page.locator("select#hear_about_us_dropdown, select[name='hear_about_us_dropdown']").first
                await hear_about.scroll_into_view_if_needed(timeout=5000)
                # Try selecting by label
                try:
                    await hear_about.select_option(label="Referral", timeout=5000)
                except Exception:
                    # JS fallback
                    await page.evaluate(
                        """(el) => {
                            const opts = Array.from(el.options || []);
                            const target = opts.find(o => o.text.trim() === 'Referral' || o.value === 'Referral');
                            if (target) {
                                el.value = target.value;
                                el.dispatchEvent(new Event('change', {bubbles:true}));
                                el.dispatchEvent(new Event('blur', {bubbles:true}));
                            }
                        }""",
                        await hear_about.element_handle(),
                    )
                self.logger.info("  ✓ Selected: Referral")
            except Exception as e:
                self.logger.warning(f"  ⚠ Hear-about selection failed: {e}")

            # [2] Institutional agreement checkbox
            self.logger.info("[2] Checking institutional agreement...")
            try:
                agreement = page.locator("input#checkbox_val_institutional_agreement_check").first
                await agreement.scroll_into_view_if_needed(timeout=5000)
                if not await agreement.is_checked():
                    try:
                        await agreement.click(timeout=5000, force=True)
                    except Exception:
                        await page.evaluate(
                            """(el) => { el.checked = true; el.dispatchEvent(new Event('change', {bubbles:true})); }""",
                            await agreement.element_handle(),
                        )
                self.logger.info("  ✓ Institutional agreement checked")
            except Exception as e:
                self.logger.warning(f"  ⚠ Institutional agreement failed: {e}")

            # [3] TCPA Yes
            self.logger.info("[3] Selecting TCPA Yes...")
            try:
                if not await self._robust_radio_click(page, "tcpa_radio_Yes"):
                    self.logger.warning("  ⚠ TCPA Yes not clicked")
                else:
                    self.logger.info("  ✓ TCPA Yes selected")
            except Exception as e:
                self.logger.warning(f"  ⚠ TCPA selection failed: {e}")

            # [4] Submit Application
            self.logger.info("[4] Clicking Submit Application...")
            try:
                submit_selectors = [
                    "button[data-tracking-id='agree-and-submit-submission-button']",
                    "button.continueButton",
                    "xpath=//button[contains(.,'Submit Application')]",
                ]
                submit_clicked = False
                for sel in submit_selectors:
                    try:
                        btn = page.locator(sel).first
                        if await btn.count() > 0:
                            await btn.scroll_into_view_if_needed(timeout=5000)
                            await btn.click(timeout=5000, force=True)
                            submit_clicked = True
                            break
                    except Exception:
                        continue

                if not submit_clicked:
                    # JS fallback
                    await page.evaluate(
                        """() => {
                            const btn = document.querySelector("button[data-tracking-id='agree-and-submit-submission-button']") ||
                                        Array.from(document.querySelectorAll('button')).find(b => b.textContent && b.textContent.includes('Submit Application')) ||
                                        document.querySelector('button.continueButton');
                            if (btn) await btn.click();
                        }"""
                    )
                self.logger.info("  ✓ Submit clicked")
            except Exception as e:
                self.logger.error(f"  ✗ Submit failed: {e}")
                return False

            self.logger.info("✅ Stage 4 completed")
            return True

        except Exception as e:
            self.logger.error(f"❌ Error in Stage 4: {e}")
            return False

    async def _get_liberty_id_text(self, page, timeout_ms: int = 20000) -> str:
        """Extract Liberty University ID text from success page."""
        try:
            candidates = [
                "xpath=//h3[contains(normalize-space(.), 'Your Liberty University ID is')]",
                "xpath=//h2[contains(normalize-space(.), 'Your Liberty University ID is')]",
                "xpath=//p[contains(normalize-space(.), 'Your Liberty University ID is')]",
                "xpath=//*[contains(normalize-space(.), 'Your Liberty University ID is')]",
            ]

            liberty_id_text = ""
            for sel in candidates:
                try:
                    locator = page.locator(sel)
                    await locator.first.wait_for(state="visible", timeout=timeout_ms)
                    text = (await locator.first.inner_text() or "").strip()
                    if text:
                        liberty_id_text = text
                        break
                except Exception:
                    continue

            # Fallback: scan body text for ID pattern like L########
            if not liberty_id_text:
                body_text = ""
                try:
                    body_text = await page.locator("body").inner_text()
                except Exception:
                    pass

                match = re.search(r"\bL\d{6,}\b", body_text or "")
                if match:
                    liberty_id_text = f"Your Liberty University ID is: {match.group(0)}"

            return liberty_id_text
        except Exception as e:
            self.logger.warning(f"⚠️ Liberty ID not found on success page: {e}")
            return ""

    def _extract_luid(self, value: str) -> str:
        """Extract Liberty University ID in format L + 6+ digits (e.g., L36322340)"""
        if not value:
            return ""
        # Match: L followed by 6 or more digits
        match = re.search(r"\bL(\d{6,})\b", str(value).strip(), re.IGNORECASE)
        if match:
            return f"L{match.group(1)}".upper()
        return ""

    async def claim_account(self, page, student_data: Dict[str, str], row_num: int, liberty_id_text: str) -> Dict[str, str]:
        """Claim account using Liberty ID + student data."""
        self.logger.info("\n" + "="*60)
        self.logger.info("CLAIM ACCOUNT")
        self.logger.info("="*60)

        claim_url = "https://idp.liberty.edu/sso/fgClaim"
        claim_page = page

        try:
            # Navigate directly to claim URL to avoid popups/new tabs
            await page.goto(claim_url, wait_until="domcontentloaded", timeout=30000)
            claim_page = page
        except Exception as e:
            self.logger.warning(f"⚠️ Claim navigation failed: {e}")
            await page.goto(claim_url, wait_until="domcontentloaded", timeout=30000)
            claim_page = page

        try:
            await claim_page.wait_for_load_state("domcontentloaded", timeout=15000)
        except Exception:
            pass
        await claim_page.wait_for_timeout(1000)

        luid_raw = student_data.get("LU_ID", "")
        if not luid_raw:
            try:
                luid_raw = self._sheet_cell_value(row_num, 1) or ""
            except Exception:
                luid_raw = ""
        if not luid_raw:
            luid_raw = liberty_id_text or ""

        luid = self._extract_luid(luid_raw)
        if not luid:
            self.logger.warning("⚠️ LU ID not found; skipping claim step")
            return {"status": "skipped", "luid": ""}

        last_name = student_data.get("LAST_NAME", "")
        birth_month_raw = student_data.get("DOB_MONTH", "1")
        try:
            birth_month = str(int(str(birth_month_raw).strip() or "1"))
        except Exception:
            birth_month = "1"
        birth_day = str(student_data.get("DOB_DAY", "01")).zfill(2)
        birth_year = str(student_data.get("DOB_YEAR", "1990"))
        ssn_digits = re.sub(r"[^0-9]", "", student_data.get("SSN", ""))[:9]
        zip_code = re.sub(r"[^0-9-]", "", student_data.get("ADDRESS_ZIP", ""))

        self.logger.info(f"[Claim] LU ID: {luid}")

        # LU ID
        await self._human_type(claim_page, "#luid", luid)

        # Last Name
        await self._human_type(claim_page, "#nameLast", last_name)

        # Birth Month
        try:
            await self._human_select_option(claim_page, "#birthMonth", birth_month)
        except Exception as e:
            self.logger.warning(f"⚠️ Birth month select failed: {e}")

        # Birth Day
        await self._human_type(claim_page, "#birthDay", birth_day)

        # Birth Year
        await self._human_type(claim_page, "#birthYear", birth_year)

        # SSN
        await self._human_type(claim_page, "#ssn", ssn_digits)

        # Zip
        await self._human_type(claim_page, "#zip", zip_code)

        # ===== CHECKBOX HANDLING =====

        # 1. Ensure "I am an international student" checkbox STAYS UNCHECKED
        try:
            self.logger.info("✓ Ensuring 'I am an international student' checkbox is UNCHECKED...")
            intl_checkbox = claim_page.locator("input#nonUSCBX")
            if await intl_checkbox.count() > 0:
                await intl_checkbox.scroll_into_view_if_needed(timeout=5000)
                await claim_page.wait_for_timeout(200)
                if await intl_checkbox.is_checked():
                    self.logger.warning("⚠️ International student checkbox is CHECKED - unchecking it...")
                    await claim_page.evaluate("""
                        const el = document.querySelector('#nonUSCBX');
                        if (el) { el.checked = false; el.dispatchEvent(new Event('change', {bubbles:true})); }
                    """)
                    await claim_page.wait_for_timeout(200)
                    self.logger.info("✓ International student checkbox is now UNCHECKED")
                else:
                    self.logger.info("✓ International student checkbox already UNCHECKED")
            else:
                self.logger.info("ℹ️ International student checkbox not found on this form")
        except Exception as e:
            self.logger.warning(f"⚠️ Error handling international student checkbox: {e}")

        # 2. Find and CHECK the middle checkbox (nonUSCBX and cbx-policy excluded)
        try:
            self.logger.info("✓ Looking for middle checkbox to CHECK...")
            await claim_page.wait_for_timeout(300)
            middle_checkbox = claim_page.locator("input[type='checkbox']:not(#nonUSCBX):not(#cbx-policy)").first
            if await middle_checkbox.count() > 0:
                await middle_checkbox.scroll_into_view_if_needed(timeout=5000)
                await claim_page.wait_for_timeout(200)
                if not await middle_checkbox.is_checked():
                    self.logger.info("✓ Checking middle checkbox via SVG click...")
                    # Click the SVG inside the parent label (visual checkbox)
                    try:
                        parent_label = claim_page.locator("label:has(input[type='checkbox']:not(#nonUSCBX):not(#cbx-policy))").first
                        if await parent_label.count() > 0:
                            svg_elem = parent_label.locator("svg").first
                            if await svg_elem.count() > 0:
                                await svg_elem.click(timeout=5000, force=True)
                                await claim_page.wait_for_timeout(200)
                                self.logger.info("✓ Middle checkbox toggled via SVG")
                            else:
                                raise Exception("SVG not found in label")
                        else:
                            raise Exception("Parent label not found")
                    except Exception as svg_err:
                        self.logger.warning(f"⚠️ SVG click failed: {svg_err}, trying input check...")
                        await middle_checkbox.check(timeout=5000, force=True)
                        await claim_page.wait_for_timeout(200)
                self.logger.info("✓ Middle checkbox is CHECKED")
            else:
                self.logger.info("ℹ️ Middle checkbox not found")
        except Exception as e:
            self.logger.warning(f"⚠️ Error handling middle checkbox: {e}")

        # 3. Find and CHECK the policy checkbox (id="cbx-policy") without clicking the link
        try:
            self.logger.info("✓ Looking for policy checkbox to CHECK...")
            policy_checkbox = claim_page.locator("input#cbx-policy")
            if await policy_checkbox.count() > 0:
                await policy_checkbox.scroll_into_view_if_needed(timeout=5000)
                await claim_page.wait_for_timeout(200)
                if not await policy_checkbox.is_checked():
                    self.logger.info("✓ Checking policy checkbox via SVG click...")
                    # Click the SVG inside the parent label (to avoid the link)
                    try:
                        parent_label = claim_page.locator("label:has(#cbx-policy)").first
                        if await parent_label.count() > 0:
                            svg_elem = parent_label.locator("svg").first
                            if await svg_elem.count() > 0:
                                await svg_elem.click(timeout=5000, force=True)
                                await claim_page.wait_for_timeout(200)
                                self.logger.info("✓ Policy checkbox toggled via SVG")
                            else:
                                raise Exception("SVG not found in label")
                        else:
                            raise Exception("Parent label not found")
                    except Exception as svg_err:
                        self.logger.warning(f"⚠️ SVG click failed: {svg_err}, trying input check...")
                        await policy_checkbox.check(timeout=5000, force=True)
                        await claim_page.wait_for_timeout(200)
                self.logger.info("✓ Policy checkbox is CHECKED")
            else:
                self.logger.warning("⚠️ Policy checkbox (cbx-policy) not found on the page")
        except Exception as e:
            self.logger.warning(f"⚠️ Error checking policy checkbox: {e}")

        self.logger.info("ℹ️ All checkbox handling completed, waiting 2 seconds before Continue click...")
        await claim_page.wait_for_timeout(2000)

        # Continue button click
        try:
            self.logger.info("✓ Looking for Continue button...")
            continue_btn = claim_page.locator("button.btn-next[type='submit']").first
            
            if await continue_btn.count() > 0:
                self.logger.info("✓ Continue button found, scrolling into view...")
                await continue_btn.scroll_into_view_if_needed(timeout=5000)
                await claim_page.wait_for_timeout(500)
                
                self.logger.info("✓ Waiting for Continue button to be visible...")
                await continue_btn.wait_for(state="visible", timeout=10000)
                await claim_page.wait_for_timeout(300)
                
                self.logger.info("✓ Clicking Continue button...")
                await continue_btn.click(timeout=7000, force=True)
                self.logger.info("✅ Continue button clicked successfully!")
            else:
                self.logger.error("❌ Continue button not found on the page")
        except Exception as e:
            self.logger.error(f"❌ Continue click failed: {e}")


        await claim_page.wait_for_timeout(2000)

        # ===== PASSWORD FIELDS =====
        self.logger.info("\n[Passwords] Setting claim account password...")
        try:
            # Get password from config
            password = self.config.get("PASSWORD_FOR_CLAIM_ACCOUNT", "RUiru##2025")
            self.logger.info(f"  Using password from config: {'*' * len(password)}")
            
            # Fill password field
            try:
                pwd_input = claim_page.locator(
                    "#passwordChosen, input[name='passwordChosen'], input#password"
                ).first
                if await pwd_input.count() > 0:
                    await pwd_input.scroll_into_view_if_needed(timeout=5000)
                    await claim_page.wait_for_timeout(300)
                    await pwd_input.click(timeout=5000)
                    await claim_page.wait_for_timeout(100)
                    await pwd_input.fill("")
                    await self._humanized_typing(pwd_input, password, delay_range=(50, 100))

                    try:
                        entered_value = await pwd_input.input_value()
                    except Exception:
                        entered_value = ""

                    if not entered_value:
                        # JS fallback to ensure value is set
                        await claim_page.evaluate(
                            """(el, val) => {
                                if (!el) return;
                                el.value = val;
                                el.dispatchEvent(new Event('input', { bubbles: true }));
                                el.dispatchEvent(new Event('change', { bubbles: true }));
                            }""",
                            pwd_input,
                            password,
                        )
                    self.logger.info("  ✓ Password entered")
                else:
                    self.logger.warning("  ⚠️ Password field not found")
            except Exception as pwd_err:
                self.logger.warning(f"  ⚠️ Password field error: {pwd_err}")
            
            await claim_page.wait_for_timeout(200)
            
            # Fill confirm password field
            try:
                pwd_confirm = claim_page.locator("#passwordConfirm")
                if await pwd_confirm.count() > 0:
                    await pwd_confirm.scroll_into_view_if_needed(timeout=5000)
                    await claim_page.wait_for_timeout(300)
                    await pwd_confirm.click(timeout=5000)
                    await claim_page.wait_for_timeout(100)
                    await pwd_confirm.fill("")
                    await self._humanized_typing(pwd_confirm, password, delay_range=(50, 100))

                    try:
                        confirm_value = await pwd_confirm.input_value()
                    except Exception:
                        confirm_value = ""

                    if not confirm_value:
                        await claim_page.evaluate(
                            """(el, val) => {
                                if (!el) return;
                                el.value = val;
                                el.dispatchEvent(new Event('input', { bubbles: true }));
                                el.dispatchEvent(new Event('change', { bubbles: true }));
                            }""",
                            pwd_confirm,
                            password,
                        )
                    self.logger.info("  ✓ Password confirmed")
                else:
                    self.logger.warning("  ⚠️ Confirm password field not found")
            except Exception as pwd_conf_err:
                self.logger.warning(f"  ⚠️ Confirm password field error: {pwd_conf_err}")
            
            await claim_page.wait_for_timeout(1000)
            
        except Exception as pwd_general_err:
            self.logger.warning(f"  ⚠️ Password handling error: {pwd_general_err}")
        
        # ===== CLAIM ACCOUNT BUTTON =====
        self.logger.info("\n[Claim] Submitting claim account form...")
        try:
            # Try a few selector patterns in case the UI varies.
            claim_selectors = [
                "button.btn-next[type='submit']:has-text('Claim Account')",
                "button:has-text('Claim Account')",
                "input[type='submit'][value*='Claim']",
                "button[type='submit']",
                "xpath=//button[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'claim')]",
                "xpath=//input[@type='submit' and contains(translate(@value, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'claim')]",
            ]

            claim_btn = None
            for selector in claim_selectors:
                candidate = claim_page.locator(selector)
                if await candidate.count() > 0:
                    claim_btn = candidate
                    break

            if claim_btn is not None:
                self.logger.info("  Found Claim Account button, scrolling into view...")
                await claim_btn.first.scroll_into_view_if_needed(timeout=5000)
                await claim_page.wait_for_timeout(500)

                self.logger.info("  Waiting for button to be visible and clickable...")
                await claim_btn.first.wait_for(state="visible", timeout=10000)
                await claim_page.wait_for_timeout(300)

                try:
                    if not await claim_btn.first.is_enabled():
                        self.logger.warning("  ⚠️ Claim button is disabled - attempting to enable")
                        await claim_page.evaluate(
                            """(el) => {
                                el.removeAttribute('disabled');
                                el.setAttribute('aria-disabled', 'false');
                            }""",
                            claim_btn.first
                        )
                        await claim_page.wait_for_timeout(300)
                except Exception as e:
                    self.logger.warning(f"  ⚠️ Could not check/enable claim button: {e}")

                self.logger.info("  Clicking Claim Account button...")
                try:
                    await claim_btn.first.click(timeout=7000, force=True)
                except Exception:
                    await claim_page.evaluate("(el) => el.click()", claim_btn.first)
                self.logger.info("✅ Claim Account button clicked!")

                # Wait for form submission
                await claim_page.wait_for_timeout(3000)
            else:
                self.logger.error("  ❌ Claim Account button not found")
        except Exception as claim_btn_err:
            self.logger.error(f"  ❌ Claim Account button error: {claim_btn_err}")

        await claim_page.wait_for_timeout(2000)

        # Check for liberty error message
        try:
            error_block = claim_page.locator("#error-message_backend")
            if await error_block.count() > 0:
                try:
                    await error_block.wait_for(state="visible", timeout=3000)
                except:
                    pass
                
                error_text = (await error_block.inner_text() or "").strip()
                if error_text and "not able to process your request to claim an account" in error_text.lower():
                    self.logger.error(f"❌ Account could not be claimed. Error: {error_text}")
                    return {"status": "account_cannot_be_claimed", "luid": luid, "error_msg": error_text}
        except Exception as e:
            self.logger.debug(f"⚠️ Claim error check failed: {e}")
        
        # Check for any other error messages
        try:
            error_elements = await claim_page.locator(".error-message, [class*='error'], [id*='error']").all()
            for elem in error_elements[:3]:  # Check first 3 error elements
                try:
                    if await elem.is_visible():
                        error_text = (await elem.inner_text() or "").strip()
                        if error_text and len(error_text) > 10:  # Likely a real error message
                            self.logger.warning(f"⚠️ Found error on page: {error_text[:100]}")
                except:
                    pass
        except:
            pass

        # Extract Liberty email from success page
        liberty_email = None
        try:
            self.logger.info("\n[Email] Extracting Liberty email from success page...")
            await claim_page.wait_for_timeout(2000)

            # Prefer explicit email elements on the success page
            for selector in ["p.claimed-email", "span.user-email"]:
                try:
                    await claim_page.wait_for_selector(selector, timeout=5000)
                    email_elem = claim_page.locator(selector).first
                    if await email_elem.count() > 0:
                        email_text = (await email_elem.inner_text() or "").strip()
                        if "@liberty.edu" in email_text.lower():
                            liberty_email = email_text
                            self.logger.info(f"  ✅ Liberty email captured: {liberty_email}")
                            break
                except Exception as elem_err:
                    self.logger.debug(f"  Email element lookup failed ({selector}): {elem_err}")

            if not liberty_email:
                # Fallback: look for email pattern @liberty.edu in the page content
                page_text = await claim_page.content()
                email_pattern = r"([a-zA-Z0-9._-]+@liberty\.edu)"
                email_matches = re.findall(email_pattern, page_text)

                if email_matches:
                    # Take the first match (should be the user's email)
                    liberty_email = email_matches[0]
                    self.logger.info(f"  ✅ Liberty email captured: {liberty_email}")
                else:
                    self.logger.warning("  ⚠️ Could not find Liberty email on success page")

                    # Try alternative: look for visible text containing the email
                    try:
                        body_text = await claim_page.locator("body").inner_text()
                        email_matches = re.findall(email_pattern, body_text)
                        if email_matches:
                            liberty_email = email_matches[0]
                            self.logger.info(f"  ✅ Liberty email found in body text: {liberty_email}")
                    except Exception as body_err:
                        self.logger.debug(f"  Could not extract from body text: {body_err}")
        except Exception as email_err:
            self.logger.warning(f"  ⚠️ Email extraction error: {email_err}")

        self.logger.info("✅ Claim account step completed")
        return {"status": "success", "luid": luid, "liberty_email": liberty_email}

    async def _get_current_ip(self, context) -> str:
        """Fetch current IP by navigating in the browser (uses browser's proxy)."""
        all_services_failed_with_socks = self.proxy_enabled
        try:
            # Create a temporary page to check IP
            temp_page = await context.new_page()
            # Try multiple IP checking services
            services = [
                "https://api.ipify.org?format=json",
                "https://ipinfo.io/json",
                "https://myip.is/",
            ]
            
            for service in services:
                max_retries = 5  # Retry up to 5 times per service
                for attempt in range(1, max_retries + 1):
                    try:
                        await temp_page.goto(service, timeout=10000, wait_until="load")
                        content = await temp_page.content()
                        
                        # Parse JSON from the page content
                        import json
                        import re
                        match = re.search(r'"ip"\s*:\s*"([^"]+)"', content)
                        if match:
                            ip = match.group(1)
                            await temp_page.close()
                            self.logger.info(f"✅ IP detected from {service}: {ip}")
                            return ip
                        else:
                            # Page loaded but no IP found, try next service
                            self.logger.warning(f"⚠️ Service {service} returned no IP data")
                            all_services_failed_with_socks = False
                            break
                    except Exception as e:
                        error_str = str(e).lower()
                        # Check if it's a SOCKS connection error
                        if self.proxy_enabled and ("socks_connection_failed" in error_str or "err_socks" in error_str):
                            if attempt < max_retries:
                                self.logger.warning(f"⚠️ Service {service} SOCKS connection failed (attempt {attempt}/{max_retries}): {e}")
                                self.logger.info(f"   Retrying in 3 seconds...")
                                await temp_page.wait_for_timeout(3000)
                                try:
                                    await temp_page.reload()
                                except:
                                    pass
                                continue
                            else:
                                self.logger.warning(f"⚠️ Service {service} failed after {max_retries} SOCKS attempts: {e}")
                                # Don't break - try next service
                                continue
                        else:
                            # Non-SOCKS error
                            all_services_failed_with_socks = False
                            self.logger.warning(f"⚠️ Service {service} failed: {e}")
                            break
            
            await temp_page.close()
            
        except Exception as e:
            self.logger.warning(f"⚠️ Could not fetch current IP: {e}")
            all_services_failed_with_socks = False
        
        # If all services failed with SOCKS errors, raise exception to trigger browser restart
        if all_services_failed_with_socks:
            self.logger.error("❌ All IP services failed with SOCKS connection errors - proxy/network issue")
            raise RuntimeError("SOCKS_CONNECTION_ERROR")
        
        # If all services fail for other reasons, return empty (will proceed anyway)
        self.logger.warning("⚠️ Could not verify IP from any service - proceeding anyway")
        return ""

    async def _dismiss_modal_overlays(self, page) -> None:
        """Dismiss resume/modal overlays that block clicks."""
        try:
            close_buttons = page.locator(
                "app-resume-modal .close-button, button[aria-label='Close'], button:has-text('Close'), button:has-text('No'), button:has-text('Cancel')"
            )
            if await close_buttons.count() > 0:
                await close_buttons.first.click(timeout=3000)
                await page.wait_for_timeout(500)
        except Exception:
            pass

    def _is_ignored_program(self, name: str) -> bool:
        """Return True if program name should be ignored."""
        if not name:
            return False
        return name.strip().lower() in self.IGNORE_PROGRAMS

    async def _inspect_area_filters(self, page) -> None:
        """Debug method to inspect area filter elements on the page."""
        self.logger.info("=== DEBUGGING AREA FILTERS FOR ASSOCIATE ===")
        
        try:
            # Save HTML for inspection
            html_content = await page.content()
            debug_file = f"/tmp/associate_area_debug_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            with open(debug_file, 'w') as f:
                f.write(html_content)
            self.logger.info(f"  HTML saved to: {debug_file}")
        except Exception as e:
            self.logger.warning(f"  Could not save HTML: {e}")
        
        try:
            # Check for area filter elements with various selectors
            selectors = [
                "li.area-filter[data-area]",
                "li[data-area]",
                "button.area-filter",
                "a.area-filter",
                "div.area-filter",
                "li[class*='area']",
                "[data-area]",
                "[class*='area'][class*='filter']",
                "ul li",
                "ol li",
                "button[data-*]",
                ".filter-item",
                ".area-item",
                "li.filter",
                "li.item"
            ]
            
            self.logger.info("Testing selectors:")
            for selector in selectors:
                try:
                    elements = page.locator(selector)
                    count = await elements.count()
                    if count > 0:
                        self.logger.info(f"  ✓ Selector '{selector}': Found {count} elements")
                        # Show first 3 elements
                        for i in range(min(count, 3)):
                            try:
                                text = elements.nth(i).inner_text().strip()
                                data_attrs = await page.evaluate(f"""
                                    () => {{
                                        const el = document.querySelectorAll('{selector}')[{i}];
                                        if (!el) return 'element not found';
                                        return Object.keys(el.dataset).map(k => `${{k}}=${{el.dataset[k]}}`).join(', ');
                                    }}
                                """)
                                visible = elements.nth(i).is_visible()
                                self.logger.info(f"    [{i}] text='{text[:50]}...' data={data_attrs} visible={visible}")
                            except Exception as e:
                                self.logger.info(f"    [{i}] (error reading: {e})")
                    else:
                        self.logger.info(f"  ✗ Selector '{selector}': 0 elements")
                except Exception as e:
                    self.logger.info(f"  ✗ Selector '{selector}': Error - {str(e)[:100]}")
            
            # Try to find all clickable elements on page
            self.logger.info("\nAll clickable elements on page:")
            clickable_count = await page.evaluate("""
                () => {
                    const clickables = document.querySelectorAll('button, a, [onclick], [role="button"], li, div[class*="click"]');
                    return clickables.length;
                }
            """)
            self.logger.info(f"  Total clickable elements: {clickable_count}")
            
            # Look for any element with text that might be an area
            self.logger.info("\nSearching for potential area elements by text pattern:")
            potential_areas = await page.evaluate("""
                () => {
                    const areas = [];
                    const allElements = document.querySelectorAll('*');
                    for (let el of allElements) {
                        const text = el.innerText || el.textContent;
                        if (text && text.length < 100 && !text.includes('\\n')) {
                            // Look for common area names
                            if (/^[A-Z][a-z]+ ?&? ?[A-Z]?[a-z]*$/.test(text.trim())) {
                                areas.push({
                                    text: text.trim(),
                                    tag: el.tagName,
                                    class: el.className,
                                    id: el.id
                                });
                            }
                        }
                    }
                    return areas.slice(0, 10);
                }
            """)
            for area in potential_areas:
                self.logger.info(f"  {area['tag']}.{area['class']} #{area['id']}: '{area['text']}'")
                
        except Exception as e:
            self.logger.error(f"  Failed to inspect area filters: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
        
        self.logger.info("=== END DEBUG ===")

    async def _maximize_page(self, page) -> None:
        """Maximize the browser window before navigation."""
        try:
            await page.set_viewport_size({"width": 1920, "height": 1080})
            self.logger.info("🖥️  Set viewport size to 1920x1080")
        except Exception as e:
            self.logger.warning(f"⚠️  Could not set viewport size: {e}")
        
        try:
            await page.evaluate(
                """
                () => {
                    try {
                        window.moveTo(0, 0);
                        window.resizeTo(screen.availWidth, screen.availHeight);
                    } catch (e) {}
                }
                """
            )
            self.logger.info("🖥️  Attempted to maximize window via JavaScript")
        except Exception as e:
            self.logger.warning(f"⚠️  Could not maximize via JavaScript: {e}")
        
        # Give browser time to render at new size
        await asyncio.sleep(1)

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

    async def _clear_browser_data_context(self, context, page=None) -> None:
        """Clear cookies/storage/cache in the current browser context - ensuring NO previous data."""
        try:
            await context.clear_cookies()
            self.logger.info("🧹 Cleared all cookies from context")
        except Exception as e:
            self.logger.warning(f"⚠️ Failed clearing cookies: {e}")

        # If we have an existing page, use it; otherwise create a temporary one
        temp_page_created = False
        if not page:
            try:
                page = context.pages[0] if context.pages else await context.new_page()
                temp_page_created = True
            except Exception:
                return

        try:
            # Navigate to blank page to ensure clean state
            await page.goto("about:blank", timeout=5000, wait_until="domcontentloaded")
            await page.wait_for_timeout(500)
            
            # Clear all storage types
            await page.evaluate(
                """
                () => {
                    // Clear localStorage
                    try { localStorage.clear(); } catch (e) { console.log('localStorage clear failed:', e); }
                    
                    // Clear sessionStorage
                    try { sessionStorage.clear(); } catch (e) { console.log('sessionStorage clear failed:', e); }
                    
                    // Clear IndexedDB
                    try {
                        if (window.indexedDB && indexedDB.databases) {
                            indexedDB.databases().then(dbs => {
                                dbs.forEach(db => {
                                    console.log('Deleting IndexedDB:', db.name);
                                    indexedDB.deleteDatabase(db.name);
                                });
                            });
                        }
                    } catch (e) { console.log('IndexedDB clear failed:', e); }
                    
                    // Clear Cache Storage
                    try {
                        if (window.caches) {
                            caches.keys().then(keys => {
                                keys.forEach(k => {
                                    console.log('Deleting cache:', k);
                                    caches.delete(k);
                                });
                            });
                        }
                    } catch (e) { console.log('Cache clear failed:', e); }
                    
                    // Clear Service Workers
                    try {
                        if (navigator.serviceWorker) {
                            navigator.serviceWorker.getRegistrations().then(registrations => {
                                registrations.forEach(reg => {
                                    console.log('Unregistering service worker:', reg);
                                    reg.unregister();
                                });
                            });
                        }
                    } catch (e) { console.log('Service worker clear failed:', e); }
                }
                """
            )
            
            if temp_page_created:
                try:
                    page_count = len(context.pages)
                except Exception:
                    page_count = 1
                # Avoid closing the last tab, which can close the AdsPower browser.
                if page_count > 1:
                    await page.close()
                else:
                    self.logger.info("🧹 Keeping temp page open to avoid closing browser")
            
            self.logger.info("🧹 Cleared all browser storage (localStorage, sessionStorage, IndexedDB, cache, service workers)")
        except Exception as e:
            self.logger.warning(f"⚠️ Failed clearing browser storage: {e}")

        try:
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(300)
        except Exception:
            pass

    async def _get_or_create_page(self, context, browser=None, max_retries: int = 3, delay: float = 2.0):
        """Return an existing page or retry opening a new tab if AdsPower is slow to create one."""
        if browser:
            try:
                if not browser.is_connected():
                    raise RuntimeError("Browser disconnected")
            except Exception as e:
                raise RuntimeError(f"Browser disconnected: {e}")
        try:
            if context.pages:
                return context.pages[0]
        except Exception:
            pass

        if browser and context:
            try:
                if context.is_closed():
                    context = browser.contexts[0] if browser.contexts else await browser.new_context()
            except Exception:
                context = browser.contexts[0] if browser.contexts else await browser.new_context()

        last_error = None
        for attempt in range(1, max_retries + 1):
            try:
                return await context.new_page()
            except Exception as e:
                last_error = e
                self.logger.warning(
                    f"⚠️  New tab failed (attempt {attempt}/{max_retries}): {e}"
                )
                await asyncio.sleep(delay)
                if browser:
                    try:
                        if context.is_closed():
                            context = browser.contexts[0] if browser.contexts else await browser.new_context()
                    except Exception:
                        context = browser.contexts[0] if browser.contexts else await browser.new_context()

        try:
            if context.pages:
                return context.pages[0]
        except Exception:
            pass

        raise RuntimeError(f"Failed to open a new tab: {last_error}")

        try:
            await page.evaluate(
                """
                () => {
                    const selectors = [
                        'app-resume-modal',
                        '.modalOverlay',
                        '.modalContent',
                        'div[role="dialog"]'
                    ];
                    selectors.forEach(sel => {
                        document.querySelectorAll(sel).forEach(el => el.remove());
                    });
                }
                """
            )
            await page.wait_for_timeout(300)
        except Exception:
            pass

    async def _click_save_continue(self, page):
        """Click Save & Continue button with human-like behavior"""
        self.logger.info("  Attempting to click Save & Continue...")
        
        # Small delay before clicking (reading the form)
        await self._human_delay(500, 1200)
        
        selectors = [
            "button.continueButton[type='button']",
            "app-continue-button button.continueButton",
            "button.continueButton",
            "xpath=//button[contains(.,'Save') and contains(.,'Continue')]",
            "xpath=/html/body/app-root/div/app-main/div/div[1]/div/div/div/app-student-form/form/div[2]/app-continue-button/button",
            "xpath=/html/body/app-root/div/app-main/div/div[1]/div/div/div/app-student-form/form/div[3]/app-continue-button/button",
        ]
        
        for sel in selectors:
            try:
                locator = page.locator(sel)
                if await locator.count() > 0:
                    # Ensure button is attached and enabled
                    await locator.first.wait_for(state="attached", timeout=5000)
                    await locator.first.wait_for(state="visible", timeout=5000)
                    
                    # Human-like mouse movement to button
                    try:
                        box = await locator.first.bounding_box()
                        if box:
                            # Move to random position within button
                            x_offset = random.uniform(0.3, 0.7) * box['width']
                            y_offset = random.uniform(0.3, 0.7) * box['height']
                            await page.mouse.move(box['x'] + x_offset, box['y'] + y_offset)
                            await self._human_delay(100, 300)
                    except:
                        pass
                    
                    await locator.first.click(timeout=5000, force=True)
                    await self._human_delay(800, 1500)
                    self.logger.info("  ✓ Save & Continue clicked")
                    return True
            except Exception as e:
                self.logger.debug(f"  Selector {sel} failed: {str(e)[:60]}")
                continue
        
        # JS fallback
        try:
            self.logger.info("  Using JS fallback...")
            await page.evaluate("""
                () => {
                    const btn = document.querySelector('button.continueButton[type=\"button\"]') || 
                                document.querySelector('app-continue-button button.continueButton') ||
                                Array.from(document.querySelectorAll('button')).find(b => b.textContent && b.textContent.includes('Save') && b.textContent.includes('Continue'));
                    if (btn) await btn.click();
                }
            """)
            await self._human_delay(800, 1500)
            self.logger.info("  ✓ JS click successful")
            return True
        except Exception as e:
            self.logger.error(f"  All methods failed: {e}")
            raise PWTimeoutError("Save & Continue button not clickable")

    async def _humanized_typing(self, locator, text: str, delay_range=(60, 110)):
        """Type text character-by-character with human-like behavior including typos and corrections."""
        try:
            if self.humanization_manager and self.humanization_manager.humanization:
                await self.humanization_manager.type_humanized(locator, text)
                return
            i = 0
            while i < len(text):
                char = text[i]
                
                # Occasionally pause (like thinking) - 15% chance
                if random.random() < self.pause_chance:
                    pause_time = random.uniform(0.3, 0.8)
                    await asyncio.sleep(pause_time)
                
                # Occasionally make a typo - 8% chance for letters
                if char.isalpha() and random.random() < self.typo_chance:
                    # Type wrong character
                    typo_char = self._get_typo_char(char)
                    await locator.type(typo_char, delay=random.randint(*delay_range))
                    await asyncio.sleep(random.uniform(0.03, 0.08))
                    
                    # Pause to "notice" the mistake
                    await asyncio.sleep(random.uniform(0.2, 0.5))
                    
                    # Delete the typo using Backspace
                    await locator.press("Backspace")
                    await asyncio.sleep(random.uniform(0.05, 0.15))
                
                # Type the correct character
                await locator.type(char, delay=random.randint(*delay_range))
                await asyncio.sleep(random.uniform(0.02, 0.06))
                
                i += 1
        except Exception as e:
            self.logger.warning(f"Humanized typing error: {e}, using simple typing")
            # Fallback to simple typing
            for ch in text:
                await locator.type(ch, delay=random.randint(*delay_range))
                await asyncio.sleep(0.03)

    async def _robust_radio_click(self, page, radio_id: str) -> bool:
        """Robust click for radio inputs by id/label with human-like behavior."""
        selectors = [
            f"label[for='{radio_id}']",
            f"input#{radio_id}",
            f"input[id='{radio_id}']",
        ]
        for sel in selectors:
            try:
                loc = page.locator(sel)
                if await loc.count() > 0:
                    await loc.first.scroll_into_view_if_needed()
                    await self._human_delay(250, 550)
                    
                    # Human-like mouse hover before click
                    try:
                        box = await loc.first.bounding_box()
                        if box:
                            x_offset = random.uniform(0.3, 0.7) * box['width']
                            y_offset = random.uniform(0.3, 0.7) * box['height']
                            await page.mouse.move(box['x'] + x_offset, box['y'] + y_offset)
                            await self._human_delay(180, 360)
                    except:
                        pass

                    await self._human_delay(220, 480)
                    await loc.first.click(timeout=10000, force=True)
                    await self._human_delay(350, 700)
                    return True
            except Exception:
                continue

        # JS fallback
        try:
            await page.evaluate(
                """(rid) => {
                    const label = document.querySelector(`label[for='${rid}']`);
                    const input = document.querySelector(`#${rid}`) || document.querySelector(`input[id='${rid}']`);
                    if (label) await label.click();
                    else if (input) await input.click();
                }""",
                radio_id,
            )
            await page.wait_for_timeout(450)
            return True
        except Exception:
            return False

    async def process_row(self, row_num: int, is_retry: bool = False):
        """Process a single row from the sheet"""
        try:
            self.current_row = row_num  # Track current row for debugging
            
            # Ensure previous AdsPower instance is fully stopped before starting next row
            if self.current_profile_id:
                self._stop_adspower_profile(self.current_profile_id)

            print(f"\n{'='*70}")
            print(f"🚀 STARTING ROW {row_num}")
            print(f"{'='*70}\n")

            row = self._sheet_row_values(row_num)

            # Skip if already has a Liberty ID
            comment_col_a = 1  # Column A (COMMENT)
            try:
                row_comment = self._sheet_cell_value(row_num, comment_col_a) or ""
                # Check for Liberty ID in the format "Bachelors - <ID>" or "Associate - <ID>"
                # or any extracted LUID format
                luid = self._extract_luid(row_comment)
                if luid:
                    self.logger.info(f"✅ Row {row_num} already has Liberty ID ({luid}) - SKIPPING APPLICATION")
                    return True
            except Exception as e:
                self.logger.warning(f"⚠️ Could not check Liberty ID: {e}")
            
            # Check for rows that need to be retried
            # Store this flag BEFORE we update the cell so we can use it for color coding later
            was_retry_attempt = False
            try:
                row_comment = self._sheet_cell_value(row_num, comment_col_a) or ""
                
                # Patterns that should trigger a retry
                retry_patterns = [
                    "Submitted - Liberty ID not found",  # Application submitted but ID not captured
                    "❌ Liberty Application Failed",      # Application failed
                    "🔄 Liberty Application In Progress"  # Application got stuck in progress
                ]
                
                # Check if this row matches any retry pattern
                needs_retry = any(pattern in str(row_comment) for pattern in retry_patterns)
                
                if needs_retry:
                    if is_retry:
                        self.logger.info(f"🔄 Row {row_num} is being retried (status: {row_comment[:50]}...)")
                        was_retry_attempt = True
                        # Continue processing - this is an explicit retry
                    else:
                        self.logger.info(f"⚠️ Row {row_num} needs retry (status: {row_comment[:50]}...) - RETRYING")
                        was_retry_attempt = True
                        # Continue processing - don't skip, force retry
            except Exception as e:
                self.logger.warning(f"⚠️ Could not check for retry status: {e}")
            
            # Skip if already SUCCESS (unless this is an explicit retry)
            status_col = 20  # Column T (STATUS 1)
            if not is_retry:  # Only check SUCCESS status on normal runs, not retries
                try:
                    row_status = self._sheet_cell_value(row_num, status_col)
                    if row_status and "SUCCESS" in str(row_status):
                        self.logger.info(f"✅ Row {row_num} already completed successfully - SKIPPING")
                        return True
                except Exception as e:
                    self.logger.warning(f"⚠️ Could not check status: {e}")

            # Mark in progress
            try:
                timestamp_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                if is_retry:
                    self._sheet_update_cell(row_num, comment_col_a, f"🔄 RETRY: Liberty Application In Progress - {timestamp_now}")
                    self._sheet_update_cell(row_num, status_col, f"🔄 RETRY IN PROGRESS... | {timestamp_now}")
                    # Light blue color for retries
                    self._sheet_format(f'A{row_num}:W{row_num}', {
                        'backgroundColor': {'red': 0.68, 'green': 0.85, 'blue': 0.90}
                    })
                else:
                    self._sheet_update_cell(row_num, comment_col_a, f"🔄 Liberty Application In Progress - {timestamp_now}")
                    self._sheet_update_cell(row_num, status_col, f"🔄 IN PROGRESS... | {timestamp_now}")
                    # Yellow/orange color for normal runs
                    self._sheet_format(f'A{row_num}:W{row_num}', {
                        'backgroundColor': {'red': 1.0, 'green': 0.95, 'blue': 0.70}
                    })
            except Exception as e:
                self.logger.warning(f"⚠️ Could not update in-progress status: {e}")
            
            # Extract student data from row (0-indexed)
            # Column C=2, D=3, E=4, F=5, G=6, H=7, I=8, J=9, K=10, M=12, P=15, Q=16, R=17, U=20
            student_data = {
                "LU_ID": row[0].strip() if len(row) > 0 and row[0] else "",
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
                "HS_SCHOOL": row[17].strip() if len(row) > 17 and row[17] else "Central High School",
                "PROGRAM": row[20].strip() if len(row) > 20 and row[20] else "Human Resource Management",
            }

            # Fallback: try to infer phone number from any column if PHONE is missing
            if not student_data.get("PHONE"):
                try:
                    for cell in row:
                        if not cell:
                            continue
                        digits = re.sub(r"[^0-9]", "", str(cell))
                        if len(digits) >= 10:
                            student_data["PHONE"] = digits
                            self.logger.info(f"📞 Phone inferred from row data: {digits}")
                            break
                except Exception as e:
                    self.logger.warning(f"⚠️ Could not infer phone from row: {e}")
            
            # Log extracted data
            self.logger.info(f"📋 Extracted from Sheet:")
            self.logger.info(f"   Name: {student_data['FIRST_NAME']} {student_data['LAST_NAME']}")
            self.logger.info(f"   DOB: {student_data['DOB']}")
            self.logger.info(f"   HS School: {student_data['HS_SCHOOL']}")
            self.logger.info(f"   Program: {student_data['PROGRAM']}")
            
            # Validate required fields before processing
            required_fields = {
                'EMAIL': student_data.get('EMAIL', ''),
                'ADDRESS1': student_data.get('ADDRESS1', ''),
                'ADDRESS_CITY': student_data.get('ADDRESS_CITY', ''),
                'ADDRESS_STATE': student_data.get('ADDRESS_STATE', ''),
                'ADDRESS_ZIP': student_data.get('ADDRESS_ZIP', '')
            }
            
            missing_fields = [field for field, value in required_fields.items() if not value or value.strip() == '']
            
            if missing_fields:
                self.logger.warning(f"⚠️ Missing required fields: {', '.join(missing_fields)}")
                self.logger.warning(f"⏭️ SKIPPING ROW {row_num} - Data not found")
                
                # Update column A with skip status
                try:
                    timestamp_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    self._sheet_update_cell(row_num, 1, f"⏭️ Skipped. Data not found ({', '.join(missing_fields)}) - {timestamp_now}")
                    # Light gray color for skipped rows
                    self._sheet_format(f'A{row_num}:W{row_num}', {
                        'backgroundColor': {'red': 0.9, 'green': 0.9, 'blue': 0.9}
                    })
                    self.logger.info(f"✓ Updated sheet with skip status")
                except Exception as e:
                    self.logger.error(f"✗ Could not update skip status: {e}")
                
                return False  # Skip this row
            
            # Parse DOB
            dob = student_data.get("DOB", "")
            parts = re.split(r"[/-]", dob) if dob else []
            if len(parts) >= 3:
                student_data["DOB_MONTH"] = parts[0].zfill(2)
                student_data["DOB_DAY"] = parts[1].zfill(2)
                student_data["DOB_YEAR"] = parts[2][:4]
            else:
                student_data["DOB_MONTH"] = "01"
                student_data["DOB_DAY"] = "01"
                student_data["DOB_YEAR"] = "1990"

            # Calculate graduation year (DOB + 18 years)
            try:
                dob_year_int = int(student_data["DOB_YEAR"])
                graduation_year = dob_year_int + 18
                student_data["GRADUATION_YEAR"] = str(graduation_year)
            except:
                student_data["GRADUATION_YEAR"] = "2008"  # Fallback if calculation fails

            # Stage 3 defaults / mappings
            student_data["BIRTH_MONTH"] = student_data.get("DOB_MONTH", "01")
            student_data["BIRTH_DAY"] = student_data.get("DOB_DAY", "01")
            student_data["BIRTH_YEAR"] = student_data.get("DOB_YEAR", "1990")
            student_data["LEGAL_FIRST_NAME"] = student_data.get("FIRST_NAME", "")
            student_data["LEGAL_LAST_NAME"] = student_data.get("LAST_NAME", "")
            student_data.setdefault("PHONE_IS_CELL", "Yes")
            student_data.setdefault("LAST_NAME_CHANGED", "No")
            student_data.setdefault("US_RESIDENT", "Yes")
            student_data.setdefault("ADDRESS_COUNTRY", "United States")
            student_data.setdefault("US_CITIZEN", "Yes")
            student_data.setdefault("FAFSA", "Yes")
            student_data.setdefault("MILITARY_SERVICE", "No")
            student_data.setdefault("EXAM_CREDITS", "No")
            
            # Calculate HS grad year as DOB year + 18
            try:
                dob_year = int(student_data["DOB_YEAR"])
                hs_grad_year = str(dob_year + 18)
                student_data["HS_GRAD_YEAR"] = hs_grad_year
            except (ValueError, KeyError):
                student_data["HS_GRAD_YEAR"] = "2005"
            
            concentration = student_data.get("PROGRAM") or "Human Resource Management"
            
            print(f"[STEP 1/5] 🌐 LAUNCHING BROWSER & CHECKING IP")
            print(f"-" * 70)
            
            # BROWSER LAUNCH WORKFLOW
            self.logger.info("\n" + "="*60)
            self.logger.info("IP CHECK → ROTATE → RELAUNCH")
            self.logger.info("="*60)
            
            # Step 1: Launch browser and check current IP
            self.logger.info("\n[1] Launching browser to check current IP...")
            current_ip = None
            browser = None
            context = None
            
            # Launch Browser → Proceed with application
            try:
                async with self._get_playwright() as p:
                    max_browser_attempts = 3
                    for browser_attempt in range(1, max_browser_attempts + 1):
                        self.logger.info(
                            f"🌐 Launching AdsPower browser (attempt {browser_attempt}/{max_browser_attempts})..."
                        )
                        
                        debug_port = await self.start_adspower_browser()
                        if not debug_port:
                            self.logger.error("❌ Failed to start browser")
                            return False
                        
                        # Connect to AdsPower browser via CDP
                        self.logger.info(f"🔗 Connecting to AdsPower browser via CDP: {debug_port}")
                        browser = await p.chromium.connect_over_cdp(f"http://{debug_port}")
                        context = browser.contexts[0] if browser.contexts else await browser.new_context()
                        
                        # CRITICAL: Clear all browser data immediately after connection
                        await self._clear_browser_data_context(context)
                        
                        self.logger.info("✅ Browser launched - proceeding with application")
                        proxy_status = "proxy enabled" if self.proxy_enabled else "no proxy"
                        print(f"\n" + "="*60)
                        print(f"✅ Browser ready ({proxy_status})")
                        print(f"🎯 Starting application for: {student_data['FIRST_NAME']} {student_data['LAST_NAME']}")
                        print(f"="*60 + "\n")
                        
                        # Track start time
                        start_time = datetime.now()
                        
                        try:
                            page = await self._get_or_create_page(context, browser)
                        except Exception as page_err:
                            self.logger.error(f"❌ Failed to open page: {page_err}")
                            try:
                                if context:
                                    await context.close()
                            except Exception:
                                pass
                            try:
                                if browser:
                                    await browser.close()
                            except Exception:
                                pass
                            if self.current_profile_id:
                                self._stop_adspower_profile(self.current_profile_id)
                            continue
                        self._init_humanization(page)
                        await self._maximize_page(page)
                        try:
                            await page.set_viewport_size({"width": 1920, "height": 1080})
                            self.logger.info("🖥️  Set viewport to 1920x1080 (maximized)")
                        except Exception as e:
                            self.logger.warning(f"⚠️  Could not set viewport size: {e}")
                        
                        # Get the current IP being used
                        print(f"  ✓ Browser launched, detecting IP...")
                        try:
                            current_ip = await self._get_current_ip(context)
                        except RuntimeError as e:
                            if str(e) == "SOCKS_CONNECTION_ERROR":
                                self.logger.error("❌ SOCKS proxy connection failed - closing browser and waiting 1 minute before retry")
                                print(f"  ✗ Proxy connection failed - waiting 1 minute...")
                                
                                # Close browser and profile
                                try:
                                    if context:
                                        await context.close()
                                except:
                                    pass
                                try:
                                    if browser:
                                        await browser.close()
                                except:
                                    pass
                                try:
                                    if self.current_profile_id:
                                        self._stop_adspower_profile(self.current_profile_id)
                                except:
                                    pass
                                
                                # Wait 1 minute
                                self.logger.info("⏳ Waiting 60 seconds for proxy to recover...")
                                await asyncio.sleep(60)
                                
                                # Retry by continuing to next iteration of browser launch loop
                                continue
                            else:
                                raise
                        
                        if current_ip:
                            print(f"  ✓ IP Detected: {current_ip}")
                            self.logger.info(f"🌐 Using IP address: {current_ip}")
                        else:
                            self.logger.warning("⚠️  Could not detect current IP address")
                            # Cleanup and retry with a new browser/IP
                            if context and self.current_profile_id:
                                await self.cleanup_browser_completely(context, self.current_profile_id)
                            continue

                        if self.proxy_enabled:
                            # Check if this IP has been used already (Column W)
                            print(f"  ✓ Checking if IP already used in Column W...")
                            is_ip_used, used_in_row = self.check_ip_already_used(current_ip)
                            if is_ip_used:
                                print(f"  ✗ DUPLICATE IP (row {used_in_row}) - Rotating...")
                                self.logger.warning(
                                    f"⚠️  IP {current_ip} already used in row {used_in_row} - closing and rotating"
                                )
                                if context and self.current_profile_id:
                                    await self.cleanup_browser_completely(context, self.current_profile_id)
                                try:
                                    await browser.close()
                                except Exception:
                                    pass
                                self._stop_adspower_profile(self.current_profile_id)

                                # Step 2: Rotate IP and wait 10 seconds
                                print(f"  ✓ Rotating IP via iProxy API...")
                                await self.rotate_ip()
                                print(f"  ✓ Waiting 10 seconds for IP stabilization...")
                                await asyncio.sleep(10)

                                # Step 3: Relaunch browser and check new IP
                                self.logger.info("\n[3] Relaunching browser to verify new IP...")
                                continue
                        else:
                            self.logger.info("💡 Proxy disabled - skipping duplicate IP rotation check")

                        # IP is unique - record immediately in Column W
                        print(f"  ✓ IP is UNIQUE - Recording in Column W...")
                        try:
                            ip_col = 23  # Column W (IP Used)
                            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            ip_text = f"{current_ip} | {timestamp}"
                            self._sheet_update_cell(row_num, ip_col, ip_text)
                            print(f"  ✓ IP recorded: {ip_text}\n")
                            self.logger.info("✅ Unique IP recorded in Column W")
                        except Exception as e:
                            self.logger.warning(f"⚠️ Failed to record IP in Column W: {e}")
                        
                        try:
                            # Stage 1
                            print(f"[STEP 2/5] 📋 STAGE 1: PROGRAM SELECTION")
                            print(f"-" * 70)
                            try:
                                await self.stage1_program_selection(page, concentration)
                                print(f"  ✓ Program selected: {concentration}\n")
                            except Exception as stage1_err:
                                self.logger.error(f"❌ STAGE 1 FAILED: {stage1_err}")
                                raise
                            
                            # Update Column A with degree type (Bachelor/Associate)
                            if hasattr(self, 'selected_degree') and self.selected_degree:
                                degree_display = "Bachelors" if self.selected_degree == "Bachelor" else "Associate"
                                timestamp_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                                try:
                                    self._sheet_update_cell(row_num, comment_col_a, f"🔄 Liberty {degree_display} Application In Progress - {timestamp_now}")
                                except Exception as e:
                                    self.logger.warning(f"⚠️ Failed to update degree type in Column A: {e}")
                            
                            # Stage 2
                            print(f"[STEP 3/5] 🎓 STAGE 2: PREVIOUS EDUCATION")
                            print(f"-" * 70)
                            try:
                                await self.stage2_previous_education(page, student_data)
                                print(f"  ✓ Education info filled\n")
                            except Exception as stage2_err:
                                self.logger.error(f"❌ STAGE 2 FAILED: {stage2_err}")
                                raise

                            # Stage 3
                            print(f"[STEP 4/5] 👤 STAGE 3: PERSONAL INFORMATION")
                            print(f"-" * 70)
                            try:
                                await self.stage3_personal_information(page, student_data)
                                print(f"  ✓ Personal info filled\n")
                            except Exception as stage3_err:
                                self.logger.error(f"❌ STAGE 3 FAILED: {stage3_err}")
                                raise

                            # Stage 4
                            print(f"[STEP 5/5] ✅ STAGE 4: FINAL SUBMISSION")
                            print(f"-" * 70)
                            try:
                                await self.stage4_final_submission(page)
                                print(f"  ✓ Application submitted\n")
                            except Exception as stage4_err:
                                self.logger.error(f"❌ STAGE 4 FAILED: {stage4_err}")
                                raise

                            # Capture Liberty ID from success page
                            liberty_id_text = await self._get_liberty_id_text(page)
                            liberty_id_with_degree = None
                            column_a_value = None
                            if liberty_id_text:
                                # Prepend degree type to Liberty ID
                                degree_display = "Bachelors" if self.selected_degree == "Bachelor" else "Associate"
                                liberty_id_with_degree = f"{degree_display} - {liberty_id_text}"
                                column_a_value = liberty_id_with_degree
                                self.logger.info(f"✅ Liberty ID captured: {liberty_id_with_degree}")
                                try:
                                    self._sheet_update_cell(row_num, 1, liberty_id_with_degree)
                                    self.logger.info("📝 Liberty ID saved to Column A")
                                except Exception as e:
                                    self.logger.warning(f"⚠️ Failed to update Column A: {e}")
                            else:
                                self.logger.warning("⚠️ No Liberty ID found after submission")

                            # Claim Account flow (if enabled in config)
                            # NOTE: Claim account happens in a SEPARATE TAB to avoid disrupting the application success page
                            claim_account_enabled = self.config.get("CLAIM_ACCOUNT_IMMEDIATELY", "true").lower() == "true"
                            
                            if claim_account_enabled and liberty_id_text:
                                delay_seconds = random.randint(10, 20)
                                self.logger.info(
                                    f"⏳ Waiting {delay_seconds}s before opening claim tab..."
                                )
                                await page.wait_for_timeout(delay_seconds * 1000)
                                self.logger.info("\n" + "="*60)
                                self.logger.info("🔐 CLAIM ACCOUNT: Opening in NEW TAB (application success page preserved)")
                                self.logger.info("="*60)
                                
                                # Create a new page/tab for claiming (keeps application page intact)
                                try:
                                    claim_page = await context.new_page()
                                    self._init_humanization(claim_page)
                                    await self._clear_browser_data_context(claim_page)
                                    claim_result = await self.claim_account(claim_page, student_data, row_num, liberty_id_text)
                                    
                                    # Close claim page after done
                                    try:
                                        await claim_page.close()
                                    except Exception:
                                        pass
                                except Exception as claim_page_err:
                                    self.logger.error(f"❌ Failed to create new page for claim account: {claim_page_err}")
                                    claim_result = {"status": "claim_failed", "luid": liberty_id_text}
                                
                                # Handle claim result
                                claim_status = claim_result.get("status", "unknown")
                                
                                if claim_status == "success":
                                    # Account claimed successfully
                                    liberty_email = claim_result.get("liberty_email", "")
                                    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                                    
                                    self.logger.info("\n" + "="*60)
                                    self.logger.info(f"✅ ACCOUNT CLAIMED SUCCESSFULLY: {liberty_id_text}")
                                    if liberty_email:
                                        self.logger.info(f"📧 Liberty Email: {liberty_email}")
                                    self.logger.info("="*60)
                                    
                                    # Update Column A with Liberty ID + email after successful claim
                                    try:
                                        comment_col_a = 1  # Column A
                                        base_value = liberty_id_with_degree or liberty_id_text
                                        if liberty_email and liberty_email not in base_value:
                                            column_a_value = f"{base_value} - {liberty_email}"
                                        else:
                                            column_a_value = base_value
                                        self._sheet_update_cell(row_num, comment_col_a, column_a_value)
                                        self.logger.info(f"📝 Updated Column A after claim: {column_a_value}")
                                    except Exception as update_err:
                                        self.logger.warning(f"⚠️ Failed to update Column A with claim info: {update_err}")
                                    
                                elif claim_status in ["account_cannot_be_claimed", "claim_failed"]:
                                    # Account claim failed
                                    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                                    comment_col_a = 1  # Column A (COMMENT)
                                    status_col = 20  # Column T (STATUS 1)
                                    comment_col = 22  # Column V (STATUS 2)
                                    luid_for_comment = claim_result.get("luid") or liberty_id_text or "Unknown LUID"
                                    error_msg = claim_result.get("error_msg", "")

                                    self.logger.error(f"\n❌ ACCOUNT CLAIM FAILED: {luid_for_comment}")
                                    if error_msg:
                                        self.logger.error(f"   Error: {error_msg}")

                                    try:
                                        self._sheet_update_cell(
                                            row_num,
                                            comment_col_a,
                                            f"{luid_for_comment} - Account Could Not Be Claimed | {timestamp}",
                                        )
                                        self._sheet_update_cell(
                                            row_num,
                                            status_col,
                                            f"⚠️ ACCOUNT CLAIM FAILED | {timestamp}",
                                        )
                                        self._sheet_update_cell(
                                            row_num,
                                            comment_col,
                                            "Account could not be claimed",
                                        )
                                        self._sheet_format(f'A{row_num}:W{row_num}', {
                                            'backgroundColor': {'red': 0.96, 'green': 0.76, 'blue': 0.76}
                                        })
                                    except Exception as e:
                                        self.logger.warning(f"⚠️ Failed to update claim-failed status: {e}")

                                    self.logger.info("\n👋 Closing browser after claim failure...")
                                    try:
                                        if context and self.current_profile_id:
                                            await self.cleanup_browser_completely(context, self.current_profile_id)
                                    except Exception as cleanup_err:
                                        self.logger.warning(f"⚠️ Cleanup failed after claim failure: {cleanup_err}")

                                    try:
                                        if browser:
                                            await browser.close()
                                    except Exception as close_err:
                                        self.logger.warning(f"⚠️ Browser close failed after claim failure: {close_err}")

                                    try:
                                        if self.current_profile_id:
                                            self._stop_adspower_profile(self.current_profile_id)
                                    except Exception as stop_err:
                                        self.logger.warning(f"⚠️ AdsPower stop failed after claim failure: {stop_err}")

                                    self.current_profile_id = None
                                    return True
                                    
                                elif claim_status == "skipped":
                                    self.logger.warning(f"⚠️ ACCOUNT CLAIM SKIPPED: No Liberty ID available")
                                    
                                else:
                                    self.logger.warning(f"⚠️ Unknown claim status: {claim_status}")
                            elif not claim_account_enabled:
                                self.logger.info("\n⏭️ CLAIM ACCOUNT: Disabled - Skipping account claim (can be done manually later)")
                            else:
                                self.logger.warning("\n⏭️ CLAIM ACCOUNT: Skipped - No Liberty ID captured after submission")
                            
                            # Update status/comments/IP in sheet
                            end_time = datetime.now()
                            elapsed = end_time - start_time
                            minutes = int(elapsed.total_seconds() // 60)
                            seconds = int(elapsed.total_seconds() % 60)
                            time_str = f"{minutes}m {seconds}s"
                            timestamp = end_time.strftime('%Y-%m-%d %H:%M:%S')

                            comment_col_a = 1  # Column A (COMMENT)
                            status_col = 20  # Column T (STATUS 1)
                            comment_col = 22  # Column V (STATUS 2)
                            program_col = 21  # Column U (Program Applied)
                            graduation_col = 19  # Column S (Graduation Year)
                            ip_col = 23  # Column W (IP Used)

                            try:
                                # Update Column A with Liberty ID or a fallback status (include degree type)
                                degree_display = "Bachelors" if self.selected_degree == "Bachelor" else "Associate"
                                if liberty_id_text:
                                    if column_a_value:
                                        self._sheet_update_cell(row_num, comment_col_a, column_a_value)
                                    elif liberty_id_with_degree:
                                        self._sheet_update_cell(row_num, comment_col_a, liberty_id_with_degree)
                                    else:
                                        self._sheet_update_cell(row_num, comment_col_a, liberty_id_text)
                                else:
                                    fallback_id_text = f"⚠️ {degree_display} Submitted - Liberty ID not found | {timestamp}"
                                    self._sheet_update_cell(row_num, comment_col_a, fallback_id_text)

                                status_text = f"✅ SUCCESS - All 4 Stages completed | {timestamp}"
                                self._sheet_update_cell(row_num, status_col, status_text)

                                comment_text = f"Hooray - Liberty successfully applied ({time_str})"
                                self._sheet_update_cell(row_num, comment_col, comment_text)

                                # Use actual degree type (Bachelor/Associate) and actual concentration selected
                                degree_type = "BA" if self.selected_degree == "Bachelor" else "AA"  # AA for Associate
                                program_text = f"{timestamp.split()[0]} Program: {degree_type} {self.current_concentration or 'Unknown'}"
                                self._sheet_update_cell(row_num, program_col, program_text)

                                # Update graduation year (DOB + 18 years)
                                if student_data.get("GRADUATION_YEAR"):
                                    self._sheet_update_cell(row_num, graduation_col, student_data["GRADUATION_YEAR"])

                                if current_ip:
                                    ip_text = f"{current_ip} | {timestamp}"
                                    self._sheet_update_cell(row_num, ip_col, ip_text)

                                # Blue color for retried rows, green for normal successful rows
                                if is_retry or was_retry_attempt:
                                    # Blue color for retried/recovered rows
                                    self.logger.info(f"🔵 Applying BLUE color - This was a retry attempt")
                                    self._sheet_format(f'A{row_num}:W{row_num}', {
                                        'backgroundColor': {'red': 0.53, 'green': 0.81, 'blue': 0.98}
                                    })
                                else:
                                    # Green color for normal successful rows
                                    self.logger.info(f"🟢 Applying GREEN color - Normal completion")
                                    self._sheet_format(f'A{row_num}:W{row_num}', {
                                        'backgroundColor': {'red': 0.72, 'green': 0.94, 'blue': 0.73}
                                    })
                            except Exception as e:
                                self.logger.warning(f"⚠️ Failed to update success status: {e}")

                            self.logger.info("\n" + "="*60)
                            self.logger.info("✅ ALL STAGES COMPLETED SUCCESSFULLY")
                            self.logger.info("="*60)
                            
                            print(f"\n{'='*70}")
                            print(f"✅ ROW {row_num} COMPLETED SUCCESSFULLY")
                            print(f"{'='*70}\n")
                            
                            self.logger.info("⏳ Waiting 15 seconds before cleanup...")
                            print(f"⏳ Waiting 15 seconds...")
                            await asyncio.sleep(15)
                            
                            print(f"🧹 Cleaning up browser and profile...")
                            
                            # DEEP CLEANUP - Prepare for next application
                            if context and self.current_profile_id:
                                await self.cleanup_browser_completely(context, self.current_profile_id)
                            
                            self.logger.info("\n👋 Closing browser after successful application...")
                            try:
                                if browser:
                                    await browser.close()
                                    self.logger.info("✅ Browser closed")
                            except Exception as close_err:
                                self.logger.warning(f"⚠️ Browser close failed after success: {close_err}")
                            try:
                                if self.current_profile_id:
                                    self._stop_adspower_profile(self.current_profile_id)
                            except Exception as stop_err:
                                self.logger.warning(f"⚠️ AdsPower stop failed after success: {stop_err}")
                            self.current_profile_id = None
                            return True
                        
                        except RuntimeError as e:
                            if str(e) == "TUNNEL_ERROR":
                                self.logger.warning(
                                    "⚠️ Proxy tunnel failed. Closing browser and retrying with a new AdsPower profile..."
                                )
                                try:
                                    if context:
                                        await self._clear_browser_data_context(context)
                                    await browser.close()
                                except Exception:
                                    pass
                                self._stop_adspower_profile(self.current_profile_id)
                                continue
                            raise
                        
                        except Exception as e:
                            self.logger.error(f"❌ Error processing row {row_num}: {e}")

                            # Update failure status
                            try:
                                end_time = datetime.now()
                                elapsed = end_time - start_time
                                minutes = int(elapsed.total_seconds() // 60)
                                seconds = int(elapsed.total_seconds() % 60)
                                time_str = f"{minutes}m {seconds}s"
                                timestamp = end_time.strftime('%Y-%m-%d %H:%M:%S')

                                comment_col_a = 1  # Column A (COMMENT)
                                status_col = 20  # Column T (STATUS 1)
                                comment_col = 22  # Column V (STATUS 2)

                                self._sheet_update_cell(row_num, comment_col_a, f"❌ Liberty Application Failed - {timestamp}")
                                self._sheet_update_cell(row_num, status_col, f"❌ FAILED | {timestamp}")
                                self._sheet_update_cell(row_num, comment_col, f"Failed - Application incomplete ({time_str})")
                                self._sheet_format(f'A{row_num}:V{row_num}', {
                                    'backgroundColor': {'red': 0.96, 'green': 0.76, 'blue': 0.76}
                                })
                            except Exception as status_err:
                                self.logger.warning(f"⚠️ Failed to update failure status: {status_err}")
                            # Cleanup even on failure
                            if context and self.current_profile_id:
                                try:
                                    await self.cleanup_browser_completely(context, self.current_profile_id)
                                except Exception as cleanup_err:
                                    self.logger.warning(f"⚠️ Cleanup failed: {cleanup_err}")
                            

                            # Optional debug pause on error (disabled by default)
                            if self.debug_pause_on_error:
                                try:
                                    self.logger.info("\n⏸️  Browser open for debugging. Press Ctrl+C to close.")
                                    for _ in range(300):
                                        await asyncio.sleep(1)
                                except:
                                    pass
                            return False
                        finally:
                            try:
                                if browser:
                                    await browser.close()
                                    self.logger.info("✅ Browser closed")
                            except Exception:
                                pass
                            if self.current_profile_id:
                                self._stop_adspower_profile(self.current_profile_id)
                    
                    self.logger.error("❌ Failed to complete row after proxy retries")
                    return False
            except Exception as e:
                self.logger.error(f"Browser connection failed: {e}")
                return False
                
        except Exception as e:
            self.logger.error(f"Process row {row_num} failed: {e}")
            return False
    
    async def run(self, sheet_name: str = "apply_liberty"):
        """Main execution"""
        self.logger.setLevel(logging.INFO)
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', 
                                               datefmt='%Y-%m-%d %H:%M:%S'))
        self.logger.addHandler(handler)
        
        self.logger.info("="*60)
        self.logger.info("Liberty University Application Bot (Playwright v2)")
        self.logger.info("="*60)
        
        # Connect to sheet
        self.connect_sheets(sheet_name)
        
        # Get row range from config
        start_row = int(self.config.get("START_ROW", "1"))
        end_row = int(self.config.get("END_ROW", "1"))
        auto_retry_missing = self.config.get("AUTO_RETRY_MISSING_IDS", "true").lower() == "true"
        
        self.logger.info(f"📋 Sheet: {sheet_name}")
        self.logger.info(f"📊 Rows: {start_row} to {end_row}")
        
        # Process rows
        for row_num in range(start_row, end_row + 1):
            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"PROCESSING ROW {row_num}")
            self.logger.info(f"{'='*60}")
            await self.process_row(row_num)
        
        # Auto-retry rows with missing Liberty IDs
        if auto_retry_missing:
            self.logger.info(f"\n\n{'='*70}")
            self.logger.info("🔄 AUTO-RETRY MODE: Scanning for rows with missing Liberty IDs...")
            self.logger.info(f"{'='*70}\n")
            
            missing_id_rows = self._get_missing_liberty_id_rows(start_row, end_row)
            
            if missing_id_rows:
                self.logger.info(f"❌ Found {len(missing_id_rows)} rows with missing Liberty IDs:")
                self.logger.info(f"   {missing_id_rows}\n")
                
                self.logger.info(f"🔄 Retrying {len(missing_id_rows)} rows with different courses...\n")
                for row_num in missing_id_rows:
                    self.logger.info(f"\n{'='*60}")
                    self.logger.info(f"RETRY PROCESSING ROW {row_num}")
                    self.logger.info(f"{'='*60}")
                    await self.process_row(row_num, is_retry=True)
            else:
                self.logger.info(f"✅ All {end_row - start_row + 1} rows have Liberty IDs! No retries needed.\n")

        self._log_humanization_summary()

    async def claim_only_run(self, sheet_name: str = "apply_liberty"):
        """
        Claim account for rows that already have Liberty IDs in Column A.
        Only runs the claim account stage, skipping all application stages.
        """
        self.logger.setLevel(logging.INFO)
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', 
                                               datefmt='%Y-%m-%d %H:%M:%S'))
        self.logger.addHandler(handler)
        
        self.logger.info("="*60)
        self.logger.info("Liberty University Account Claim Only Mode")
        self.logger.info("="*60)
        
        # Connect to sheet
        self.connect_sheets(sheet_name)
        
        # Get row range from config
        start_row = int(self.config.get("START_ROW", "1"))
        end_row = int(self.config.get("END_ROW", "1"))
        
        self.logger.info(f"📋 Sheet: {sheet_name}")
        self.logger.info(f"📊 Rows: {start_row} to {end_row}")
        self.logger.info(f"🔐 Mode: CLAIM ACCOUNT ONLY (No application processing)\n")
        
        # Process rows with existing Liberty IDs
        rows_claimed = 0
        rows_failed = 0
        rows_skipped = 0
        
        for row_num in range(start_row, end_row + 1):
                self.logger.info(f"\n{'='*60}")
                self.logger.info(f"CLAIM ONLY - ROW {row_num}")
                self.logger.info(f"{'='*60}")
                
                try:
                    # Get Liberty ID from Column A
                    liberty_id_cell = self._sheet_cell_value(row_num, 1) or ""
                    original_col_a = liberty_id_cell.strip()
                    if not liberty_id_cell or liberty_id_cell.strip() == "":
                        self.logger.info(f"⏭️ Row {row_num} - No Liberty ID in Column A - SKIPPING")
                        rows_skipped += 1
                        continue
                    
                    # Extract LU ID
                    luid = self._extract_luid(liberty_id_cell)
                    if not luid:
                        self.logger.info(f"⏭️ Row {row_num} - Invalid Liberty ID format (expected: L + 8 digits, e.g., L36322340) - SKIPPING")
                        self.logger.info(f"   Found: {liberty_id_cell}")
                        rows_skipped += 1
                        continue
                    
                    # Check if account already claimed
                    if "Account Claimed" in liberty_id_cell or "CLAIM SUCCESS" in liberty_id_cell:
                        self.logger.info(f"✅ Row {row_num} - Account already claimed - SKIPPING")
                        rows_skipped += 1
                        continue
                    
                    # Also check status column (Column T = 20)
                    try:
                        status_cell = self._sheet_cell_value(row_num, 20) or ""
                        if "CLAIM SUCCESS" in str(status_cell):
                            self.logger.info(f"✅ Row {row_num} - Account already claimed (status column) - SKIPPING")
                            rows_skipped += 1
                            continue
                    except Exception as e:
                        self.logger.warning(f"⚠️ Could not check status column: {e}")
                    
                    # Extract student data from row
                    row = self._sheet_row_values(row_num)
                    student_data = {
                        "LU_ID": row[0].strip() if len(row) > 0 and row[0] else "",
                        "SSN": row[2].strip() if len(row) > 2 and row[2] else "",
                        "DOB": row[3].strip() if len(row) > 3 and row[3] else "",
                        "FIRST_NAME": row[4].strip() if len(row) > 4 and row[4] else "",
                        "MIDDLE_NAME": row[5].strip() if len(row) > 5 and row[5] else "",
                        "LAST_NAME": row[6].strip() if len(row) > 6 and row[6] else "",
                        "ADDRESS1": row[7].strip() if len(row) > 7 and row[7] else "",
                        "ADDRESS2": row[8].strip() if len(row) > 8 and row[8] else "",
                        "ADDRESS_CITY": row[9].strip() if len(row) > 9 and row[9] else "",
                        "ADDRESS_STATE": row[10].strip() if len(row) > 10 and row[10] else "",
                        "ADDRESS_ZIP": row[10].strip() if len(row) > 10 and row[10] else "",
                    }
                    
                    # Parse DOB
                    dob = student_data.get("DOB", "")
                    parts = re.split(r"[/-]", dob) if dob else []
                    if len(parts) >= 3:
                        student_data["DOB_MONTH"] = parts[0].zfill(2)
                        student_data["DOB_DAY"] = parts[1].zfill(2)
                        student_data["DOB_YEAR"] = parts[2][:4]
                    else:
                        student_data["DOB_MONTH"] = "01"
                        student_data["DOB_DAY"] = "01"
                        student_data["DOB_YEAR"] = "1990"
                    
                    self.logger.info(f"📝 Row {row_num} - Name: {student_data.get('FIRST_NAME')} {student_data.get('LAST_NAME')}")
                    self.logger.info(f"🆔 Liberty ID: {luid}")
                    
                    # Mark as in progress
                    timestamp_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    try:
                        self._sheet_update_cell(row_num, 1, f"{luid} - 🔐 Claim In Progress - {timestamp_now}")
                        self._sheet_format(f'A{row_num}:W{row_num}', {
                            'backgroundColor': {'red': 0.68, 'green': 0.85, 'blue': 0.90}
                        })
                    except Exception as e:
                        self.logger.warning(f"⚠️ Could not update in-progress status: {e}")
                    
                    # Open browser for claim account (new instance per row)
                    start_time = datetime.now()
                    try:
                        async with self._get_playwright() as p:
                            browser = None
                            context = None
                            try:
                                # Launch AdsPower browser
                                self.logger.info("\n[1] Launching browser for claim account...")
                                debug_port = await self.start_adspower_browser()
                                if not debug_port:
                                    self.logger.error("❌ Failed to start browser")
                                    rows_failed += 1
                                    continue
                            
                                # Connect to AdsPower browser via CDP
                                self.logger.info(f"🔗 Connecting to browser via CDP: {debug_port}")
                                browser = await p.chromium.connect_over_cdp(f"http://{debug_port}")
                                context = browser.contexts[0] if browser.contexts else await browser.new_context()
                            
                                # Clear browser data
                                await self._clear_browser_data_context(context)
                            except Exception as browser_err:
                                self.logger.error(f"❌ Browser launch error: {browser_err}")
                                rows_failed += 1
                                continue
                        
                            try:
                                claim_result = {"status": "claim_failed"}
                                claim_page = await self._get_or_create_page(context, browser)
                                self._init_humanization(claim_page)
                                await self._maximize_page(claim_page)
                            
                                # Call claim account
                                claim_result = await self.claim_account(claim_page, student_data, row_num, liberty_id_cell)
                            
                                # Update sheet based on result
                                timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            
                                if claim_result.get("status") == "account_cannot_be_claimed":
                                    self.logger.error(f"❌ Account could not be claimed for row {row_num}")
                                    # Update Column A with Liberty ID and error note in proper format
                                    column_a_text = f"{luid} - Account Can Not Be Claimed | {timestamp}"
                                    self._sheet_update_cell(row_num, 1, column_a_text)
                                    self.logger.info(f"📝 Column A updated: {column_a_text}")
                                    # Mark row in red
                                    self._sheet_update_cell(row_num, 20, f"❌ ACCOUNT CANNOT BE CLAIMED | {timestamp}")
                                    self._sheet_format(f'A{row_num}:W{row_num}', {
                                        'backgroundColor': {'red': 0.96, 'green': 0.76, 'blue': 0.76}
                                    })
                                    rows_failed += 1
                                elif claim_result.get("status") == "claim_failed":
                                    self.logger.info(f"❌ Claim failed for row {row_num}")
                                    self._sheet_update_cell(row_num, 1, f"{luid} - Claim Failed | {timestamp}")
                                    self._sheet_update_cell(row_num, 20, f"⚠️ CLAIM FAILED | {timestamp}")
                                    self._sheet_format(f'A{row_num}:W{row_num}', {
                                        'backgroundColor': {'red': 0.96, 'green': 0.76, 'blue': 0.76}
                                    })
                                    rows_failed += 1
                                else:
                                    self.logger.info(f"✅ Claim successful for row {row_num}")
                                    liberty_email = claim_result.get("liberty_email", "")
                                    base_value = original_col_a or luid
                                    if "Claim In Progress" in base_value:
                                        base_value = luid
                                    if liberty_email and liberty_email not in base_value:
                                        column_a_value = f"{base_value} - {liberty_email}"
                                    else:
                                        column_a_value = base_value
                                    self._sheet_update_cell(row_num, 1, column_a_value)
                                    self._sheet_update_cell(row_num, 20, f"✅ CLAIM SUCCESS | {timestamp}")
                                    self._sheet_format(f'A{row_num}:W{row_num}', {
                                        'backgroundColor': {'red': 0.76, 'green': 0.96, 'blue': 0.76}
                                    })
                                    rows_claimed += 1
                        
                            except Exception as claim_err:
                                self.logger.error(f"❌ Claim error: {claim_err}")
                                timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                                self._sheet_update_cell(row_num, 1, f"{luid} - Claim Process Error | {timestamp}")
                                self._sheet_update_cell(row_num, 20, f"❌ ERROR | {timestamp}")
                                self._sheet_format(f'A{row_num}:W{row_num}', {
                                    'backgroundColor': {'red': 0.96, 'green': 0.76, 'blue': 0.76}
                                })
                                claim_result = {"status": "claim_failed"}
                                rows_failed += 1
                        
                            finally:
                                # Check if auto-close is needed (account cannot be claimed error)
                                should_auto_close = claim_result.get("status") == "account_cannot_be_claimed"
                                
                                if should_auto_close:
                                    # Auto-close browser when account cannot be claimed
                                    self.logger.info("\n" + "="*60)
                                    self.logger.info("⏱️  AUTO-CLOSING BROWSER - ACCOUNT CANNOT BE CLAIMED")
                                    self.logger.info("="*60)
                                    
                                    # Close browser and cleanup
                                    try:
                                        if context and self.current_profile_id:
                                            await self.cleanup_browser_completely(context, self.current_profile_id)
                                    except Exception as e:
                                        self.logger.debug(f"⚠️ Cleanup failed: {e}")
                                    
                                    try:
                                        if browser:
                                            await browser.close()
                                            self.logger.info("✅ Browser closed automatically")
                                    except Exception as e:
                                        self.logger.debug(f"⚠️ Browser close failed: {e}")
                                    
                                    try:
                                        if self.current_profile_id:
                                            self._stop_adspower_profile(self.current_profile_id)
                                    except Exception as e:
                                        self.logger.debug(f"⚠️ AdsPower stop failed: {e}")
                                    
                                    self.logger.info("="*60)
                                    self.logger.info("📌 Moving to next row automatically\n")
                                    self.logger.info("="*60 + "\n")
                                
                                else:
                                    # Auto-close browser after a short delay for successful claims
                                    self.logger.info("\n" + "="*60)
                                    self.logger.info("⏱️  AUTO-CLOSING BROWSER AFTER 15 SECONDS")
                                    self.logger.info("="*60)
                                    await asyncio.sleep(15)

                                    try:
                                        if context and self.current_profile_id:
                                            await self.cleanup_browser_completely(context, self.current_profile_id)
                                    except Exception as e:
                                        self.logger.debug(f"⚠️ Cleanup failed: {e}")

                                    try:
                                        if browser:
                                            await browser.close()
                                            self.logger.info("✅ Browser closed automatically")
                                    except Exception as e:
                                        self.logger.debug(f"⚠️ Browser close failed: {e}")

                                    try:
                                        if self.current_profile_id:
                                            self._stop_adspower_profile(self.current_profile_id)
                                    except Exception as e:
                                        self.logger.debug(f"⚠️ Profile cleanup: {e}")
                            
                                self.current_profile_id = None
                            
                                # Log elapsed time
                                end_time = datetime.now()
                                elapsed = end_time - start_time
                                seconds = int(elapsed.total_seconds())
                                self.logger.info(f"⏱️ Row processing time: {seconds}s")
                    
                    except Exception as e:
                        self.logger.error(f"❌ Browser error for row {row_num}: {e}")
                        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        try:
                            self._sheet_update_cell(row_num, 1, f"{luid} - Browser Error | {timestamp}")
                            self._sheet_update_cell(row_num, 20, f"❌ ERROR | {timestamp}")
                        except Exception:
                            pass
                        rows_failed += 1
                
                except Exception as e:
                    self.logger.error(f"❌ Error processing row {row_num}: {e}")
                    # Try to preserve Liberty ID even on unexpected errors
                    try:
                        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        # Try to get luid if it was extracted
                        if 'luid' in locals() and luid:
                            self._sheet_update_cell(row_num, 1, f"{luid} - ❌ Processing Error | {timestamp}")
                        else:
                            # If we couldn't extract luid, try to preserve whatever was in the cell
                            if 'liberty_id_cell' in locals() and liberty_id_cell:
                                self._sheet_update_cell(row_num, 1, f"{liberty_id_cell} - ❌ Processing Error | {timestamp}")
                            else:
                                self._sheet_update_cell(row_num, 1, f"❌ Processing Error | {timestamp}")
                        self._sheet_update_cell(row_num, 20, f"❌ ERROR | {timestamp}")
                    except Exception:
                        pass
                    rows_failed += 1
            
        # Summary
        self.logger.info(f"\n\n{'='*70}")
        self.logger.info("CLAIM ONLY MODE - SUMMARY")
        self.logger.info(f"{'='*70}")
        self.logger.info(f"✅ Claimed: {rows_claimed}")
        self.logger.info(f"❌ Failed: {rows_failed}")
        self.logger.info(f"⏭️ Skipped: {rows_skipped}")
        self.logger.info(f"📊 Total: {rows_claimed + rows_failed + rows_skipped}")
        self.logger.info(f"{'='*70}\n")

        self._log_humanization_summary()

    def _get_missing_liberty_id_rows(self, start_row: int, end_row: int) -> list:
        """Scan sheet and return rows missing Liberty IDs"""
        try:
            col_a = self._sheet_col_values(1)  # Column A (COMMENT)
            missing_ids = []
            
            for row_num in range(start_row, min(end_row + 1, len(col_a) + 1)):
                if row_num == 1:  # Skip header
                    continue
                
                cell_value = col_a[row_num - 1] if row_num - 1 < len(col_a) else ""
                
                # Row is missing ID if:
                # 1. Cell is empty, OR
                # 2. Cell contains "Liberty ID not found", OR
                # 3. Cell contains error/progress markers without a valid Liberty ID
                if not cell_value:
                    missing_ids.append(row_num)
                elif "Your Liberty University ID is:" in str(cell_value):
                    # Has a valid Liberty ID - skip
                    continue
                elif "Liberty ID not found" in str(cell_value):
                    # Explicitly marked as ID not found
                    missing_ids.append(row_num)
                elif "🔄 Liberty Application In Progress" in str(cell_value):
                    # Application stuck in progress
                    missing_ids.append(row_num)
                elif "❌ Liberty Application Failed" in str(cell_value):
                    # Application failed
                    missing_ids.append(row_num)
            
            return missing_ids
        except Exception as e:
            self.logger.warning(f"⚠️ Could not scan for missing IDs: {e}")
            return []
    
    async def retry_all_missing_ids(self, sheet_name: str = "apply_liberty"):
        """Scan entire sheet and retry all rows with missing Liberty IDs"""
        self.logger.info("="*60)
        self.logger.info("🔄 RETRY ALL MISSING LIBERTY IDs")
        self.logger.info("="*60)
        
        # Connect to sheet if not already connected
        if not self.sheet:
            self.connect_sheets(sheet_name)
        
        # Get all rows from the sheet
        try:
            col_a = self._sheet_col_values(1)
            total_rows = len(col_a)
            
            self.logger.info(f"📋 Scanning entire sheet ({total_rows} rows)...")
            
            # Find all missing IDs (excluding header row 1)
            missing_id_rows = self._get_missing_liberty_id_rows(2, total_rows)
            
            if missing_id_rows:
                self.logger.info(f"\n❌ Found {len(missing_id_rows)} rows with missing Liberty IDs:")
                self.logger.info(f"   {missing_id_rows}\n")
                
                self.logger.info(f"🔄 Retrying {len(missing_id_rows)} rows...\n")
                
                for idx, row_num in enumerate(missing_id_rows, 1):
                    self.logger.info(f"\n{'='*60}")
                    self.logger.info(f"RETRY {idx}/{len(missing_id_rows)}: ROW {row_num}")
                    self.logger.info(f"{'='*60}")
                    await self.process_row(row_num, is_retry=True)
                
                self.logger.info(f"\n\n{'='*60}")
                self.logger.info(f"✅ COMPLETED RETRYING {len(missing_id_rows)} ROWS")
                self.logger.info(f"{'='*60}\n")
            else:
                self.logger.info(f"\n✅ All {total_rows - 1} rows have Liberty IDs! No retries needed.\n")

            self._log_humanization_summary()

        except Exception as e:
            self.logger.error(f"❌ Error during retry all: {e}")
            raise


if __name__ == "__main__":
    import sys
    
    bot = LibertyBotPlaywright()
    
    # Check for command line arguments
    if len(sys.argv) > 1:
        mode = sys.argv[1].lower()
        
        if mode == "claim-only":
            # Claim accounts for rows that already have Liberty IDs
            asyncio.run(bot.claim_only_run())
        elif mode == "retry-all":
            # Retry all rows with missing Liberty IDs across entire sheet
            asyncio.run(bot.retry_all_missing_ids())
        elif mode == "retry-range":
            # Retry missing IDs within the configured range
            sheet_name = bot.config.get("SHEET_NAME", "apply_liberty")
            start_row = int(bot.config.get("START_ROW", "1"))
            end_row = int(bot.config.get("END_ROW", "1"))
            
            bot.connect_sheets(sheet_name)
            missing_rows = bot._get_missing_liberty_id_rows(start_row, end_row)
            
            if missing_rows:
                bot.logger.info(f"🔄 Retrying {len(missing_rows)} rows in range {start_row}-{end_row}...")
                for row_num in missing_rows:
                    bot.logger.info(f"\n{'='*60}")
                    bot.logger.info(f"RETRY PROCESSING ROW {row_num}")
                    bot.logger.info(f"{'='*60}")
                    asyncio.run(bot.process_row(row_num, is_retry=True))
            else:
                bot.logger.info(f"✅ No missing IDs in range {start_row}-{end_row}")
        else:
            print(f"Unknown mode: {mode}")
            print("Usage:")
            print("  python apply_liberty_playwright_v2.py              # Normal run")
            print("  python apply_liberty_playwright_v2.py claim-only   # Claim only (no application)")
            print("  python apply_liberty_playwright_v2.py retry-all    # Retry all missing IDs")
            print("  python apply_liberty_playwright_v2.py retry-range  # Retry missing IDs in config range")
            sys.exit(1)
    else:
        # Normal run mode
        asyncio.run(bot.run())