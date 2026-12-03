# Official Playwright image: Chromium and all its system dependencies are
# already installed and matched to this Playwright version. This avoids the
# "playwright install --with-deps" step, which breaks on newer Debian
# releases (missing font packages). Keep the tag's version in sync with the
# playwright version pinned in requirements.txt.
FROM mcr.microsoft.com/playwright/python:v1.47.0-jammy

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
