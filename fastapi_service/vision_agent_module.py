"""
Ulo — Vision Agent
General-purpose module: give it ANY goal in plain language plus a starting
website, and it looks at the screen (screenshot), decides what to
click/type using a local vision model, does it, looks again, and repeats —
without needing app-specific code.

Safety design:
- Limited steps (default 15) so it can't loop forever.
- Stops before any action that LOOKS irreversible (send/submit/post/pay/
  delete/confirm keywords) and returns control to the caller.
- Never tries to bypass CAPTCHAs, 2FA, or any block a website puts up.

Speed optimizations:
- Uses "moondream" (small, fast vision model) instead of a bigger model.
- Screenshots are downscaled before being sent to the model.
- Model is kept "warm" in RAM between steps (keep_alive) to avoid reload cost.
"""

import base64
import io
import json
import httpx
from PIL import Image
from playwright.async_api import async_playwright

OLLAMA_URL = "http://ollama:11434/api/generate"
VISION_MODEL = "moondream"

SENSITIVE_KEYWORDS = [
    "send", "submit", "post", "pay", "delete", "confirm", "buy",
    "purchase", "transfer", "remove", "publish", "checkout",
]

AGENT_PROMPT = """You are controlling a web browser to achieve this goal:
"{goal}"

Steps taken so far: {history}

Look at the current screenshot. Decide the SINGLE next action. Respond with
ONLY valid JSON, no explanation, no markdown fences, in one of these shapes:

{{"action": "click", "x": <number>, "y": <number>, "element_text": "<what you're clicking>", "reason": "<why>"}}
{{"action": "type", "x": <number>, "y": <number>, "text": "<text to type>", "reason": "<why>"}}
{{"action": "scroll", "direction": "down", "reason": "<why>"}}
{{"action": "navigate", "url": "<full url>", "reason": "<why>"}}
{{"action": "done", "summary": "<what was accomplished>"}}
{{"action": "blocked", "reason": "<e.g. CAPTCHA, login wall, 2FA>"}}

Coordinates are pixels from the top-left of the screenshot. Only output the JSON object.
"""


def _shrink_screenshot(screenshot_bytes: bytes, max_width: int = 800):
    """Downscales the screenshot for speed. Returns (base64, scale_factor)
    where scale_factor lets us map the model's coordinates back to the
    real page size."""
    img = Image.open(io.BytesIO(screenshot_bytes))
    scale_factor = 1.0
    if img.width > max_width:
        scale_factor = img.width / max_width
        img = img.resize((max_width, int(img.height / scale_factor)))
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=70)
    return base64.b64encode(buffer.getvalue()).decode(), scale_factor


async def _ask_vision_model(goal: str, history: list, screenshot_b64: str) -> dict:
    prompt = AGENT_PROMPT.format(goal=goal, history=json.dumps(history[-5:]))

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            OLLAMA_URL,
            json={
                "model": VISION_MODEL,
                "prompt": prompt,
                "images": [screenshot_b64],
                "stream": False,
                "keep_alive": "10m",
            },
        )
        response.raise_for_status()
        raw = response.json().get("response", "").strip()

    try:
        cleaned = raw.replace("```json", "").replace("```", "").strip()
        return json.loads(cleaned)
    except (json.JSONDecodeError, ValueError):
        return {"action": "blocked", "reason": f"Model gave unparseable output: {raw[:200]}"}


def _is_sensitive(decision: dict) -> bool:
    text = (decision.get("element_text") or "") + " " + (decision.get("reason") or "")
    text = text.lower()
    return any(keyword in text for keyword in SENSITIVE_KEYWORDS)


async def run_vision_agent(
    goal: str,
    start_url: str,
    allow_sensitive_action: bool = False,
    max_steps: int = 15,
) -> dict:
    history = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1280, "height": 800})

        try:
            await page.goto(start_url, timeout=60000)

            for step in range(max_steps):
                screenshot_bytes = await page.screenshot()
                screenshot_b64, scale_factor = _shrink_screenshot(screenshot_bytes)

                decision = await _ask_vision_model(goal, history, screenshot_b64)
                action = decision.get("action")

                if action == "done":
                    return {"status": "done", "history": history,
                            "summary": decision.get("summary", "Task completed.")}

                if action == "blocked":
                    return {"status": "blocked", "history": history,
                            "summary": decision.get("reason", "Agent could not proceed.")}

                if action == "click" and _is_sensitive(decision) and not allow_sensitive_action:
                    return {
                        "status": "stopped_for_confirmation",
                        "history": history,
                        "pending_action": decision,
                        "summary": f"About to click '{decision.get('element_text')}' — this "
                                   f"looks like an irreversible action. Confirm to proceed.",
                    }

                if action == "click":
                    await page.mouse.click(decision["x"] * scale_factor, decision["y"] * scale_factor)
                elif action == "type":
                    await page.mouse.click(decision["x"] * scale_factor, decision["y"] * scale_factor)
                    await page.keyboard.type(decision["text"])
                elif action == "scroll":
                    delta = 400 if decision.get("direction") == "down" else -400
                    await page.mouse.wheel(0, delta)
                elif action == "navigate":
                    await page.goto(decision["url"], timeout=60000)

                history.append(decision)
                await page.wait_for_timeout(1500)

            return {
                "status": "max_steps_reached",
                "history": history,
                "summary": f"Stopped after {max_steps} steps without finishing.",
            }

        finally:
            await browser.close()
