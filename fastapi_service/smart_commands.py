"""
Ulo - Smart commands (instant, rule-based, no AI model involved).

Handles: help, calculator, time/date, reminders/timers, notes/todo, reading the
email inbox. Rules instead of the small AI model = instant, and it can never
"hallucinate" a wrong answer (e.g. a wrong calculation).

parse_smart_command(text) returns None (not mine) or a dict with an "action":
  chat          -> {"reply": text}                       already complete
  show_time     -> {"kind": time|date|both}              the page formats it (your timezone)
  set_reminder  -> {"seconds": n} or {"at": [[h, m]..]}  the page schedules it
  note_add / note_list / note_done / note_delete / read_email   -> executed by main.py
"""
import ast
import operator
import re
import unicodedata

HELP_TEXT = (
    "Main yeh kar sakta hoon:\n"
    "- Chat, aur aapki baatein yaad rakhna: 'mera naam Aarya hai, yaad rakhna'\n"
    "- Turant: 'youtube kholo', 'google pe X dhundo', 'gmail kholo'\n"
    "- Calculator: '25 * 14', '20% of 450'\n"
    "- Time/date: 'time kya hua', 'aaj ki date'\n"
    "- Reminder/timer: '10 minute baad yaad dilana chai', 'remind me at 6:30 pm to call mom' (page khula rehna chahiye)\n"
    "- Notes/todo: 'note karo: doodh lena', 'meri notes dikhao', 'todo 2 done'\n"
    "- Email: 'email bhejo ...', 'inbox padho' (pehle .env mein email setup)\n"
    "- Mausam: 'indore ka mausam'; Calendar: 'aaj ka calendar' (.env mein CALENDAR_ICS_URL); 'good morning' = daily briefing\n"
    "- WhatsApp message (pehle QR link), documents (.docx/.pdf) banana\n"
    "- Laptop Helper chalu ho toh: 'notepad kholo', browser mein steps (search, click, file upload) aapko dikhte hue; "
    "password/CAPTCHA/send/submit pe aapse poochta hai\n"
    "- Speaker button: bolke jawab. Headphone button: sirf 'Ulo ...' bolne par sune (hands-free)\n"
    "Nahi kar sakta: phone call karna/lena, door se laptop control, kisi ki awaaz clone karna."
)

_QUESTION = re.compile(r"^(kya|kaun|kaise|kyun|kyu|kab|kahan|kaha|kitna|what|how|why|who|when|where|which)\b", re.I)


def _clean(text, assistant_name):
    t = unicodedata.normalize("NFC", (text or "")).strip()
    name = re.escape(assistant_name or "ulo")
    t = re.sub(rf"^(?:(?:hey|hi|ok|okay|hello)\s+)?(?:ulo|{name})[\s,:!.\-]+", "", t, flags=re.I)
    return t.strip()


# ---------------------------------------------------------------- calculator
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Pow: operator.pow}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        v = _eval(node.operand)
        return v if isinstance(node.op, ast.UAdd) else -v
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        a, b = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and (abs(b) > 100 or abs(a) > 1e9):
            raise ValueError("too big")
        return _OPS[type(node.op)](a, b)
    raise ValueError("unsupported")


def _fmt(v):
    if isinstance(v, float):
        if v == int(v) and abs(v) < 1e15:
            return str(int(v))
        return f"{v:.6f}".rstrip("0").rstrip(".")
    return str(v)


_CALC_TRIGGER = re.compile(
    r"\b(calculate|calc|kitna\s+(?:hota|hoga|hua|hota\s+hai)(?:\s+hai)?|kitne\s+hote\s+hain|what\s+is|what's|"
    r"kya\s+hai|answer|batao|bata\s+do|equals?|solve)\b|=|\?", re.I)


def _calculator(t):
    low = t.lower()
    m = (re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent|pratishat)\s*(?:of|ka|ki)\s*(\d+(?:\.\d+)?)", low) or None)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        return {"action": "chat", "reply": f"{_fmt(a)}% of {_fmt(b)} = {_fmt(round(a * b / 100, 6))}"}
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:ka|ki)\s*(\d+(?:\.\d+)?)\s*(?:%|percent)", low)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        return {"action": "chat", "reply": f"{_fmt(b)}% of {_fmt(a)} = {_fmt(round(a * b / 100, 6))}"}
    had_trigger = bool(_CALC_TRIGGER.search(low))
    expr = _CALC_TRIGGER.sub(" ", low)
    for pat, rep in ((r"\bplus\b|\bjodo\b", "+"), (r"\bminus\b", "-"), (r"\btimes\b|\bmultiplied\s+by\b|\binto\b|\bguna\b", "*"),
                     (r"\bdivided\s+by\b|\bbhaag\b", "/"), (r"(?<=\d)\s*x\s*(?=\d)", "*"), (r"\^", "**")):
        expr = re.sub(pat, rep, expr)
    expr = re.sub(r"(?<=\d),(?=\d{3})", "", expr).strip()
    if not re.fullmatch(r"[\d\s+\-*/().]+", expr):
        return None
    if len(re.findall(r"\d+(?:\.\d+)?", expr)) < 2 or not re.search(r"[+\-*/]", expr):
        return None
    spaced = re.search(r"\s[+\-*/]\s", expr) or "(" in expr or "**" in expr
    if not (had_trigger or spaced):
        return None            # e.g. a phone number like 98765-43210
    try:
        value = _eval(ast.parse(expr.strip(), mode="eval"))
    except ZeroDivisionError:
        return {"action": "chat", "reply": "Zero se divide nahi ho sakta."}
    except (ValueError, SyntaxError, OverflowError):
        return None
    shown = re.sub(r"\s+", " ", expr).strip()
    return {"action": "chat", "reply": f"{shown} = {_fmt(value)}"}


# ---------------------------------------------------------------- time / date
def _time_date(low):
    wants_date = re.search(r"\b(aaj\s+ki\s+date|aaj\s+kya\s+date|aaj\s+kaun\s*sa\s+din|today'?s\s+date|what(?:'s|\s+is)\s+the\s+date|"
                           r"which\s+day|aaj\s+kya\s+din|date\s+kya|kaun\s*sa\s+din\s+hai)\b|\u0906\u091c \u0915\u0940 \u0924\u093e\u0930\u0940\u0916", low)
    wants_time = re.search(r"\b(time\s+kya|kitne\s+baje|what(?:'s|\s+is)\s+the\s+time|what\s+time|current\s+time|abhi\s+kya\s+time|samay\s+kya|time\s+bata)\b|"
                           r"\u0915\u093f\u0924\u0928\u0947 \u092c\u091c\u0947", low)
    if wants_date and wants_time or re.search(r"date\s+(and|aur)\s+time|time\s+(and|aur)\s+date", low):
        return {"action": "show_time", "kind": "both"}
    if wants_date:
        return {"action": "show_time", "kind": "date"}
    if wants_time:
        return {"action": "show_time", "kind": "time"}
    return None


# ---------------------------------------------------------------- reminders
_REMIND_TRIGGER = re.compile(r"(yaad\s*dila|yad\s*dila|remind|reminder|timer|alarm|\u092f\u093e\u0926\s*\u0926\u093f\u0932\u093e)", re.I)
_DUR = re.compile(r"(\d+(?:\.\d+)?)\s*(second|sec|minute|min|hour|hr|ghant)[a-z]*", re.I)
_UNIT = {"second": 1, "sec": 1, "minute": 60, "min": 60, "hour": 3600, "hr": 3600, "ghant": 3600}
_FILLER = re.compile(
    r"\b(baad|mein|me|in|after|ke|ki|ko|mujhe|yaad|dilana|dilao|dila|dena|do|remind|reminder|timer|alarm|set|karo|kar|please|"
    r"plz|that|about|at|ka|ek|me)\b", re.I)


def _human(seconds):
    if seconds < 90:
        return f"{seconds} second"
    if seconds < 5400:
        return f"{round(seconds / 60)} minute"
    return f"{seconds / 3600:.1f}".rstrip("0").rstrip(".") + " ghante"


def _reminder(t):
    low = t.lower()
    if not _REMIND_TRIGGER.search(low):
        return None
    seconds = None
    work = low
    m = _DUR.search(low)
    if m:
        seconds = float(m.group(1)) * _UNIT[m.group(2).lower()]
        work = low[:m.start()] + " " + low[m.end():]
    else:
        m2 = (re.search(r"\b(aadha|half(?:\s+an)?)\s+(?:ghant|hour|hr)[a-z]*", low) and (1800, re.search(r"\b(aadha|half(?:\s+an)?)\s+(?:ghant|hour|hr)[a-z]*", low))) \
            or (re.search(r"\b(?:ek|one|an|a)\s+(?:ghant|hour|hr)[a-z]*", low) and (3600, re.search(r"\b(?:ek|one|an|a)\s+(?:ghant|hour|hr)[a-z]*", low))) \
            or (re.search(r"\b(?:ek|one|a)\s+(?:minute|min)[a-z]*", low) and (60, re.search(r"\b(?:ek|one|a)\s+(?:minute|min)[a-z]*", low)))
        if m2:
            seconds, mm = m2
            work = low[:mm.start()] + " " + low[mm.end():]
    clock = None
    if seconds is None:
        c = re.search(r"\b(\d{1,2})[:.](\d{2})\s*(am|pm)?\b", low)
        b = None if c else re.search(r"\b(\d{1,2})\s*(baje|am|pm|o'?clock)\b", low)
        if c or b:
            h = int((c or b).group(1)); mi = int(c.group(2)) if c else 0
            tag = (c.group(3) if c else (b.group(2) if b.group(2) in ("am", "pm") else None))
            tag = tag.lower() if tag else None
            if tag is None:
                if re.search(r"subah|morning|savere", low): tag = "am"
                elif re.search(r"shaam|sham|evening|raat|night|dopahar|afternoon", low): tag = "pm"
            if h > 23 or mi > 59:
                return {"action": "chat", "reply": "Yeh time samajh nahi aaya. Jaise bolo: '6:30 pm pe yaad dilana'."}
            if h >= 13 or h == 0:
                cands = [[h, mi]]
            elif tag == "am":
                cands = [[h % 12, mi]]
            elif tag == "pm":
                cands = [[h % 12 + 12, mi]]
            else:
                cands = [[h % 12, mi], [h % 12 + 12, mi]]
            clock = cands
            span = (c or b).span()
            work = low[:span[0]] + " " + low[span[1]:]
    if seconds is None and clock is None:
        return {"action": "chat", "reply": "Kab yaad dilana hai? Jaise bolo: '10 minute baad yaad dilana chai' ya '6:30 pm pe yaad dilana'."}
    task = re.sub(r"\s+", " ", _FILLER.sub(" ", work)).strip(" ,.:-")
    task = re.sub(r"^(?:to|for|ki|ke liye)\s+", "", task).strip()
    task = task or "Time ho gaya!"
    if seconds is not None:
        seconds = int(round(seconds))
        if seconds < 1 or seconds > 86400:
            return {"action": "chat", "reply": "Reminder 1 second se 24 ghante ke beech hi set ho sakta hai."}
        return {"action": "set_reminder", "seconds": seconds, "text": task,
                "reply": f"Theek hai, {_human(seconds)} baad yaad dilaunga: {task} (yeh page khula rehna chahiye)."}
    shown = " ya ".join(f"{h:02d}:{m:02d}" for h, m in clock)
    return {"action": "set_reminder", "at": clock, "text": task,
            "reply": f"Theek hai, agle {shown} pe yaad dilaunga: {task} (yeh page khula rehna chahiye)."}


# ---------------------------------------------------------------- notes / todo
_NOTE_WORD = r"(?:notes?|todos?|to-do|tasks?|\u0928\u094b\u091f)"


def _notes(t):
    low = t.lower()
    m = re.fullmatch(rf"(?:delete|remove|hata(?:o)?)\s+{_NOTE_WORD}\s*#?(\d+)\s*[.!]*", low) or \
        re.fullmatch(rf"{_NOTE_WORD}\s*#?(\d+)\s*(?:delete|hata\s+do|hatao|remove)\s*[.!]*", low)
    if m:
        return {"action": "note_delete", "id": int(m.group(1))}
    m = re.fullmatch(rf"{_NOTE_WORD}\s*#?(\d+)\s*(?:done|complete|completed|ho\s+gaya|ho\s+gya|khatam|finish(?:ed)?)\s*[.!]*", low)
    if m:
        return {"action": "note_done", "id": int(m.group(1))}
    if re.fullmatch(rf"(?:(?:meri|mere|my|all)\s+)?(?:show\s+(?:my\s+)?|list\s+)?{_NOTE_WORD}(?:\s+list)?"
                    r"(?:\s+(?:kya\s+hain|list|dikhao|dikha\s+do|batao|bata\s+do|padho|show|dikhana))?\s*[?!.]*", low) \
            or re.fullmatch(rf"(?:show|list)\s+(?:my\s+)?{_NOTE_WORD}(?:\s+list)?\s*[?!.]*", low):
        return {"action": "note_list"}
    for pat in (rf"^{_NOTE_WORD}\s*(?:karo|kar\s+lo|kar\s+do|kar|add|likho|likh|:|-)+\s*(?:ki\s+|ke\s+liye\s+|that\s+)?(.+)$",
                rf"^add\s+(?:a\s+)?{_NOTE_WORD}\s*(?:to\s+(?:my\s+)?(?:notes|todo))?\s*(?::|-)?\s*(.+)$",
                rf"^(.+?)\s+(?:ko\s+)?{_NOTE_WORD}\s+(?:kar\s+lo|kar\s+do|karo|mein\s+(?:daalo|add\s+karo|likho))\s*[.!]*$",
                rf"^{_NOTE_WORD}\s+(.+)$"):
        m = re.match(pat, t, re.I)
        if m:
            text = m.group(1).strip(" .")
            if len(text) >= 2 and not _QUESTION.match(text) and not re.fullmatch(r"(?:list|show|dikhao|batao)", text, re.I):
                return {"action": "note_add", "text": text[:300]}
            return None
    return None


# ---------------------------------------------------------------- email inbox
def _email(low):
    if re.search(r"\b(?:email|emails|mail|mails|inbox|gmail)\b.*\b(?:padho|padh|padhna|dikhao|check|read|dekho|dekh|batao|aaye|aaya)\b", low) \
            or re.search(r"\b(?:check|read|show)\s+(?:my\s+)?(?:new\s+)?(?:email|emails|mail|mails|inbox)\b", low) \
            or re.search(r"\bnaye\s+(?:email|emails|mail|mails)\b", low) or re.search(r"\bkitne\s+(?:naye\s+)?(?:email|mail)s?\b", low):
        if re.search(r"\b(?:bhejo|bhej|send|likho|write|draft)\b", low):
            return None
        n = re.search(r"\b(\d{1,2})\b", low)
        return {"action": "read_email", "limit": max(1, min(int(n.group(1)), 10)) if n else 5}
    return None


# ---------------------------------------------------------------- entry point
def parse_smart_command(text, assistant_name="Ulo"):
    t = _clean(text, assistant_name)
    if not t or len(t) > 220:
        return None
    low = t.lower()
    if re.fullmatch(r"(help|madad|commands?|features?|menu)\s*[?!.]*", low) or \
            re.search(r"\b(kya\s+kya\s+kar\s+(sakte|sakta|sakti)|what\s+can\s+you\s+do|kya\s+kar\s+sakte|tum\s+kya\s+kar|aap\s+kya\s+kar)\b|"
                      r"\u0915\u094d\u092f\u093e \u0915\u094d\u092f\u093e \u0915\u0930 \u0938\u0915", low):
        return {"action": "chat", "reply": HELP_TEXT}
    for handler in (_reminder, _notes):
        result = handler(t)
        if result:
            return result
    for handler in (_email, _time_date):
        result = handler(low)
        if result:
            return result
    return _calculator(t)
