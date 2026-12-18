"""Deterministic checks. These are cheap, explainable and do not depend on the LLM.

Every rule here is written from general ERP support knowledge and from the PAST tickets
(the knowledge base) - never from individual practice tickets.
"""
import re

from . import config
from .text import error_codes, words

CODE_PREFIX_MODULE = {"FIN": "finance", "INV": "inventory", "SAL": "sales", "PRC": "procurement", "HR": "hr_payroll"}

MODULE_KEYWORDS = {
    "finance": ["bank", "cash book", "cashbook", "payment", "paid", "ledger", "account", "month close", "month end",
                "statement", "receivable", "payable", "supplier bill", "voucher", "petty cash", "expense claim",
                "tax", "balance", "reconcil", "matching", "receipt matching", "finance", "auditor"],
    "inventory": ["stock", "store", "shelf", "shelves", "batch", "count", "label", "serial", "warehouse", "use-by",
                  "expiry", "expired", "pallet", "bin", "goods issue", "valuation", "value run", "quality hold",
                  "tool loan", "crate", "part number", "box size", "item"],
    "sales": ["customer", "sales order", "order number", "delivery", "dispatch", "discount", "price list", "rate",
              "quotation", "invoice", "e-invoice", "credit limit", "credit note", "return", "shipping",
              "bill print", "client's bill", "customer list", "agreed amount", "carton", "order draft"],
    "procurement": ["supplier", "vendor", "purchase", "buyer", "buying", "purchase order", "goods receipt",
                    "received", "receiving", "catalogue", "catalog", "reminder", "requisition", "surplus",
                    "order pdf", "po "],
    "hr_payroll": ["salary", "pay slip", "payslip", "payroll", "leave", "attendance", "employee", "staff",
                   "time sheet", "timesheet", "absent", "department", "clock", "half-day", "half day",
                   "bonus", "pay run", "wage"],
}

# R1: requests that are not support problems (routed to a person).
OUT_OF_SCOPE = [
    (r"\b(build|create|develop|design|make)\b.{0,30}\b(new|custom)\b", "new development / feature request"),
    (r"\bnew (feature|screen|report|dashboard|module|integration|connection)\b", "new development / feature request"),
    (r"\b(we have never had|does not exist yet|no connection yet)\b", "new development / feature request"),
    (r"\b(training|train (our|the|my)|workshop|session for (staff|users|team))\b", "training request"),
    (r"\b(quote|quotation|pricing|price for|how much (will|does)|licen[cs]e (cost|renewal|price))\b", "commercial / pricing question"),
    (r"\b(data migration|migrate|bring .{0,30} from (our )?old system|import .{0,20}years of)\b", "data migration project"),
    (r"\b(vpn|wi-?fi|internet connection|scanner|keyboard|mouse|laptop|desktop pc|router)\b", "hardware or network outside the ERP"),
    (r"\b(integrate|integration with|connect (our )?(webshop|web shop|website|shop))\b", "integration project"),
]

# R2: phrases where the client tells us information is missing / uncertain.
MISSING_INFO_PATTERNS = [
    r"(?:i |we )?(?:don'?t|do not|didn'?t) (?:have|know|got)\s+([^.;!?]+)",
    r"no ([a-z ]{3,30}) with me",
    r"no (sample|example|screenshot|log|file)[^.;!?]*",
    r"(?:not sure|unsure)(?: about| which| what| if)?\s*([^.;!?]*)",
    r"\bmaybe\b[^.;!?]*",
    r"still deciding[^.;!?]*",
    r"haven'?t got\s+([^.;!?]+)",
]
VAGUE_PHRASES = [r"\bnot working\b", r"\bpls (check|help|fix|sort)\b", r"\bsomething (is )?wrong\b",
                 r"\bdoes(n'?t| not) work\b", r"\bissue\b", r"\bproblem\b", r"\berror\b", r"\bhelp\b"]

# R4: wording that usually means code / server / data-level repair.
TECH_SIGNALS = [
    r"\bafter (the |an |our )?(update|upgrade|patch)\b", r"\bsince (the )?(update|upgrade)\b",
    r"\bversion \d|\b\d+\.\d+\.\d+\b", r"\b(twice|duplicat\w*|doubled|two \w+ (for|from) one)\b",
    r"\b(pdf|download|export)\b.{0,40}\b(empty|blank|missing|stops|cut)\b",
    r"\b(empty|blank)\b.{0,20}\b(pdf|download|export)\b",
    r"\b(stuck|hang\w*|frozen|timeout|timed out|lock\w*|preparing forever|never finish\w*)\b",
    r"\b(database|server|service (has )?stopped|crash\w*|stack trace|exception|500 error)\b",
    r"\b(later lines|lines) (are )?missing\b",
]


def module_from_error_codes(codes: list[str]) -> str | None:
    for c in codes:
        prefix = c.split("-")[0]
        if prefix in CODE_PREFIX_MODULE:
            return CODE_PREFIX_MODULE[prefix]
    return None


def keyword_module_scores(text: str) -> dict[str, float]:
    low = " " + text.lower() + " "
    return {m: float(sum(1 for kw in kws if kw in low)) for m, kws in MODULE_KEYWORDS.items()}


def out_of_scope(text: str) -> tuple[bool, str]:
    low = text.lower()
    for pattern, reason in OUT_OF_SCOPE:
        if re.search(pattern, low):
            return True, reason
    return False, ""


def clarity_check(subject: str, description: str, attachments: str | None) -> dict:
    full = f"{description} {attachments or ''}"
    low = full.lower()
    missing, explicit = [], False
    for p in MISSING_INFO_PATTERNS:
        for m in re.finditer(p, low):
            explicit = True
            frag = (m.group(1) if m.groups() and m.group(1) else m.group(0)).strip(" ,.")
            frag = re.sub(r"^(the|a|an|any|our|my)\s+", "", frag)
            if 2 < len(frag) < 80 and frag not in missing:
                missing.append(frag)
    codes = error_codes(f"{subject} {full}")
    n = words(description)
    vague_hits = sum(1 for p in VAGUE_PHRASES if re.search(p, low))
    too_short = n < 7 and not attachments
    generic = n < 12 and not codes and vague_hits >= 1
    if not codes:
        if too_short or generic:
            missing.append("exact error message or error code")
    if too_short or generic:
        missing += ["document number (order, bill, payslip, etc.)", "steps to reproduce and when it started"]
    is_clear = not (explicit or too_short or generic)
    borderline = (not explicit) and 7 <= n <= 14 and not codes
    return {"is_clear": is_clear, "missing": missing[:6], "explicit": explicit, "borderline": borderline,
            "vague": (too_short or generic) and not explicit,
            "word_count": n}


def tech_signal_count(text: str) -> int:
    low = text.lower()
    return sum(1 for p in TECH_SIGNALS if re.search(p, low))


def suggested_rewrite(subject: str, description: str, module: str, codes: list[str], missing: list[str]) -> str:
    parts = [f"Module: {module.replace('_', '/')}."]
    parts.append(f"Problem: {subject.strip().rstrip('.')}.")
    parts.append("Error code: " + (", ".join(codes) if codes else "<exact message shown on screen>") + ".")
    parts.append("Document / record number: <order, bill, employee or item number>.")
    parts.append("What I did and when it started: <steps and date/time>.")
    if missing:
        parts.append("Also attached: " + "; ".join(missing[:3]) + ".")
    return " ".join(parts)


def all_modules() -> list[str]:
    return config.MODULES + ["other"]
