"""
Ulo — WhatsApp One-Time Login Setup
Run this ONCE on your host machine (NOT inside Docker) to scan the QR code.
Saves the session so the Docker container can reuse it silently afterward.
"""

import asyncio
import os
from playwright.async_api import async_playwright

SESSION_DIR = os.path.join(os.path.dirname(__file__), "fastapi_service", "session_data")
SESSION_FILE = os.path.join(SESSION_DIR, "whatsapp_session.json")


async def main():
    os.makedirs(SESSION_DIR, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()

        print("Opening WhatsApp Web... a browser window should appear.")
        await page.goto("https://web.whatsapp.com")

        print("\n--- ACTION NEEDED ---")
        print("On your phone: WhatsApp -> Settings -> Linked Devices -> Link a Device")
        print("Scan the QR code shown in the browser window.")
        input("Press Enter once you can see your WhatsApp chats loaded... ")

        await context.storage_state(path=SESSION_FILE)
        print(f"\nSession saved to: {SESSION_FILE}")
        print("You can now close the browser window. Setup complete!")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
