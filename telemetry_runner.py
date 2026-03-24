import asyncio
import json
import os
from datetime import datetime
from pathlib import Path

from playwright.async_api import async_playwright


async def run():
    base_dir = Path(__file__).resolve().parent
    telemetry_path = base_dir / "bot_telemetry_test.html"
    if not telemetry_path.exists():
        raise FileNotFoundError("bot_telemetry_test.html not found")

    output_dir = base_dir / "telemetry"
    output_dir.mkdir(exist_ok=True)

    url = telemetry_path.as_uri()
    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"telemetry_{now}.json"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()

        await page.goto(url, wait_until="domcontentloaded")

        # Collect a snapshot of key signals from the page.
        signals = await page.evaluate(
            """
            () => ({
                webdriver: navigator.webdriver,
                platform: navigator.platform,
                language: navigator.language,
                languages: navigator.languages,
                userAgent: navigator.userAgent,
                timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
                screen: `${screen.width}x${screen.height}`,
                viewport: `${window.innerWidth}x${window.innerHeight}`,
            })
            """
        )

        payload = {
            "captured_at": datetime.now().isoformat(),
            "signals": signals,
        }

        with output_file.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

        print(f"Telemetry saved to: {output_file}")

        await context.close()
        await browser.close()


if __name__ == "__main__":
    asyncio.run(run())
