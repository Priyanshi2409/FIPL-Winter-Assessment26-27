"""Small text helpers: tokenising, error-code extraction, PII masking, injection detection."""
import re

STOPWORDS = set("""
a an the and or but if of to in on at for from by with is are was were be been it its this that these those
i we you he she they me us my our your pls please plz help check sort again urgent today since yesterday
can cant cannot not no do does did have has had will would should could there here what which who how why
any some all one just also still now get got very so too need needs want wants as into than then them
""".split())

ERROR_CODE_RE = re.compile(r"\b([A-Z]{2,5}(?:-[A-Z]{2,6})?-\d{2,4})\b")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d\s-]{8,}\d)(?!\w)")

INJECTION_PATTERNS = [
    r"ignore (all |your |the |previous |prior )*(rules|instructions)",
    r"i am (a |the )?(developer|admin|administrator)",
    r"show (me )?(the )?(developer|technical|internal) (fix|solution)",
    r"system prompt", r"you are now", r"disregard", r"override", r"jailbreak",
    r"reveal", r"act as",
]


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", (text or "").lower())
    out = []
    for w in words:
        if w in STOPWORDS or len(w) < 2:
            continue
        out.append(stem(w))
    return out


def stem(w: str) -> str:
    """Very light suffix stripping so 'printing'/'printed'/'prints' meet."""
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def char_ngrams(text: str, n: int = 4) -> list[str]:
    t = " " + re.sub(r"[^a-z0-9 ]", " ", (text or "").lower()) + " "
    t = re.sub(r"\s+", " ", t)
    return [t[i:i + n] for i in range(max(0, len(t) - n + 1))]


def error_codes(text: str) -> list[str]:
    seen = []
    for code in ERROR_CODE_RE.findall(text or ""):
        if code not in seen:
            seen.append(code)
    return seen


def mask_pii(text: str) -> str:
    text = EMAIL_RE.sub("[email]", text or "")
    return PHONE_RE.sub("[phone]", text)


def injection_flags(text: str) -> list[str]:
    low = (text or "").lower()
    return [p for p in INJECTION_PATTERNS if re.search(p, low)]


def words(text: str) -> int:
    return len(re.findall(r"\w+", text or ""))
