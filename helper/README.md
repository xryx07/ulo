# Ulo Helper (runs on YOUR laptop, outside Docker)

Docker cannot see your screen. This small program can: it opens desktop apps
(Notepad, Calculator, Word...) and runs **browser tasks** in a real, visible
browser window while you watch (search, click, scroll, type).

## Start it (every time you want these features)
- **Windows:** double-click `start_helper.bat` in this folder.
- **Mac/Linux:** `bash start_helper.sh`

First run needs **Python 3** installed (python.org - tick "Add python.exe to
PATH"). It creates its own small environment and installs 4 packages (1-2
minutes, once). It uses the Microsoft Edge / Chrome already on your laptop,
so nothing big is downloaded. Keep the black window open; Ctrl+C stops it.
Ulo's page shows a green "Laptop helper: chalu" line when it is connected.

Requirements: Ulo's Docker stack running (the helper talks to Ollama on
127.0.0.1:11434), and the `.env` in the project folder (the helper uses the
same ULO_API_KEY as its password).

## What to say
- `notepad kholo`, `calculator kholo`, `excel kholo`, `vs code kholo` ...
- `youtube pe lofi chalao aur pehla video kholo` (multi-step browser task)
- `internshala pe python internship dhundo aur list batao`

## Safety (by design)
- Listens on 127.0.0.1 only; needs the secret key; only Ulo's own page can call it.
- Apps: fixed allow-list only (no terminal / PowerShell / arbitrary commands).
- **Never types passwords** - it stops and asks you to type them in the window.
- **Never solves CAPTCHAs** - it stops and asks you.
- Asks permission before send / submit / post / pay / buy / delete / apply...
- Only visits http/https links. A Stop button is always available.
- It uses its own browser profile (`~/.ulo_helper_profile`): log in to the
  sites you want once, in that window, and it stays logged in. Only log in to
  accounts you are comfortable letting it operate. Web pages can contain
  text that tries to trick an AI; the confirmations above are your safety net.

## Honest limits
- It clicks by reading the page's buttons/links (not pixels), which is far more
  reliable, but it depends on a small local model (llama3.2:3b). Expect it to
  fail sometimes, and to be **slow on a weak laptop** (each step = one model
  call; 1-3 minutes per step on a 4GB CPU laptop, much faster on a Mac M2).
  Keep goals short and specific.
- It cannot see inside canvas-based apps (e.g. most of Canva's editor) or
  controls hidden in shadow DOM / iframes, and it cannot type inside desktop apps.
- Troubleshooting: if the page says helper is off, check the black window is
  still open. If Edge/Chrome is missing it downloads its own Chromium once.
