# Ulo — Complete Setup

## Quickest way — one command does everything

**Mac/Linux:**
```bash
cd ulo
chmod +x install.sh
bash install.sh
```

**Windows:** double-click `install.bat`

This handles: Docker check, `.env` creation (auto-generated secure password
and API key, asks what to name your assistant), WhatsApp QR login (optional,
asks first), builds and starts everything, downloads both AI models
(language + vision), and runs a final health check.

---

## "Bolo aur ho jaye" — the unified interface

Once setup finishes, open **`http://127.0.0.1:8000/`** in Chrome (on your
Mac) or, from your phone on the same network via Tailscale, your server's
Tailscale address instead of 127.0.0.1. One page, three things it can do:

- 🎤 **Mic button** — speak; your words appear live in the text box and are
  **not sent until you press ➤** (tick "auto-send" under the box if you want
  hands-free). The **हि / EN** button switches the voice language — use EN if
  you speak English, हि for Hindi. The mic turns red while listening, and
  shows a clear message if the mic is blocked or there's no internet.
  **Privacy note:** Chrome/Edge do the speech-to-text on the vendor's servers
  (Google / Microsoft), so spoken audio is NOT processed locally and needs
  internet. Anything you *type* never leaves your machine. A fully offline
  voice option (local Whisper) is a possible future upgrade.
- ⌨️ Or type in the text box
- It automatically decides: chat reply, remember a fact, send a WhatsApp
  message (asks for confirmation first), or use the **vision-agent** to do
  something on any website (search, browse, fill things in) — also asks
  for confirmation before anything that looks irreversible.

First time you open it, it'll ask for your `ULO_API_KEY` (copy it from `.env`).

### Install it as an app (free — no SMS costs)

On your phone's browser, open the same URL, then:
- **iPhone (Safari)**: Share button → "Add to Home Screen"
- **Android (Chrome)**: Menu (⋮) → "Add to Home Screen" / "Install app"

It'll now open full-screen with its own icon, exactly like a real app —
no browser bar, opens instantly. This gets you the "always there, one tap
away" feel of an SMS-based assistant, without any Twilio/SMS costs, since
everything still runs on your own server for free.

### "Open YouTube" and similar — instant, no AI wait

Simple commands are handled by plain rules (not the slow AI model), so they
happen immediately, in Hindi, Hinglish, English or Devanagari:

- `youtube kholo` / `open youtube` / `gmail kholo` / `open github.com`
- `youtube pe lofi music chalao` / `google pe best laptop under 50000 dhundo`
- `linkedin pe data analyst internship dhundo`

The page opens as a **new tab in your own browser** (if the browser blocks
the pop-up, a clickable link appears instead — or allow pop-ups for
127.0.0.1:8000). **Without the helper** this only opens pages (it does not click inside them). To open desktop apps and let Ulo really click/type in a visible browser, start the **Laptop Helper** (see below).

### Voice, reminders and everyday helpers (work without the helper)

- **🔊 Speaker button:** Ulo reads its answers aloud (your browser's own voice; free).
- **🎧 Hands-free:** say "Ulo, youtube kholo" - it only acts on sentences that START with its name.
  *Privacy:* while it is on, the browser listens continuously and streams audio to its speech service
  (Google/Microsoft). Off by default. The normal mic button is disabled while it is on.
- **Reminders:** "10 minute baad yaad dilana chai", "remind me at 6:30 pm to call mom". The **page keeps
  the timer, so the Ulo tab must stay open**; you get a chat message, a browser notification and (if the
  speaker is on) a voice alert. Reminders survive a page refresh.
- **Time/date, calculator** ("25 * 14", "20% of 450"), **notes/todo** ("note karo: doodh lena", "meri notes dikhao").
- **Inbox:** "inbox padho" lists your latest/unread emails (same Gmail app password as sending).
- **Weather** ("indore ka mausam") sends only a city name to open-meteo.com. **Calendar** (read-only) via your
  iCal link in `.env`. **"good morning"** gives a short briefing.
- Say **"kya kya kar sakte ho"** for the live list, including what Ulo can NOT do.
- **File upload in browser tasks** (needs the helper): Ulo can attach files from
  `fastapi_service/session_data/documents` (where it saves the documents it writes). It always asks first.

### Laptop Helper (optional, recommended)
Docker can't touch your screen, so a small program in the `helper/` folder runs
directly on your laptop: double-click `helper/start_helper.bat` (Windows) or
`bash helper/start_helper.sh`. Then you can say `notepad kholo`, or ask for a
multi-step web task (`youtube pe lofi chalao aur pehla video kholo`) and watch
it happen in a real browser window. It never types passwords, never solves
CAPTCHAs, and asks before anything irreversible. Read `helper/README.md`
(limits: slow on weak laptops, small model = sometimes fails).

**The older "vision-agent"** (hidden browser inside Docker, `moondream`) still
exists but is no longer used by the AI router; the helper replaces it.

**Examples:**
- "Kaise ho?" → normal chat reply
- "Mera naam Shivam hai, yaad rakhna" → saved to memory, remembered in future chats
- "Rahul ko bolo main 10 minute mein aa raha hoon" → WhatsApp, confirms first
- "Google pe best laptop under 50000 dhundo" → vision-agent runs, browses, reports back
- "Mummy ko email bhejo ki main weekend pe aa raha hoon, unka email xyz@gmail.com hai" → drafts + confirms + sends
- "Ek resume bana do mere liye" → writes the content, saves as a .docx in `fastapi_service/session_data/documents/`
- "LinkedIn pe data analyst internship dhundo" → vision-agent (no separate job-search module needed — it's the same general capability)

**Email setup (optional, only if you want emails sent):**
In `.env`, fill in `EMAIL_ADDRESS` and `EMAIL_APP_PASSWORD`. For Gmail: turn
on 2-Step Verification, then generate an app password at
myaccount.google.com/apppasswords — paste that (not your real password).

---

## What's inside

| File | What it does |
|---|---|
| `docker-compose.yml` | Runs n8n, Ollama, and the FastAPI service together |
| `fastapi_service/main.py` | The API — `/command` is the main brain endpoint |
| `fastapi_service/router_module.py` | Uses the LLM to decide what the user wants |
| `fastapi_service/whatsapp_module.py` | Sends WhatsApp messages via Playwright |
| `fastapi_service/vision_agent_module.py` | General screenshot-and-click agent for any website (also handles job search, Instagram, Canva, etc.) |
| `fastapi_service/memory_module.py` | Remembers facts and recent conversation, locally in SQLite |
| `fastapi_service/email_module.py` | Sends email via SMTP (app password, no OAuth hassle) |
| `fastapi_service/document_module.py` | Creates .docx / .pdf / .txt files from content the LLM writes |
| `setup_whatsapp_login.py` | One-time QR login script (run on host, not in Docker) |
| `ulo_interface.html` | The actual thing you use day to day |
| `manifest.json` / `service-worker.js` | Make the interface installable as a home-screen app (PWA) |

## Notes on the vision-agent

- Uses `moondream` (small, fast local vision model), screenshots are
  downscaled before processing, and the model stays "warm" in memory
  between steps — this is the fastest setup possible while staying fully
  local and free.
- Still slower than the WhatsApp module (5-20 sec/step on M2) since it's
  doing general reasoning, not running a fixed script.
- Stops and reports if it hits a CAPTCHA, login wall, or anything it can't
  get past — never tries to bypass restrictions.
- Asks for confirmation before clicking anything that looks irreversible
  (send/submit/pay/delete/confirm buttons).

## Notes on memory

- Stored locally in `fastapi_service/session_data/ulo_memory.db` (SQLite) —
  never leaves your machine.
- Two kinds: durable facts (name, preferences — explicitly told to remember)
  and a rolling recent-conversation log (last ~6 exchanges) used as context
  automatically in every request.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `docker compose ps` shows Exited | `docker compose logs <service>`, then `docker restart <container>` |
| n8n/FastAPI → Ollama connection fails | Ensure it's calling `http://ollama:11434` (container-to-container name) |
| WhatsApp send fails "No saved session" | Re-run `python3 setup_whatsapp_login.py` |
| Vision-agent very slow | Expected on <8GB RAM machines; close other apps while it runs |
| Interface shows connection error | Confirm `docker compose ps` shows `ulo_fastapi` as "Up" |
