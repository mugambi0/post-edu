"""
Humanization wrapper for humanization-playwright library integration.
Provides unified interface for human-like interactions with the bot.
"""

import time
import random
import logging
from typing import Optional, Tuple, Callable, Any
from humanization.core import Humanization, HumanizationConfig

logger = logging.getLogger("HumanizationWrapper")


class HumanizationManager:
    """Manages humanized interactions using humanization-playwright library"""

    def __init__(self, humanization_instance: Optional[Humanization] = None):
        """
        Initialize humanization manager.
        
        Args:
            humanization_instance: Existing Humanization instance, or None to create default config
        """
        self.humanization = humanization_instance
        self.page = humanization_instance.page if humanization_instance else None
        self.config = None
        self.stats = {
            "type_attempts": 0,
            "type_success": 0,
            "type_fallback": 0,
            "type_fail": 0,
            "click_attempts": 0,
            "click_success": 0,
            "click_fallback": 0,
            "click_fail": 0,
            "move_attempts": 0,
            "move_success": 0,
            "move_fallback": 0,
            "move_fail": 0,
            "scroll_attempts": 0,
            "scroll_success": 0,
            "scroll_fallback": 0,
            "scroll_fail": 0,
            "drag_attempts": 0,
            "drag_success": 0,
            "drag_fallback": 0,
            "drag_fail": 0,
            "wait_attempts": 0,
            "wait_success": 0,
            "wait_fallback": 0,
            "wait_fail": 0,
        }

    def _inc(self, key: str) -> None:
        self.stats[key] = self.stats.get(key, 0) + 1

    def get_summary(self) -> dict:
        return dict(self.stats)

    def create_config(
        self,
        fast: bool = False,
        humanize: bool = True,
        characters_per_minute: float = 400,
        backspace_cpm: float = 800,
        timeout: float = 10000,
        stealth_mode: bool = True
    ) -> HumanizationConfig:
        """Create humanization configuration with specified parameters"""
        self.config = HumanizationConfig(
            fast=fast,
            humanize=humanize,
            characters_per_minute=characters_per_minute,
            backspace_cpm=backspace_cpm,
            timeout=int(timeout),
            stealth_mode=stealth_mode
        )
        logger.info(f"✅ Humanization config created: CPM={characters_per_minute}, Stealth={stealth_mode}")
        return self.config

    async def type_humanized(self, locator, text: str, **kwargs):
        """
        Type text with human-like characteristics using the humanization library.
        
        Args:
            locator: Playwright locator object
            text: Text to type
            **kwargs: Additional parameters for humanization library
        """
        self._inc("type_attempts")
        if not self.humanization:
            logger.warning("⚠️ Humanization instance not available, using regular type()")
            self._inc("type_fallback")
            await locator.type(text)
            return

        try:
            logger.info(f"✍️ Typing humanized text: '{text[:50]}{'...' if len(text) > 50 else ''}'")
            await self.humanization.type_at(locator, text, **kwargs)
            logger.info(f"✅ Text typed successfully")
            self._inc("type_success")
        except Exception as e:
            logger.warning(f"⚠️ Humanized typing failed: {e}, falling back to regular type")
            self._inc("type_fallback")
            await locator.type(text)

    async def click_humanized(self, locator, **kwargs):
        """
        Click with human-like mouse movements.
        
        Args:
            locator: Playwright locator object
            **kwargs: Additional parameters for humanization library
        """
        self._inc("click_attempts")
        if not self.humanization:
            logger.warning("⚠️ Humanization instance not available, using regular click()")
            self._inc("click_fallback")
            await locator.click()
            return

        try:
            logger.info(f"🖱️ Clicking with human-like movement")
            await self.humanization.click_at(locator, **kwargs)
            logger.info(f"✅ Clicked successfully")
            self._inc("click_success")
        except Exception as e:
            logger.warning(f"⚠️ Humanized click failed: {e}, falling back to regular click")
            self._inc("click_fallback")
            await locator.click()

    async def move_mouse_humanized(self, locator, **kwargs):
        """
        Move mouse with human-like Bezier curve path.
        
        Args:
            locator: Playwright locator object
            **kwargs: Additional parameters for humanization library
        """
        self._inc("move_attempts")
        if not self.humanization:
            logger.warning("⚠️ Humanization instance not available, skipping mouse move")
            self._inc("move_fallback")
            return

        try:
            logger.info(f"↗️ Moving mouse with Bezier curve path")
            await self.humanization.move_to(locator, **kwargs)
            logger.info(f"✅ Mouse moved")
            self._inc("move_success")
        except Exception as e:
            logger.warning(f"⚠️ Humanized mouse move failed: {e}")
            self._inc("move_fail")

    async def scroll_humanized(self, delta_y: int = 500, **kwargs):
        """
        Scroll with human-like inertia.
        
        Args:
            delta_y: Pixels to scroll (positive = down, negative = up)
            **kwargs: Additional parameters for humanization library
        """
        self._inc("scroll_attempts")
        if not self.humanization:
            logger.warning("⚠️ Humanization instance not available, using regular scroll")
            self._inc("scroll_fallback")
            await self.page.mouse.wheel(0, delta_y)
            return

        try:
            direction = "down" if delta_y > 0 else "up"
            logger.info(f"📜 Scrolling {direction} with human-like inertia")
            await self.humanization.scroll_to(delta_y=delta_y, **kwargs)
            logger.info(f"✅ Scrolled successfully")
            self._inc("scroll_success")
        except Exception as e:
            logger.warning(f"⚠️ Humanized scroll failed: {e}, falling back to regular scroll")
            self._inc("scroll_fallback")
            await self.page.mouse.wheel(0, delta_y)

    async def drag_humanized(self, source_locator, target_locator, **kwargs):
        """
        Drag and drop with human-like motion.
        
        Args:
            source_locator: Element to drag
            target_locator: Target element to drop to
            **kwargs: Additional parameters for humanization library
        """
        self._inc("drag_attempts")
        if not self.humanization:
            logger.warning("⚠️ Humanization instance not available, using regular drag")
            self._inc("drag_fallback")
            await source_locator.drag_to(target_locator)
            return

        try:
            logger.info(f"🎯 Dragging with human-like motion")
            await self.humanization.drag_to(source_locator, target_locator, **kwargs)
            logger.info(f"✅ Drag-and-drop completed")
            self._inc("drag_success")
        except Exception as e:
            logger.warning(f"⚠️ Humanized drag failed: {e}, falling back to regular drag")
            self._inc("drag_fallback")
            await source_locator.drag_to(target_locator)

    async def human_wait(self, min_sec: float = 2, max_sec: float = 5):
        """
        Wait with random duration simulating human thinking/reading time.
        
        Args:
            min_sec: Minimum wait seconds
            max_sec: Maximum wait seconds
        """
        self._inc("wait_attempts")
        if not self.humanization:
            wait_time = random.uniform(min_sec, max_sec)
            logger.info(f"⏳ Waiting {wait_time:.1f}s (no humanization instance)")
            self._inc("wait_fallback")
            time.sleep(wait_time)
            return

        try:
            logger.info(f"⏳ Human-like pause ({min_sec:.1f}s - {max_sec:.1f}s)")
            await self.humanization.human_wait(min_sec=min_sec, max_sec=max_sec)
            logger.info(f"✅ Pause completed")
            self._inc("wait_success")
        except Exception as e:
            logger.warning(f"⚠️ Humanized wait failed: {e}, using regular wait")
            self._inc("wait_fallback")
            wait_time = random.uniform(min_sec, max_sec)
            time.sleep(wait_time)

    async def fill_form_humanized(self, page, form_fields: dict):
        """
        Fill multiple form fields with human-like behavior (with delays between fields).
        
        Args:
            page: Playwright page object
            form_fields: Dict of {selector: value} to fill
        """
        logger.info(f"📝 Filling form with {len(form_fields)} fields humanized")
        
        for selector, value in form_fields.items():
            try:
                locator = page.locator(selector)
                await locator.wait_for(state="visible", timeout=10000)
                
                # Type field
                await self.type_humanized(locator, str(value))
                
                # Human-like delay between fields
                await self.human_wait(min_sec=0.5, max_sec=1.2)
                
            except Exception as e:
                logger.warning(f"⚠️ Failed to fill field {selector}: {e}")

    async def select_dropdown_humanized(self, page, selector: str, value: str):
        """
        Select dropdown option with human-like interaction.
        
        Args:
            page: Playwright page object
            selector: Dropdown selector
            value: Option value to select
        """
        try:
            logger.info(f"🔽 Selecting dropdown option humanized: {value}")
            
            select_element = page.locator(selector)
            await select_element.wait_for(state="visible", timeout=10000)
            
            # Click to open dropdown (human-like)
            await self.click_humanized(select_element)
            
            # Wait for options to appear
            await self.human_wait(min_sec=0.3, max_sec=0.7)
            
            # Select the option
            await select_element.select_option(value)
            
            logger.info(f"✅ Dropdown option selected: {value}")
            
        except Exception as e:
            logger.warning(f"⚠️ Humanized dropdown select failed: {e}, using regular select")
            page.locator(selector).select_option(value)


def get_humanization_config(
    fast: bool = False,
    humanize: bool = True,
    typing_speed_cpm: float = 400,
) -> HumanizationConfig:
    """
    Create a standard humanization config for Liberty bot use.
    
    Args:
        fast: If True, use faster speeds for testing; if False, realistic human speeds
        humanize: Whether to add jitter, pauses, hesitations
        typing_speed_cpm: Characters per minute (400 = ~80-100ms per char)
    
    Returns:
        HumanizationConfig object
    """
    return HumanizationConfig(
        fast=fast,
        humanize=humanize,
        characters_per_minute=typing_speed_cpm,
        backspace_cpm=800,
        timeout=10000,
        stealth_mode=True
    )
