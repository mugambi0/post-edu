#!/usr/bin/env python3
"""
Interactive launcher for the Post University bot.
Lets you run rows without opening VS Code.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

PROJECT_DIR = Path(__file__).parent
CONFIG_FILE = PROJECT_DIR / "config_post.txt"
BOT_SCRIPT = PROJECT_DIR / "apply_post_playwright.py"


def clear_screen() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def read_config() -> dict[str, str]:
    config: dict[str, str] = {}
    if not CONFIG_FILE.exists():
        return config

    with CONFIG_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                config[key.strip()] = value.strip()
    return config


def write_config_value(key: str, value: str) -> None:
    if not CONFIG_FILE.exists():
        return

    lines = CONFIG_FILE.read_text(encoding="utf-8").splitlines(keepends=True)
    updated = False
    output_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            existing_key = stripped.split("=", 1)[0].strip()
            if existing_key == key:
                output_lines.append(f"{key}={value}\n")
                updated = True
            else:
                output_lines.append(line)
        else:
            output_lines.append(line)

    if not updated:
        output_lines.append(f"{key}={value}\n")

    CONFIG_FILE.write_text("".join(output_lines), encoding="utf-8")


def parse_int(value: str, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def validate_row_value(value: str) -> int | None:
    value = value.strip()
    if not re.fullmatch(r"\d+", value):
        return None
    row = int(value)
    if row < 1:
        return None
    return row


def get_adspower_hint(config: dict[str, str]) -> str:
    api_url = config.get("ADSPOWER_API_URL", "http://127.0.0.1:50325").strip()
    parsed = urlparse(api_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 50325
    return f"AdsPower API: {host}:{port}"


def print_header(config: dict[str, str]) -> None:
    clear_screen()
    print("=" * 66)
    print("  POST UNIVERSITY BOT - INTERACTIVE LAUNCHER")
    print("=" * 66)
    print()

    start_row = parse_int(config.get("START_ROW", "2"), 2)
    end_row = parse_int(config.get("END_ROW", "100"), 100)
    sheet_name = config.get("SHEET_NAME", "Bot - Post")
    print(f"Current sheet: {sheet_name}")
    print(f"Current rows : {start_row} to {end_row}")
    print(get_adspower_hint(config))
    print()


def run_bot(start_row: int, end_row: int) -> int:
    cmd = [
        sys.executable,
        "-u",
        str(BOT_SCRIPT),
        "--config",
        str(CONFIG_FILE),
        "--start",
        str(start_row),
        "--end",
        str(end_row),
    ]

    print()
    print("Starting bot...")
    print(" ".join(cmd))
    print("-" * 66)

    try:
        result = subprocess.run(cmd, cwd=str(PROJECT_DIR))
        print("-" * 66)
        if result.returncode == 0:
            print("Bot completed successfully.")
        else:
            print(f"Bot exited with code {result.returncode}.")
        return result.returncode
    except KeyboardInterrupt:
        print("\nRun interrupted by user.")
        return 130


def prompt_rows(default_start: int, default_end: int) -> tuple[int, int] | None:
    start_raw = input(f"Start row [{default_start}]: ").strip() or str(default_start)
    end_raw = input(f"End row   [{default_end}]: ").strip() or str(default_end)

    start_row = validate_row_value(start_raw)
    end_row = validate_row_value(end_raw)

    if start_row is None or end_row is None:
        print("Invalid row input. Use positive integers only.")
        input("Press Enter to continue...")
        return None

    if end_row < start_row:
        print("End row must be greater than or equal to start row.")
        input("Press Enter to continue...")
        return None

    return start_row, end_row


def main() -> int:
    if not BOT_SCRIPT.exists():
        print(f"Error: {BOT_SCRIPT.name} not found.")
        return 1

    if not CONFIG_FILE.exists():
        print(f"Error: {CONFIG_FILE.name} not found.")
        return 1

    while True:
        config = read_config()
        print_header(config)

        print("Options:")
        print("  [1] Run with current config rows")
        print("  [2] Run one specific row")
        print("  [3] Run a custom row range")
        print("  [4] Update START_ROW and END_ROW in config_post.txt")
        print("  [5] Open config_post.txt in Notepad")
        print("  [Q] Quit")
        print()

        choice = input("Select option: ").strip().upper()

        default_start = parse_int(config.get("START_ROW", "2"), 2)
        default_end = parse_int(config.get("END_ROW", "100"), 100)

        if choice == "1":
            run_bot(default_start, default_end)
            input("\nPress Enter to continue...")

        elif choice == "2":
            one_row_raw = input(f"Row number [{default_start}]: ").strip() or str(default_start)
            one_row = validate_row_value(one_row_raw)
            if one_row is None:
                print("Invalid row input. Use a positive integer.")
                input("Press Enter to continue...")
                continue
            run_bot(one_row, one_row)
            input("\nPress Enter to continue...")

        elif choice == "3":
            rows = prompt_rows(default_start, default_end)
            if rows is None:
                continue
            start_row, end_row = rows
            run_bot(start_row, end_row)
            input("\nPress Enter to continue...")

        elif choice == "4":
            rows = prompt_rows(default_start, default_end)
            if rows is None:
                continue
            start_row, end_row = rows
            write_config_value("START_ROW", str(start_row))
            write_config_value("END_ROW", str(end_row))
            print(f"Updated config_post.txt rows to {start_row} to {end_row}.")
            input("Press Enter to continue...")

        elif choice == "5":
            subprocess.run(["notepad", str(CONFIG_FILE)])

        elif choice == "Q":
            print("Goodbye.")
            return 0

        else:
            print("Invalid option.")
            input("Press Enter to continue...")


if __name__ == "__main__":
    raise SystemExit(main())
