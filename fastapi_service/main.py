"""
Ulo — FastAPI Action Layer
"""

import os
from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from whatsapp_module import send_whatsapp_message
from router_module import route_command
from vision_agent_module import run_vision_agent
from memory_module import (remember_fact, log_exchange, build_context_block, add_note, list_notes,
                           set_note_done, delete_note)
from email_module import send_email, read_inbox
from smart_commands import parse_smart_command
from extra_commands import parse_extra_command, run_extra
from document_module import create_document
from quick_commands import parse_quick_command, safe_url, normalize_app

load_dotenv()

ULO_API_KEY = os.getenv("ULO_API_KEY", "change_this_to_a_random_secret_key")
ASSISTANT_NAME = os.getenv("ASSISTANT_NAME", "Ulo")

app = FastAPI(title=f"{ASSISTANT_NAME} Action Layer")

# The interface files live one level up from fastapi_service/, in the
# project root, mounted into the container at /app/interface (see
# docker-compose.yml volume mapping).
INTERFACE_DIR = "/app/interface"


@app.get("/")
@app.get("/ulo_interface.html")
def serve_interface():
    """
    Serves the interface over http://127.0.0.1:8000 instead of file://.
    This matters because service workers (needed for "Add to Home Screen"
    PWA installs) only work over http/https or localhost — never file://.
    """
    return FileResponse(os.path.join(INTERFACE_DIR, "ulo_interface.html"))


@app.get("/manifest.json")
def serve_manifest():
    return FileResponse(os.path.join(INTERFACE_DIR, "manifest.json"), media_type="application/json")


@app.get("/service-worker.js")
def serve_service_worker():
    return FileResponse(os.path.join(INTERFACE_DIR, "service-worker.js"), media_type="application/javascript")


def verify_api_key(x_api_key: str = Header(...)):
    if x_api_key != ULO_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return True


class CommandRequest(BaseModel):
    text: str
    confirmed: bool = False
    # The exact action the user was shown and approved. When present together
    # with confirmed=true we execute precisely this, instead of asking the LLM
    # to interpret the text a second time (it could answer differently).
    approved_action: dict | None = None


class WhatsAppSendRequest(BaseModel):
    contact_name: str
    message: str
    confirmed: bool = False


class VisionAgentRequest(BaseModel):
    goal: str
    start_url: str = "https://www.google.com"
    allow_sensitive_action: bool = False


class EmailSendRequest(BaseModel):
    to_address: str
    subject: str
    body: str
    confirmed: bool = False


class DocumentRequest(BaseModel):
    title: str
    content: str
    format: str = "docx"


@app.get("/health")
def health_check():
    return {"status": "ok", "service": f"{ASSISTANT_NAME.lower()}-fastapi"}


@app.get("/config")
def get_config():
    """Public, no-auth endpoint so the interface can display the right
    name — each install can rename itself via .env, no code changes."""
    return {"assistant_name": ASSISTANT_NAME}


@app.post("/task/whatsapp_send")
async def whatsapp_send(
    request: WhatsAppSendRequest, authorized: bool = Depends(verify_api_key)
):
    if not request.confirmed:
        return {
            "success": False,
            "error": "Not sent. This action requires explicit confirmation "
                     "(confirmed: true) before a message goes out.",
        }
    result = await send_whatsapp_message(request.contact_name, request.message)
    return result


@app.post("/task/vision_agent")
async def vision_agent(
    request: VisionAgentRequest, authorized: bool = Depends(verify_api_key)
):
    result = await run_vision_agent(
        goal=request.goal,
        start_url=request.start_url,
        allow_sensitive_action=request.allow_sensitive_action,
    )
    return result


@app.post("/task/send_email")
async def email_send(request: EmailSendRequest, authorized: bool = Depends(verify_api_key)):
    if not request.confirmed:
        return {"success": False, "error": "Not sent. Requires confirmed: true."}
    result = await send_email(request.to_address, request.subject, request.body)
    return result


@app.post("/task/create_document")
async def document_create(request: DocumentRequest, authorized: bool = Depends(verify_api_key)):
    result = await create_document(request.title, request.content, request.format)
    return result


def _short(text, n=70):
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: n - 1] + "..."


async def run_smart(smart):
    """Executes the smart commands that need the server (notes, inbox); the rest are already complete."""
    kind = smart["action"]
    if kind == "note_add":
        note_id = add_note(smart["text"])
        return {"action": "chat", "reply": f"Note save kar liya (#{note_id}): {smart['text']}"}
    if kind == "note_list":
        notes = list_notes()
        if not notes:
            return {"action": "chat", "reply": "Abhi koi note/todo nahi hai. Bolo: 'note karo: doodh lena'."}
        lines = [f"{'[x]' if n['done'] else '[ ]'} #{n['id']} {n['text']}" for n in notes]
        return {"action": "chat", "reply": "Aapke notes/todo:\n" + "\n".join(lines)
                + "\n('todo 2 done' ya 'delete note 2' bolo)"}
    if kind == "note_done":
        ok = set_note_done(smart["id"])
        return {"action": "chat", "reply": f"#{smart['id']} done mark kar diya." if ok else f"#{smart['id']} naam ka note nahi mila."}
    if kind == "note_delete":
        ok = delete_note(smart["id"])
        return {"action": "chat", "reply": f"#{smart['id']} hata diya." if ok else f"#{smart['id']} naam ka note nahi mila."}
    if kind == "read_email":
        result = await read_inbox(smart.get("limit", 5))
        if not result["success"]:
            return {"action": "chat", "reply": result["error"]}
        if not result["emails"]:
            return {"action": "chat", "reply": "Inbox khali hai."}
        lines = [f"{i}. {_short(e['from'], 40)} - {_short(e['subject'])}" for i, e in enumerate(result["emails"], 1)]
        return {"action": "chat", "reply": f"Unread emails: {result['unread']}\n" + "\n".join(lines)}
    return smart


@app.post("/command")
async def command(request: CommandRequest, authorized: bool = Depends(verify_api_key)):
    """
    THE main entry point. Give it whatever the user typed or said in plain
    language — it remembers context, figures out what they want, and either
    replies directly, proposes an action (needs confirmation), or executes
    an already-confirmed action.
    """
    if request.confirmed and request.approved_action:
        decision = request.approved_action
    else:
        # Fast path: plain "open youtube" / "search X on google" style commands
        # are handled by simple rules, instantly, with no AI model involved.
        smart = parse_smart_command(request.text, assistant_name=ASSISTANT_NAME)
        if smart:
            result = await run_smart(smart)
            log_exchange("user", request.text)
            log_exchange("ulo", result.get("reply") or f"[{result['action']}]")
            return result
        extra = parse_extra_command(request.text, assistant_name=ASSISTANT_NAME)
        if extra:                       # weather / calendar / daily briefing
            result = await run_extra(extra)
            log_exchange("user", request.text)
            log_exchange("ulo", result.get("reply", "")[:300])
            return result
        quick = parse_quick_command(request.text, assistant_name=ASSISTANT_NAME)
        if quick:
            log_exchange("user", request.text)
            log_exchange("ulo", quick.get("reply") or f"[opened {quick.get('label', 'link')}]")
            return quick
        # Build context BEFORE logging, so the current message is not
        # included in its own "earlier conversation".
        memory_context = build_context_block()
        log_exchange("user", request.text)
        decision = await route_command(request.text, memory_context=memory_context)
    action = decision.get("action")

    if action == "whatsapp_send":
        contact_name = decision.get("contact_name", "")
        message = decision.get("message", "")

        if not request.confirmed:
            return {
                "action": "whatsapp_send",
                "needs_confirmation": True,
                "contact_name": contact_name,
                "message": message,
                "info": "Ready to send. Re-send with confirmed: true to actually send it.",
            }

        result = await send_whatsapp_message(contact_name, message)
        log_exchange("ulo", f"[WhatsApp sent to {contact_name}]")
        return {"action": "whatsapp_send", "needs_confirmation": False, **result}

    if action == "send_email":
        to_address = decision.get("to_address", "")
        subject = decision.get("subject", "")
        body = decision.get("body", "")

        if not to_address:
            reply = "Kisko bhejna hai, email address batao."
            log_exchange("ulo", reply)
            return {"action": "chat", "reply": reply}

        if not request.confirmed:
            return {
                "action": "send_email",
                "needs_confirmation": True,
                "to_address": to_address,
                "subject": subject,
                "body": body,
                "info": "Ready to send. Re-send with confirmed: true to actually send it.",
            }

        result = await send_email(to_address, subject, body)
        log_exchange("ulo", f"[Email sent to {to_address}: {subject}]")
        return {"action": "send_email", "needs_confirmation": False, **result}

    if action == "create_document":
        title = decision.get("title", "Untitled")
        content = decision.get("content", "")
        doc_format = decision.get("format", "docx")

        result = await create_document(title, content, doc_format)
        log_exchange("ulo", f"[Document created: {title}.{doc_format}]")
        return {"action": "create_document", **result}

    if action == "open_url":
        url = safe_url(str(decision.get("url", "")).strip().replace(" ", "+"))
        if not url:
            reply = "Yeh link theek nahi laga, isliye nahi khola. Site ka naam bata do, main khol dunga."
            log_exchange("ulo", reply)
            return {"action": "chat", "reply": reply}
        label = str(decision.get("label") or url.split("/")[2])
        reply = f"{label} khol raha hoon..."
        log_exchange("ulo", reply)
        return {"action": "open_url", "url": url, "label": label, "reply": reply}

    if action == "open_app":
        found = normalize_app(decision.get("app"))
        if not found:
            reply = "Yeh app mere allowed list mein nahi hai, isliye nahi khol sakta."
            log_exchange("ulo", reply)
            return {"action": "chat", "reply": reply}
        key, label = found
        reply = decision.get("reply") if request.approved_action else f"{label} khol raha hoon..."
        log_exchange("ulo", f"[open app: {label}]")
        return {"action": "open_app", "app": key, "label": label, "reply": f"{label} khol raha hoon..."}

    if action == "browser_task":
        goal = str(decision.get("goal") or request.text).strip()[:500]
        start_url = safe_url(str(decision.get("start_url") or "")) or ""
        log_exchange("ulo", f"[browser task: {goal}]")
        return {"action": "browser_task", "goal": goal, "start_url": start_url,
                "reply": "Theek hai, browser mein kar raha hoon..."}

    if action == "vision_task":
        goal = decision.get("goal", request.text)
        start_url = decision.get("start_url", "https://www.google.com")

        result = await run_vision_agent(
            goal=goal, start_url=start_url, allow_sensitive_action=request.confirmed
        )
        log_exchange("ulo", f"[Vision task: {result.get('summary', '')}]")
        return {"action": "vision_task", "goal": goal, "start_url": start_url, **result}

    if action == "remember_fact":
        key = decision.get("key", "note")
        value = decision.get("value", "")
        remember_fact(key, value)
        reply = decision.get("reply", f"Theek hai, yaad rakh liya: {key} = {value}")
        log_exchange("ulo", reply)
        return {"action": "remember_fact", "key": key, "value": value, "reply": reply}

    # default: chat
    reply = decision.get("reply", "Samajh nahi paya, phir se try karo.")
    log_exchange("ulo", reply)
    return {"action": "chat", "reply": reply}
