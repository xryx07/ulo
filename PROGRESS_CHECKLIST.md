# Ulo — Progress Checklist

## ✅ Built and working (test these first)
- [x] Local LLM chat (Ollama, llama3.2:3b)
- [x] Memory — remembers facts + recent conversation (SQLite, local)
- [x] WhatsApp — send messages (confirms before sending)
- [x] Email — send via SMTP/app-password (confirms before sending)
- [x] Document generation — .docx / .pdf / .txt from any content you describe
- [x] Vision-agent — general "do anything on any website" (search, Canva,
      Instagram browsing, LinkedIn job search — all the SAME module, no
      extra code needed per website)
- [x] Assistant name customization (set once in `.env`)
- [x] Installable as a home-screen app (PWA, free, no SMS costs)
- [x] One-command install (`install.sh` / `install.bat`)
- [x] Security: API key auth, localhost-only, hard confirmation before any
      irreversible action, local AI models (typed text never leaves the
      machine). Exception: the mic button uses the browser's speech
      service (Google/Microsoft), so spoken audio does leave the machine.
- [x] Instant "open <site>" / "search <thing> on <site>" commands (rule-based,
      no AI wait; Hindi/Hinglish/English/Devanagari). Opens a tab in YOUR
      browser; does not click inside pages or launch desktop apps.
- [x] Confirm buttons send exactly the action you approved (not a fresh LLM
      interpretation) and can't be double-clicked

- [x] Spoken replies (speaker button), hands-free "Ulo ..." mode, reminders with notification (tab must stay open),
      time/date, calculator, notes/todo, inbox reading, weather, read-only calendar, daily briefing
- [x] Browser tasks can upload files from the documents folder (always asks first)

## ❌ Deliberately NOT built (and why)
- **Real phone calls (AI calls you / you call the AI):** needs a paid phone service plus real-time voice AI;
  a weak laptop cannot do real-time.
- **Controlling the laptop from your phone while away:** possible, but it opens a powerful control channel to
  the network; it needs careful security design and testing on your own network first.
- **Custom/cloned voice:** misuse risk; browser voices are used instead.
- **Reminders when the tab is closed:** needs an always-on background service.
- **Google Calendar/Gmail via OAuth:** heavy setup; iCal link and app-password mail are used instead.

## ⚠️ Known limits (read this first)
- The helper (laptop program) must be started by you (`helper/start_helper.bat`); the
  page shows whether it is connected. Browser tasks depend on a small local
  model: slow on weak laptops and not always right. Canvas apps (Canva editor)
  and typing inside desktop apps are not supported.

- [x] Laptop Helper: opens desktop apps from a safe allow-list and runs visible-browser
      tasks (confirmations, never types passwords, never solves CAPTCHAs, Stop button)

## ⏳ Not built yet (still needs a session to build properly + test)
- [ ] Instagram/LinkedIn **dedicated** fast modules (vision-agent handles
      these generically today — works, but slower than a purpose-built module)
- [ ] Calendar / reminders that trigger on their own (data model would be
      easy to add; the "always watching the clock and pinging you" part
      needs a background service, which is a bigger architecture piece)
- [ ] Proactive check-ins ("you usually do X on Sundays, want me to start?")
- [ ] Multiple channels at once (Telegram, Slack) — currently just the web app
- [ ] Dedicated 24/7 server (currently runs on whichever machine has Docker
      running — this is a hardware/hosting decision, not a code one)
- [ ] Multi-user / family profiles
- [ ] Company/business management features (social media scheduling,
      invoicing, CRM-style lead tracking)
- [ ] Video/photo editing
- [ ] Phone call handling (real voice calls — this is the most complex
      piece, needs a paid VoIP service like Twilio plus real-time voice AI)

## Why everything wasn't built in one shot
Building all of the "not built yet" items without testing each one
individually is genuinely risky — a mistake in one module can silently
break others, and debugging a large untested batch is much harder than
debugging one thing at a time. What's in this zip is real, working code —
better to have a smaller set of things that actually run than a large set
where something is quietly broken.

## Suggested next session's focus
Pick ONE from the "not built yet" list based on what you'll actually use
most day-to-day, and that becomes the next build — same pattern as
WhatsApp/vision-agent/email/documents (all wired through `router_module.py`
and `main.py`'s `/command` endpoint, so nothing has to be rebuilt from
scratch each time).
