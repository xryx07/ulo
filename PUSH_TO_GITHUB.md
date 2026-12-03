# Put Ulo on GitHub (5 minutes)

Nobody else can do this for you: it needs YOUR GitHub login. Never paste your
password or token into a chat.

1. Install Git if needed: https://git-scm.com/downloads
2. On github.com click **New repository**. Name it `ulo`. Choose **Private**
   (recommended until you have read everything once). Do NOT tick "Add a README".
3. Open a terminal **in the folder that contains `docker-compose.yml`** and run:

```
git init
git add .
git status
```
   Check the list: you must NOT see `.env`, `whatsapp_session.json`,
   `ulo_memory.db` or a `.venv` folder. (`.gitignore` already blocks them.)
   If you do see one, stop and ask before continuing.

```
git commit -m "Ulo personal assistant"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/ulo.git
git push -u origin main
```
   A browser window opens once to log in to GitHub. That is normal.

## Before you ever make it public
- Your `.env` holds your API key and passwords: it stays on your laptop only. If it
  was ever pushed by mistake, change every password/key in it.
- `fastapi_service/session_data/` holds your WhatsApp login and memory: also never pushed.
- Choose a licence yourself (https://choosealicense.com) - none is added for you.
- Re-read `helper/README.md`: the helper can control a browser on a computer.
