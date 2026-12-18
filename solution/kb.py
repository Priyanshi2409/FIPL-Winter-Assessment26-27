"""Knowledge base: past tickets + module notes, turned into searchable documents.

Key idea: the past tickets mix public advice and developer-only repair text in the same
`solution` field ("Assigned developer only: ..."). We split them here, once, so the public
part can never carry the developer part by accident.
"""
import json
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path

from . import config
from .text import error_codes, normalise

DEV_MARKER = re.compile(r"assigned developer only:\s*", re.I)
# Things that look like internal technical identifiers: TABLE_NAMES, service-workers, hotfix ids.
TECH_TOKEN = re.compile(r"\b([A-Z][A-Z0-9]*_[A-Z0-9_]+|[a-z]+(?:-[a-z]+)+-(?:worker|renderer|handler|spooler|refresher|cache)|HF-[\d.]+-\d+|[a-z]+(?:-[a-z]+)*-(?:worker|renderer|handler|spooler|refresher))\b")
NON_SUPPORT_HINTS = re.compile(
    r"project team|account manager|outside erp|client's it team|private network|"
    r"wanted (payroll )?training|requested a|asked for a commercial|new dashboard request|no broken screen",
    re.I,
)

MODULE_NOTE_IDS = {m: f"MOD-{m.upper()}" for m in config.MODULES}


@dataclass
class Doc:
    id: str
    source_type: str            # "ticket" | "module_note"
    module: str | None          # module this doc talks about (best guess, may be None)
    text: str                   # what we search over
    public_summary: str = ""    # safe-to-show text
    public_steps: list = field(default_factory=list)
    dev_fix: str = ""           # developer-only text (empty if none)
    dev_steps: list = field(default_factory=list)
    resolved_by: str | None = None
    error_codes: list = field(default_factory=list)
    config_keys: list = field(default_factory=list)
    non_support: bool = False
    root_cause: str = ""


def split_solution(solution: str) -> tuple[str, str]:
    """Return (public_text, developer_text)."""
    sentences = re.split(r"(?<=[.!?])\s+", solution or "")
    public, dev = [], []
    for s in sentences:
        if DEV_MARKER.search(s):
            dev.append(DEV_MARKER.sub("", s).strip())
        elif TECH_TOKEN.search(s):
            dev.append(s.strip())
        else:
            public.append(s.strip())
    return " ".join(p for p in public if p), " ".join(d for d in dev if d)


def is_technical_step(step: str) -> bool:
    return bool(TECH_TOKEN.search(step)) or bool(re.search(r"\b(hotfix|patch|restart|database|server)\b", step, re.I))


def _module_from_codes(codes: list[str]) -> str | None:
    from .rules import module_from_error_codes
    return module_from_error_codes(codes)


def load_past_tickets(path: str | Path) -> list[Doc]:
    tickets = json.loads(Path(path).read_text(encoding="utf-8"))
    docs = []
    for t in tickets:
        public, dev = split_solution(t.get("solution", ""))
        steps = t.get("resolution_steps") or []
        pub_steps = [s for s in steps if not is_technical_step(s)]
        dev_steps = [s for s in steps if is_technical_step(s)]
        codes = t.get("error_codes") or error_codes(t.get("description", ""))
        non_support = bool(NON_SUPPORT_HINTS.search((t.get("root_cause") or "") + " " + (t.get("solution") or "")))
        search_text = " ".join([
            t.get("subject") or "", t.get("description") or "", t.get("attachments_text") or "",
            t.get("root_cause") or "", public, " ".join(pub_steps), " ".join(codes),
            " ".join(t.get("config_keys") or []),
        ])
        docs.append(Doc(
            id=t["ticket_id"], source_type="ticket",
            module=_module_from_codes(codes) or (t.get("module") if t.get("module") in config.MODULES else None),
            text=normalise(search_text), public_summary=public, public_steps=pub_steps,
            dev_fix=dev, dev_steps=dev_steps, resolved_by=t.get("resolved_by_role"),
            error_codes=codes, config_keys=t.get("config_keys") or [], non_support=non_support,
            root_cause=t.get("root_cause") or "",
        ))
    return docs


def load_module_notes(modules_dir: Path = config.MODULES_DIR) -> list[Doc]:
    """Each module note is split into small chunks (one per bullet / paragraph) for precise
    retrieval, but every chunk is cited with the official note ID, e.g. MOD-FINANCE."""
    docs = []
    for module in config.MODULES:
        path = Path(modules_dir) / f"{module}.txt"
        if not path.exists():
            continue
        raw = path.read_text(encoding="utf-8")
        chunks = [c.strip() for c in re.split(r"\n\s*\n|\n(?=- )", raw) if c.strip()]
        for i, chunk in enumerate(chunks):
            clean = chunk.lstrip("- ").strip()
            # Bullets look like "Problem: fix". Keep the fix as the public advice.
            fix = clean.split(":", 1)[1].strip() if ":" in clean[:120] else clean
            docs.append(Doc(
                id=MODULE_NOTE_IDS[module], source_type="module_note", module=module,
                text=normalise(clean), public_summary=normalise(fix), public_steps=[],
                resolved_by="functional",
            ))
            docs[-1].__dict__["chunk_no"] = i
    return docs


def to_json(docs: list[Doc]) -> list[dict]:
    out = []
    for d in docs:
        item = asdict(d)
        item["chunk_no"] = d.__dict__.get("chunk_no")
        out.append(item)
    return out


def from_json(items: list[dict]) -> list[Doc]:
    docs = []
    for it in items:
        chunk_no = it.pop("chunk_no", None)
        d = Doc(**it)
        d.__dict__["chunk_no"] = chunk_no
        docs.append(d)
    return docs


def valid_ids(docs: list[Doc]) -> set[str]:
    return {d.id for d in docs}
