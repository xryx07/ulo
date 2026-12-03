"""
Ulo - Extra commands: weather, calendar (read-only, from your iCal link) and a
daily briefing.

Rule-based, like smart_commands: instant, and no small-AI-model guessing.

parse_extra_command(text) -> None (not mine) or {"action": "weather"|"calendar"|"briefing", ...}
run_extra(cmd)            -> {"action": "chat", "reply": "..."}

Setup (all optional, in .env):
  DEFAULT_CITY=Indore             city for "mausam" and the briefing
  CALENDAR_ICS_URL=https://...    Google Calendar -> Settings -> your calendar ->
                                  "Secret address in iCal format" (keep it private!)
  UTC_OFFSET_MINUTES=330          your timezone (330 = India)
Privacy: weather sends only a city name to open-meteo.com (free, no account).
The calendar link is fetched by your own computer; nothing else leaves it.
"""
import os
import re
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone

import httpx

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _norm(text):
    return unicodedata.normalize("NFC", text or "").lower()


_TOKEN = re.compile(r"[a-z0-9\u0900-\u097F']+")


def _tokens(text):
    return _TOKEN.findall(_norm(text))


def _offset_minutes():
    try:
        return int(os.getenv("UTC_OFFSET_MINUTES", "330"))
    except ValueError:
        return 330


def local_now():
    """Wall-clock 'now' in the configured timezone, as a naive datetime."""
    return (datetime.now(timezone.utc) + timedelta(minutes=_offset_minutes())).replace(tzinfo=None)


# ------------------------------------------------------------------ parsing
_CHATTY_WORDS = {_norm(w) for w in "i me my mera meri mere like love hate kharab accha achha bura yaar mood hai hain tha thi bahut kitna is was feel".split()}
_WEATHER = {_norm(w) for w in "weather mausam temperature \u092e\u094c\u0938\u092e \u0924\u093e\u092a\u092e\u093e\u0928".split()}
_WEATHER_FILLER = {_norm(w) for w in (
    "aaj abhi kya hai hain kaisa kaisi kitna kitni kitne batao bata do dena de mujhe mere ka ki ke mein me main "
    "in of for the today now tomorrow current what whats what's how's hows is it like check karo kar dikhao "
    "show tell please plz pls bhai yaar aj "
    "\u0906\u091c \u0905\u092d\u0940 \u0915\u094d\u092f\u093e \u0939\u0948 \u0915\u0948\u0938\u093e \u0915\u0948\u0938\u0940 \u092c\u0924\u093e\u0913 \u0915\u093e \u0915\u0940 \u0915\u0947 \u092e\u0947\u0902"
).split()}
_REJECT = {_norm(w) for w in (
    "likho write poem kavita essay story kahani explain kyun kyu why kaise how banta bana banao hota hoti create "
    "make add set likh change update delete"
).split()}
_CAL = {_norm(w) for w in "calendar calender schedule agenda \u0915\u0948\u0932\u0947\u0902\u0921\u0930 \u0936\u0947\u0921\u094d\u092f\u0942\u0932".split()}
_TOMORROW = {_norm(w) for w in "kal tomorrow \u0915\u0932".split()}
_DAY_AFTER = {_norm(w) for w in "parso parson \u092a\u0930\u0938\u094b\u0902".split()}


def parse_extra_command(text, assistant_name=""):
    tokens = _tokens(text)
    name = _norm(assistant_name)
    while tokens and tokens[0] in {"hey", "hi", "hello", "ok", "okay", name, "ulo"}:
        tokens.pop(0)
    if not tokens or len(tokens) > 9:
        return None
    joined = " ".join(tokens)

    if any(t in _REJECT for t in tokens):
        return None

    # --- weather: needs an explicit weather word
    if any(t in _WEATHER for t in tokens):
        city = [t for t in tokens if t not in _WEATHER and t not in _WEATHER_FILLER]
        # A real command is short ("indore ka mausam", "weather in new delhi"). Chatty sentences
        # that merely mention the weather ("I like the weather", "mausam kharab hai yaar") are not.
        chatty = _CHATTY_WORDS & set(tokens)
        if len(city) <= 3 and len(tokens) <= 6 and not chatty and not any(len(c) < 3 for c in city):
            return {"action": "weather", "city": " ".join(city)}
        return None
        return None

    # --- calendar
    if any(t in _CAL for t in tokens):
        day = 1 if any(t in _TOMORROW for t in tokens) else 2 if any(t in _DAY_AFTER for t in tokens) else 0
        return {"action": "calendar", "day": day}

    # --- daily briefing
    if "briefing" in tokens or "\u092c\u094d\u0930\u0940\u092b\u093f\u0902\u0917" in tokens:
        return {"action": "briefing"}
    if len(tokens) <= 6 and re.match(
            r"^(good morning|gm|suprabhat|subah ki update|morning update|daily update|aaj ka plan|mera din|my day|whats my day|what's my day)\b", joined):
        return {"action": "briefing"}
    return None


# ------------------------------------------------------------------ weather
_WMO = {0: "saaf aasmaan", 1: "zyadatar saaf", 2: "halke badal", 3: "badal chhaye hue", 45: "kohra", 48: "kohra",
        51: "halki phuhaar", 53: "phuhaar", 55: "tez phuhaar", 56: "ThanDi phuhaar", 57: "ThanDi phuhaar",
        61: "halki barish", 63: "barish", 65: "tez barish", 66: "ThanDi barish", 67: "ThanDi barish",
        71: "halki barfbari", 73: "barfbari", 75: "tez barfbari", 77: "barf ke dane",
        80: "halki bauchhar", 81: "bauchhar", 82: "tez bauchhar", 85: "barf ki bauchhar", 86: "barf ki bauchhar",
        95: "aandhi-toofan", 96: "aandhi-toofan aur ole", 99: "aandhi-toofan aur ole"}


async def get_weather(city):
    city = (city or "").strip() or os.getenv("DEFAULT_CITY", "").strip()
    if not city:
        return "Kaunse shehar ka mausam? Jaise bolo: 'mumbai ka mausam' (ya .env mein DEFAULT_CITY set karo)."
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            geo = await client.get("https://geocoding-api.open-meteo.com/v1/search",
                                   params={"name": city, "count": 1, "language": "en"})
            geo.raise_for_status()
            found = (geo.json().get("results") or [])
            if not found:
                return f"'{city}' naam ka shehar nahi mila. Spelling check karo."
            place = found[0]
            wx = await client.get("https://api.open-meteo.com/v1/forecast", params={
                "latitude": place["latitude"], "longitude": place["longitude"], "timezone": "auto",
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m"})
            wx.raise_for_status()
            cur = wx.json()["current"]
    except Exception:
        return "Mausam abhi nahi mil paya (internet check karo)."
    desc = _WMO.get(cur.get("weather_code"), "mixed mausam")
    where = place["name"] + (f", {place['country']}" if place.get("country") else "")
    return (f"{where}: abhi {round(cur['temperature_2m'])}\u00b0C (mehsoos {round(cur['apparent_temperature'])}\u00b0C), "
            f"{desc}. Humidity {round(cur['relative_humidity_2m'])}%, hawa {round(cur['wind_speed_10m'])} km/h.")


# ------------------------------------------------------------------ calendar (iCal)
def _unfold(text):
    out = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line[:1] in (" ", "\t") and out:
            out[-1] += line[1:]
        else:
            out.append(line)
    return out


def _parse_dt(value, params):
    """-> (datetime_local_naive | None, is_all_day). Handles Z/UTC, TZID, and plain dates."""
    value = value.strip()
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", value):
        d = datetime.strptime(value[:8], "%Y%m%d")
        return d, True
    m = re.fullmatch(r"(\d{8}T\d{6})(Z?)", value)
    if not m:
        return None, False
    dt = datetime.strptime(m.group(1), "%Y%m%dT%H%M%S")
    if m.group(2) == "Z":
        return dt + timedelta(minutes=_offset_minutes()), False
    tzid = params.get("TZID")
    if tzid:
        try:
            from zoneinfo import ZoneInfo
            utc = dt.replace(tzinfo=ZoneInfo(tzid)).astimezone(timezone.utc).replace(tzinfo=None)
            return utc + timedelta(minutes=_offset_minutes()), False
        except Exception:
            pass            # unknown zone: treat as already local
    return dt, False


def _parse_events(ics_text):
    events, cur = [], None
    for line in _unfold(ics_text):
        if line == "BEGIN:VEVENT":
            cur = {"EXDATE": []}
        elif line == "END:VEVENT" and cur is not None:
            events.append(cur)
            cur = None
        elif cur is not None and ":" in line:
            head, value = line.split(":", 1)
            parts = head.split(";")
            name = parts[0].upper()
            params = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
            if name == "EXDATE":
                cur["EXDATE"].append((value, params))
            elif name in ("DTSTART", "DTEND", "SUMMARY", "RRULE", "STATUS", "LOCATION", "RECURRENCE-ID"):
                cur[name] = (value, params)
    return events


def _rrule(value):
    return dict(p.split("=", 1) for p in value.split(";") if "=" in p)


_BYDAY = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


def _occurs(base, rule, excluded, target):
    """Does a recurring event that starts on date `base` happen on date `target`? (approximate)"""
    if target < base or target in excluded:
        return False
    interval = max(1, int(rule.get("INTERVAL", 1)))
    freq = rule.get("FREQ", "")
    until = None
    if "UNTIL" in rule:
        try:
            until = datetime.strptime(rule["UNTIL"][:8], "%Y%m%d").date()
        except ValueError:
            pass
    if until and target > until:
        return False
    byday = {_BYDAY[d[-2:]] for d in rule.get("BYDAY", "").split(",") if d[-2:] in _BYDAY}

    def matches(d):
        if freq == "DAILY":
            return (d - base).days % interval == 0
        if freq == "WEEKLY":
            monday0 = base - timedelta(days=base.weekday())
            return d.weekday() in (byday or {base.weekday()}) and ((d - monday0).days // 7) % interval == 0
        if freq == "MONTHLY":
            return d.day == base.day and ((d.year - base.year) * 12 + d.month - base.month) % interval == 0
        if freq == "YEARLY":
            return (d.month, d.day) == (base.month, base.day) and (d.year - base.year) % interval == 0
        return False

    if not matches(target):
        return False
    if "COUNT" in rule and (target - base).days < 5000:
        count, day = 0, base
        while day <= target:
            if matches(day) and day not in excluded:
                count += 1
            day += timedelta(days=1)
        return count <= int(rule["COUNT"])
    return True


def events_on(ics_text, target):
    """Events on local date `target`: list of (sort_key, label). All-day events sort first."""
    found = []
    for ev in _parse_events(ics_text):
        if "DTSTART" not in ev or ev.get("STATUS", ("", {}))[0].upper() == "CANCELLED" or "RECURRENCE-ID" in ev:
            continue
        start, all_day = _parse_dt(*ev["DTSTART"])
        if start is None:
            continue
        end = None
        if "DTEND" in ev:
            end, _ = _parse_dt(*ev["DTEND"])
        base = start.date()
        if "RRULE" in ev:
            excluded = set()
            for value, params in ev["EXDATE"]:
                for piece in value.split(","):
                    d, _ = _parse_dt(piece, params)
                    if d:
                        excluded.add(d.date())
            hit = _occurs(base, _rrule(ev["RRULE"][0]), excluded, target)
        elif all_day:
            last = (end.date() - timedelta(days=1)) if end else base
            hit = base <= target <= max(base, last)
        else:
            hit = base == target
        if hit:
            title = ev.get("SUMMARY", ("(no title)", {}))[0].replace("\\,", ",").replace("\\n", " ")
            if all_day:
                found.append(((0, 0), f"All day - {title}"))
            else:
                found.append(((start.hour, start.minute), f"{start.hour:02d}:{start.minute:02d} - {title}"))
    found.sort(key=lambda x: x[0])
    return found


_ICS_CACHE = {"t": 0.0, "url": "", "text": ""}


async def _fetch_ics():
    url = os.getenv("CALENDAR_ICS_URL", "").strip()
    if not url:
        return None
    if _ICS_CACHE["url"] == url and time.time() - _ICS_CACHE["t"] < 300:
        return _ICS_CACHE["text"]
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        response = await client.get(url)
        response.raise_for_status()
        _ICS_CACHE.update(t=time.time(), url=url, text=response.text)
        return response.text


CAL_SETUP = ("Calendar abhi jura nahi hai. Google Calendar kholo -> Settings -> apna calendar -> "
             "'Secret address in iCal format' copy karo -> .env mein CALENDAR_ICS_URL=... likho -> "
             "docker compose up -d --force-recreate fastapi_service. (Yeh link private rakhna.)")


async def calendar_text(day):
    try:
        ics = await _fetch_ics()
    except Exception:
        return "Calendar abhi nahi mil paya (link ya internet check karo)."
    if ics is None:
        return CAL_SETUP
    target = local_now().date() + timedelta(days=day)
    label = ["Aaj", "Kal", "Parso"][day]
    events = events_on(ics, target)
    head = f"{label} ({DAYS[target.weekday()]}, {target.day} {target.strftime('%b')})"
    if not events:
        return f"{head}: koi event nahi hai."
    return f"{head} ke events:\n" + "\n".join(f"- {label_}" for _, label_ in events)


# ------------------------------------------------------------------ briefing
async def briefing_text():
    now = local_now()
    parts = [f"Namaste! Aaj {DAYS[now.weekday()]}, {now.day} {now.strftime('%B %Y')}."]
    if os.getenv("DEFAULT_CITY", "").strip():
        parts.append("Mausam: " + await get_weather(""))
    if os.getenv("CALENDAR_ICS_URL", "").strip():
        parts.append(await calendar_text(0))
    try:
        from memory_module import list_notes
        pending = [n for n in list_notes() if not n["done"]]
        if pending:
            shown = "\n".join(f"- #{n['id']} {n['text']}" for n in pending[:3])
            more = f"\n(+{len(pending) - 3} aur)" if len(pending) > 3 else ""
            parts.append(f"Pending todo/notes: {len(pending)}\n{shown}{more}")
        else:
            parts.append("Koi pending todo nahi hai.")
    except Exception:
        pass
    if os.getenv("EMAIL_ADDRESS", "").strip() and os.getenv("EMAIL_APP_PASSWORD", "").strip():
        try:
            from email_module import read_inbox
            inbox = await read_inbox(3)
            if inbox.get("success"):
                parts.append(f"Unread emails: {inbox['unread']}")
        except Exception:
            pass
    return "\n\n".join(parts)


async def run_extra(cmd):
    kind = cmd["action"]
    if kind == "weather":
        return {"action": "chat", "reply": await get_weather(cmd.get("city", ""))}
    if kind == "calendar":
        return {"action": "chat", "reply": await calendar_text(cmd.get("day", 0))}
    return {"action": "chat", "reply": await briefing_text()}
