"""
Ulo — WhatsApp Module
Uses Playwright to control WhatsApp Web in a headless browser, reusing a
saved login session (created once via setup_whatsapp_login.py on the host).
"""

import os
from playwright.async_api import async_playwright

SESSION_FILE = "/app/session_data/whatsapp_session.json"


async def send_whatsapp_message(contact_name: str, message: str) -> dict:
    if not os.path.exists(SESSION_FILE):
        return {
            "success": False,
            "error": "No saved WhatsApp session found. Run setup_whatsapp_login.py "
                     "on your host machine first to scan the QR code.",
        }

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(storage_state=SESSION_FILE)
        page = await context.new_page()

        try:
            await page.goto("https://web.whatsapp.com", timeout=60000)
            await page.wait_for_selector('[aria-label="Chat list"]', timeout=30000)

            search_box = page.locator('[aria-label="Search input textbox"]')
            await search_box.click()
            await search_box.fill(contact_name)
            await page.wait_for_timeout(1500)

            first_result = page.locator('[aria-label="Search results"] >> div[role="listitem"]').first
            await first_result.click(timeout=10000)

            message_box = page.locator('[aria-label="Type a message"]')
            await message_box.click()
            await message_box.fill(message)
            await page.keyboard.press("Enter")
            await page.wait_for_timeout(1000)

            return {"success": True, "contact": contact_name, "message": message}

        except Exception as e:
            return {"success": False, "error": f"Something went wrong controlling WhatsApp Web: {str(e)}"}

        finally:
            await browser.close()
