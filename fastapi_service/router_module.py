"""
Ulo — Intent Router
Takes free-form text (typed or spoken) and asks the local LLM to figure out
what the user wants, using stored memory as context so it doesn't feel like
every message starts from zero.
"""

import json
import os
import httpx

OLLAMA_URL = "http://ollama:11434/api/generate"
MODEL = "llama3.2:3b"
ASSISTANT_NAME = os.getenv("ASSISTANT_NAME", "Ulo")

ROUTER_PROMPT = """You are a personal assistant called {assistant_name}, acting as an intent router. Given a user's message, decide what they want. Respond with ONLY valid JSON, nothing else, no explanation, no markdown code fences.

{memory_context}

Use exactly one of these shapes:

{{"action": "whatsapp_send", "contact_name": "...", "message": "..."}}
{{"action": "send_email", "to_address": "...", "subject": "...", "body": "..."}}
{{"action": "create_document", "title": "...", "content": "the full text content to put in the document", "format": "docx"}}
{{"action": "open_url", "url": "full https:// address to open", "label": "short site name"}}
{{"action": "open_app", "app": "notepad"}}
{{"action": "browser_task", "goal": "what to do, in the user's words", "start_url": "website to begin on, or empty"}}
{{"action": "remember_fact", "key": "short_key_like_name_or_city", "value": "the fact value", "reply": "a natural confirmation reply"}}
{{"action": "chat", "reply": "your natural reply to the user here"}}

Rules:
- If the user is clearly asking to send a WhatsApp message to someone, use "whatsapp_send" and extract the contact name and the exact message text they want sent.
- If the user wants an email sent, use "send_email" — write a complete, natural subject and body based on what they asked for, extracting the recipient's address if given (if no address is given, ask for it via "chat" instead).
- If the user wants a document created (report, letter, resume, notes, essay, etc.), use "create_document" — write the FULL content yourself based on their request, pick "docx" unless they ask for PDF or plain text specifically.
- If the user wants a website opened, or a search done on a site, use "open_url" with the full https URL (for a search use a real search-results URL such as https://www.youtube.com/results?search_query=lofi+music). It opens in the user's own browser.
- Use "browser_task" when the user wants Ulo to DO something on a website in a real, visible browser on their screen: search and click a result, play a video, fill a form, browse jobs or internships, create something on a site. Put the website to start on in start_url when it is obvious. A helper program on the laptop carries it out.
- Use "open_app" only for these desktop apps: notepad, calculator, paint, word, excel, powerpoint, vscode, explorer, taskmanager, settings, camera, spotify, whatsapp.
- Never say in a chat reply that you opened or did something; chat replies are only for talking. Only the actions above really do anything. If the user asks for something none of them can do, say honestly that you cannot do that yet.
- If the user shares a personal fact worth remembering long-term (their name, a preference, an ongoing project, "remember that...") use "remember_fact" with a short snake_case key and the value, plus a natural confirmation reply.
- Otherwise (questions, small talk, anything else), use "chat" — use the memory context above if relevant, don't force it in if not.
- LANGUAGE: write every reply in the same language AND script as the user's CURRENT message. If the user writes in Roman letters (for example "Kaise ho?" or "mera naam Aarya hai") reply in simple Roman Hinglish or English, NOT in Devanagari. Use Devanagari only if the current message itself is written in Devanagari. Keep any message, subject or body you write for the user in the language they gave it. Ignore the language of earlier messages.
- Output ONLY the JSON object. No extra words before or after it.

User message: {user_text}
"""


async def route_command(user_text: str, memory_context: str = "") -> dict:
    """
    Calls the local LLM to classify the message. Always returns a usable
    dict — falls back to a "chat" action if the model's output isn't valid
    JSON, so the user still gets a response instead of an error.
    """
    context_block = (
        "Background from earlier chats, for reference ONLY. Answer ONLY the current "
        "message at the bottom. Never repeat or continue an earlier reply.\n"
        + memory_context
    ) if memory_context else ""
    prompt = ROUTER_PROMPT.format(
        user_text=user_text, assistant_name=ASSISTANT_NAME, memory_context=context_block
    )

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            OLLAMA_URL,
            json={"model": MODEL, "prompt": prompt, "stream": False, "keep_alive": "10m", "format": "json"},
        )
        response.raise_for_status()
        raw_output = response.json().get("response", "").strip()

    try:
        cleaned = raw_output.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict) and "action" in parsed:
            return parsed
        if isinstance(parsed, dict) and "reply" in parsed:
            return {"action": "chat", "reply": str(parsed["reply"])}
        raise ValueError("Unexpected JSON shape")
    except (json.JSONDecodeError, ValueError):
        return {
            "action": "chat",
            "reply": raw_output or "Samajh nahi paya, phir se try karo.",
        }
