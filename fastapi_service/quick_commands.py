"""
Ulo — Quick Commands (no AI model involved)

Handles the most common "do something now" requests with plain rules, so
they run instantly instead of waiting a minute or more for the local LLM:

    "open youtube"                      -> opens youtube.com
    "youtube pe lofi music search karo" -> opens YouTube search results
    "google pe best laptop dhundo"      -> opens Google search results
    "open example.com"                  -> opens that site

The result is an "open_url" action. The URL is opened by YOUR browser (the
page you're chatting in) — not by anything inside Docker, which cannot see
or touch your screen.

Anything that isn't clearly one of these returns None, and the normal
LLM-based router handles it instead.
"""

import re
from urllib.parse import quote_plus, urlparse

# key -> (label, home url, search-url template with {q} or None)
SITES = {
    "youtube":     ("YouTube", "https://www.youtube.com", "https://www.youtube.com/results?search_query={q}"),
    "google":      ("Google", "https://www.google.com", "https://www.google.com/search?q={q}"),
    "gmail":       ("Gmail", "https://mail.google.com", None),
    "drive":       ("Google Drive", "https://drive.google.com", None),
    "maps":        ("Google Maps", "https://www.google.com/maps", "https://www.google.com/maps/search/{q}"),
    "instagram":   ("Instagram", "https://www.instagram.com", None),
    "facebook":    ("Facebook", "https://www.facebook.com", None),
    "twitter":     ("X (Twitter)", "https://x.com", "https://x.com/search?q={q}"),
    "linkedin":    ("LinkedIn", "https://www.linkedin.com", "https://www.linkedin.com/search/results/all/?keywords={q}"),
    "whatsapp":    ("WhatsApp Web", "https://web.whatsapp.com", None),
    "canva":       ("Canva", "https://www.canva.com", "https://www.canva.com/search/templates?q={q}"),
    "github":      ("GitHub", "https://github.com", "https://github.com/search?q={q}"),
    "amazon":      ("Amazon", "https://www.amazon.in", "https://www.amazon.in/s?k={q}"),
    "flipkart":    ("Flipkart", "https://www.flipkart.com", "https://www.flipkart.com/search?q={q}"),
    "wikipedia":   ("Wikipedia", "https://www.wikipedia.org", "https://en.wikipedia.org/w/index.php?search={q}"),
    "spotify":     ("Spotify (web)", "https://open.spotify.com", "https://open.spotify.com/search/{q}"),
    "netflix":     ("Netflix", "https://www.netflix.com", None),
    "reddit":      ("Reddit", "https://www.reddit.com", "https://www.reddit.com/search/?q={q}"),
    "chatgpt":     ("ChatGPT", "https://chatgpt.com", None),
    "claude":      ("Claude", "https://claude.ai", None),
    "internshala": ("Internshala", "https://internshala.com", None),
    "naukri":      ("Naukri", "https://www.naukri.com", None),
    "unstop":      ("Unstop", "https://unstop.com", None),
}

_ALIASES = {
    "youtube": ["youtube", "you tube", "yt", "यूट्यूब", "यूटयूब"],
    "google": ["google", "गूगल"],
    "gmail": ["gmail", "जीमेल"],
    "drive": ["google drive", "gdrive"],
    "maps": ["google maps", "maps", "मैप्स"],
    "instagram": ["instagram", "insta", "इंस्टाग्राम"],
    "facebook": ["facebook", "fb", "फेसबुक"],
    "twitter": ["twitter", "ट्विटर"],
    "linkedin": ["linkedin", "लिंक्डइन"],
    "whatsapp": ["whatsapp web", "web whatsapp", "whatsapp", "whats app", "व्हाट्सएप", "व्हाट्सऐप"],
    "canva": ["canva", "कैनवा"],
    "github": ["github", "गिटहब"],
    "amazon": ["amazon", "अमेज़न", "अमेजन"],
    "flipkart": ["flipkart", "फ्लिपकार्ट"],
    "wikipedia": ["wikipedia", "wiki", "विकिपीडिया"],
    "spotify": ["spotify", "स्पॉटिफाई"],
    "netflix": ["netflix", "नेटफ्लिक्स"],
    "reddit": ["reddit", "रेडिट"],
    "chatgpt": ["chatgpt"],
    "claude": ["claude"],
    "internshala": ["internshala"],
    "naukri": ["naukri"],
    "unstop": ["unstop"],
}

# Desktop programs: a browser page / Docker container can't launch these.
_DESKTOP_APPS = [
    "notepad", "calculator", "calc", "paint", "word", "excel", "powerpoint",
    "outlook", "vs code", "vscode", "visual studio code", "terminal", "cmd",
    "powershell", "file explorer", "task manager", "settings", "camera",
    "vlc", "photoshop", "premiere",
]

_OPEN_TOK = re.compile(r"open|launch|visit|goto|khol\w*|chalan\w*|chalao|chalu|jao|खोल\S*|चलाओ|चालू|जाओ")
_SEARCH_TOK = re.compile(r"search\w*|dhund\w*|dhoond\w*|khoj\w*|सर्च|ढूंढो|ढूँढो|ढूंढ|खोजो|खोज")
_PLAY_TOK = re.compile(r"play|bajao|baja|sunao|suna|lagao|laga|chalao|बजाओ|सुनाओ|लगाओ|चलाओ")

# Filler words trimmed from the START of a search query (after the site
# name and command verbs are removed). Postpositions like "me"/"men"/"for"
# are only trimmed here, never at the END: otherwise "pizza near me" and
# "clothes for men" would lose their last word.
_LEAD = set("""
pe par per on in mein me men se from for ko ke liye and aur phir then also
please pls plz zara jara ek baar bhai yaar bro dost boss sir bhaiya mujhe muje mera meri mere hume humein tum aap ji na
kar karo kardo kr krdo do de dena dijiye kijiye karna karein jaldi ab abhi now goto
पर पे में से को करो कर दो दे प्लीज मुझे तुम आप और फिर ज़रा भाई यार बार
""".split())

# Words trimmed from the END (the command part: "... search karo", "... on").
_TRAIL = set("""
pe par per on mein se from ke liye and aur phir then please pls plz zara jara ji na bhai yaar bro dost boss sir bhaiya
kar karo kardo kr krdo dena dijiye kijiye karna karein jaldi ab abhi now
पर पे में से करो कर प्लीज और फिर ज़रा भाई यार
""".split())
_KAR = {"kar", "karo", "kardo", "kr", "krdo"}
# "... dhundni hai", "... chahiye": sentence endings, never part of the query
_ENDING = {"hai", "hain", "h", "hu", "hoon", "chahiye", "chahta", "chahti", "hoga", "है", "हैं", "चाहिए"}

# Polite openers that carry no meaning for the command.
_PREAMBLE = re.compile(r"^(?:(?:can|could|will|would)\s+you\s+|i\s+(?:want|need)\s+to\s+|please\s+|pls\s+|plz\s+)+")

# "search karke batao ..." / "explain ..." want an ANSWER back, not a new tab.
_REPORT_TOK = re.compile(r"batao|bata|bataiye|batana|tell|explain|samjhao|samjha|summari[sz]e|बताओ|बता|बताइए|समझाओ")

# Harmless leftover words: "mujhe youtube kholna hai" must still just open YouTube.
_HARMLESS = set("""
hai hain h hu hoon chahiye chahta chahti hoga tha the bhi to toh hi mujhe muje mera meri mere
hume humein ko ke ka ki ek ye yeh wo woh baar bhai yaar bro dost boss sir bhaiya na ji
है हैं चाहिए चाहता चाहती तो भी ही मुझे मेरा मेरी मेरे को के का की एक
""".split())

_PUNCT = re.compile(r"[?!,;:\"'“”‘’()\[\]]")
_URL_RE = re.compile(r"https?://[^\s]+")
_DOMAIN_RE = re.compile(
    r"(?<![\w@./-])((?:[a-z0-9-]+\.)+(?:com|in|org|net|io|ai|co|edu|gov|app|dev|me|tv|info|xyz|us|uk)(?:/[^\s]*)?)(?![\w-])"
)


def safe_url(url):
    """Returns the URL if it is a plain http(s) link, else None. Blocks
    javascript:, data:, file:, and 'user@host' tricks."""
    if not isinstance(url, str):
        return None
    url = url.strip()
    if not url or any(ord(c) < 32 or c.isspace() for c in url):
        return None
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or "@" in parsed.netloc:
        return None
    return url


def _alias_pattern(alias):
    if alias.isascii():
        return re.compile(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])")
    return re.compile(re.escape(alias))


_ALIAS_PATTERNS = {
    key: [_alias_pattern(a) for a in aliases] for key, aliases in _ALIASES.items()
}


def _find_site(text):
    """Leftmost site mention; on a tie the longest alias wins ('google maps' beats 'google')."""
    best = None  # (start, -length, key)
    for key, patterns in _ALIAS_PATTERNS.items():
        for pat in patterns:
            m = pat.search(text)
            if m:
                cand = (m.start(), -(m.end() - m.start()), key)
                if best is None or cand < best:
                    best = cand
    return best[2] if best else None


def _is_verb(token):
    return bool(_OPEN_TOK.fullmatch(token) or _SEARCH_TOK.fullmatch(token) or _PLAY_TOK.fullmatch(token))


def _extract_query(text, site_key):
    if site_key:
        for pat in _ALIAS_PATTERNS[site_key]:
            text = pat.sub(" ", text)
    tokens = text.split()
    while tokens and (tokens[0] in _LEAD or _is_verb(tokens[0])):
        tokens.pop(0)
    while tokens:
        last = tokens[-1]
        if _is_verb(last) or last in _TRAIL or last in _ENDING:
            tokens.pop()
        elif last in ("do", "de") and len(tokens) > 1 and (tokens[-2] in _KAR or _is_verb(tokens[-2])):
            tokens.pop()   # "kar do" / "search de" - but NOT a query like "what to do"
        else:
            break
    return " ".join(tokens)


# Desktop programs the laptop helper may launch (keys must match helper/ulo_helper.py APPS).
_APP_ALIASES = {
    # Devanagari spellings (the mic defaults to Hindi, so these are what a spoken command looks like)
    "नोटपैड": ("notepad", "Notepad"), "नोटपेड": ("notepad", "Notepad"),
    "कैलकुलेटर": ("calculator", "Calculator"), "कैल्कुलेटर": ("calculator", "Calculator"),
    "पेंट": ("paint", "Paint"), "वर्ड": ("word", "Word"), "एक्सेल": ("excel", "Excel"),
    "पावरपॉइंट": ("powerpoint", "PowerPoint"), "सेटिंग्स": ("settings", "Settings"),
    "कैमरा": ("camera", "Camera"), "टास्क मैनेजर": ("taskmanager", "Task Manager"),
    "notepad": ("notepad", "Notepad"), "calculator": ("calculator", "Calculator"),
    "calc": ("calculator", "Calculator"), "paint": ("paint", "Paint"), "word": ("word", "Word"),
    "ms word": ("word", "Word"), "excel": ("excel", "Excel"), "ms excel": ("excel", "Excel"),
    "powerpoint": ("powerpoint", "PowerPoint"), "ppt": ("powerpoint", "PowerPoint"),
    "vs code": ("vscode", "VS Code"), "vscode": ("vscode", "VS Code"),
    "visual studio code": ("vscode", "VS Code"), "file explorer": ("explorer", "File Explorer"),
    "explorer": ("explorer", "File Explorer"), "task manager": ("taskmanager", "Task Manager"),
    "settings": ("settings", "Settings"), "camera": ("camera", "Camera"),
}
_APP_KEYS = {k: label for k, label in _APP_ALIASES.values()}
_APP_KEYS.update({"spotify": "Spotify", "whatsapp": "WhatsApp"})   # desktop app only when "app" is said
_UNSUPPORTED_APPS = ["outlook", "terminal", "cmd", "powershell", "vlc", "photoshop", "premiere"]


def normalize_app(name):
    """Maps whatever the AI/user called an app to an allow-listed key, else None."""
    name = " ".join(str(name or "").lower().split())
    if name in _APP_ALIASES:
        return _APP_ALIASES[name]
    if name in _APP_KEYS:
        return name, _APP_KEYS[name]
    return None


def _app_result(key, label, partial=False):
    reply = f"{label} khol raha hoon..."
    if partial:
        reply += " (Baaki kaam, jaise usme type/click karna, main abhi nahi kar sakta.)"
    return {"action": "open_app", "app": key, "label": label, "reply": reply}


def _open_result(label, url):
    return {"action": "open_url", "url": url, "label": label, "reply": f"{label} khol raha hoon..."}


_SEQUENCE_WORDS = {"aur", "and", "phir", "fir", "then", "jaake", "jakar", "karke", "after", "tab"}


def _search_result(site_key, query):
    if any(w in _SEQUENCE_WORDS for w in str(query).lower().split()):
        return None   # multi-step request ("search ... AND apply"), not a plain search: leave it to the browser agent
    label, home, template = SITES[site_key]
    if site_key == "linkedin" and re.search(r"\b(jobs?|internships?)\b", query):
        url = "https://www.linkedin.com/jobs/search/?keywords=" + quote_plus(query)
    elif template:
        url = template.format(q=quote_plus(query))
    else:
        # This site has no simple search URL: search it through Google instead.
        domain = urlparse(home).netloc.removeprefix("www.")
        url = SITES["google"][2].format(q=quote_plus(f"{query} site:{domain}"))
        label = f"{label} (Google ke through)"
    return {
        "action": "open_url", "url": url, "label": label,
        "reply": f"{label} pe '{query}' search kar raha hoon...",
    }


def parse_quick_command(text, assistant_name="ulo"):
    """Returns an action dict for a clear open/search command, else None."""
    if not isinstance(text, str) or not text.strip():
        return None

    raw = text.strip().lower()

    # "Ulo, open youtube" / "hey ulo open youtube": drop the assistant's own name.
    name = re.escape(assistant_name.strip().lower() or "ulo")
    raw = re.sub(r"^(?:(?:hey|hi|hello|ok|okay)[\s,]+)?" + name + r"[\s,]+", "", raw)

    if any(_OPEN_TOK.fullmatch(tok) for tok in _PUNCT.sub(" ", raw).split()):
        m_app = re.search(r"\b(spotify|whatsapp)\s+app\b|\bapp\s+(spotify|whatsapp)\b", raw)
        if m_app:
            key = m_app.group(1) or m_app.group(2)
            rest = " ".join(_PUNCT.sub(" ", raw.replace(m_app.group(0), " ", 1)).split())
            left = [w for w in _extract_query(rest, None).split() if w not in _HARMLESS]
            return _app_result(key, _APP_KEYS[key], partial=bool(left))

    # An explicit link or bare domain, with an "open" verb.
    t_for_verbs = _PREAMBLE.sub("", _PUNCT.sub(" ", raw.replace("go to", "goto")).strip() + " ")
    t_for_verbs = " ".join(t_for_verbs.split())
    tokens = t_for_verbs.split()
    wants_open = any(_OPEN_TOK.fullmatch(tok) for tok in tokens)

    if wants_open:
        m = _URL_RE.search(raw)
        if m and safe_url(m.group(0).rstrip(".,)")):
            url = m.group(0).rstrip(".,)")
            return _open_result(urlparse(url).netloc, url)

    if wants_open:
        d0 = _DOMAIN_RE.search(raw)
        if d0:
            rest = _PUNCT.sub(" ", (raw[:d0.start()] + " " + raw[d0.end():]).replace("go to", "goto"))
            rest = _PREAMBLE.sub("", " ".join(rest.split()) + " ")
            leftover0 = [w for w in _extract_query(" ".join(rest.split()), None).split() if w not in _HARMLESS]
            if not leftover0:
                domain0 = d0.group(1).rstrip(".,)")
                return _open_result(domain0.split("/")[0], "https://" + domain0)

    t = " ".join(tokens)

    if any(_REPORT_TOK.fullmatch(tok) for tok in tokens):
        return None

    wants_search = any(_SEARCH_TOK.fullmatch(tok) for tok in tokens)
    wants_play = any(_PLAY_TOK.fullmatch(tok) for tok in tokens)
    site = _find_site(t)

    # "play despacito" with no site named -> YouTube search
    # (only when the sentence itself STARTS with "play" - not "I want to play cricket")
    starts_with_play = _PUNCT.sub(" ", raw).split()[:1] == ["play"]
    if site is None and starts_with_play and len(tokens) > 1:
        site, wants_play = "youtube", True

    if site:
        searching = wants_search or (wants_play and site in ("youtube", "spotify"))
        if searching:
            query = _extract_query(t, site)
            if query:
                return _search_result(site, query)
        if wants_open or wants_play or wants_search:
            leftover = [w for w in _extract_query(t, site).split() if w not in _HARMLESS]
            if leftover:
                # e.g. "whatsapp kholo aur Rahul ko message bhejo": opening the
                # site alone would silently ignore the second half. Let the AI
                # (which can see the whole request) handle it instead.
                return None
            return _open_result(SITES[site][0], SITES[site][1])
        return None

    # No known site named.
    if wants_open:
        d = _DOMAIN_RE.search(raw)
        if d:
            domain = d.group(1).rstrip(".,)")
            return _open_result(domain.split("/")[0], "https://" + domain)
        padded = f" {t} "
        for alias in sorted(_APP_ALIASES, key=len, reverse=True):
            if f" {alias} " in padded:
                rest = " ".join(padded.replace(f" {alias} ", " ", 1).split())
                left = [w for w in _extract_query(rest, None).split() if w not in _HARMLESS]
                key, label = _APP_ALIASES[alias]
                return _app_result(key, label, partial=bool(left))
        for app in _UNSUPPORTED_APPS:
            if f" {app} " in padded:
                return {"action": "chat", "reply": (f"'{app}' abhi helper ki allowed list mein nahi hai "
                        "(safety ke liye sirf kuch fixed apps khulte hain, jaise Notepad, Calculator, Word, Excel).")}
        return None

    if wants_search:
        query = _extract_query(t, None)
        if query and query not in ("kuch", "kuchh", "something", "anything"):
            return _search_result("google", query)

    return None
