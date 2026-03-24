#!/usr/bin/env python3
"""
Retry only rows that are missing Liberty IDs within the configured range.
"""

import logging
import time

from gspread.exceptions import APIError
from apply_liberty_playwright_v2 import LibertyBotPlaywright


def _configure_logger(logger: logging.Logger) -> None:
    logger.setLevel(logging.INFO)
    if not any(isinstance(h, logging.StreamHandler) for h in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s - %(levelname)s - %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )
        logger.addHandler(handler)


def _run_retry() -> None:
    bot = LibertyBotPlaywright()
    _configure_logger(bot.logger)

    sheet_name = bot.config.get("SHEET_NAME", "apply_liberty")
    start_row = int(bot.config.get("START_ROW", "1"))
    end_row = int(bot.config.get("END_ROW", "1"))

    bot.logger.info("=" * 60)
    bot.logger.info("Liberty Bot - Retry Missing Liberty IDs")
    bot.logger.info("=" * 60)
    bot.logger.info(f"📋 Sheet: {sheet_name}")
    bot.logger.info(f"📊 Scan range: {start_row} to {end_row}")

    bot.connect_sheets(sheet_name)
    missing_rows = bot._get_missing_liberty_id_rows(start_row, end_row)

    if not missing_rows:
        bot.logger.info("✅ No rows missing Liberty IDs in this range.")
        return

    bot.logger.info(f"❌ Found {len(missing_rows)} rows missing Liberty IDs:")
    bot.logger.info(f"   {missing_rows}")
    bot.logger.info("🔄 Retrying missing rows now...\n")

    for row_num in missing_rows:
        bot.logger.info("\n" + "=" * 60)
        bot.logger.info(f"RETRY PROCESSING ROW {row_num}")
        bot.logger.info("=" * 60)
        bot.process_row(row_num, is_retry=True)


def main() -> None:
    try:
        _run_retry()
    except APIError as e:
        if "429" not in str(e):
            raise
        wait_seconds = 120
        print(f"⚠️ Quota exceeded (429). Waiting {wait_seconds}s and retrying once...")
        time.sleep(wait_seconds)
        _run_retry()


if __name__ == "__main__":
    main()
