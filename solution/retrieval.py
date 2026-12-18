"""Hybrid retrieval, no external services needed.

Three signals are combined:
1. BM25 on words        - good at exact business words ("bank upload", "payslip").
2. TF-IDF on char 4-grams - a cheap "fuzzy / vector" signal, robust to typos and Hinglish spelling.
3. Error-code graph     - tickets that share an error code (e.g. FIN-BANK-014) are linked directly.

Ranking uses Reciprocal Rank Fusion of (1) and (2) plus a boost from (3).
A separate absolute `relevance` score (0-1, cosine based) is kept so the confidence
score can say "the best match is still weak".
"""
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from . import config
from .kb import Doc, from_json, load_module_notes, load_past_tickets, to_json
from .text import char_ngrams, tokens

INDEX_FILE = "kb_index.json"


class Index:
    def __init__(self, docs: list[Doc]):
        self.docs = docs
        self.tok = [tokens(d.text) for d in docs]
        self.chr = [char_ngrams(d.text) for d in docs]
        n = len(docs)
        self.avgdl = sum(len(t) for t in self.tok) / max(n, 1)
        df = Counter(w for t in self.tok for w in set(t))
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}
        cdf = Counter(g for t in self.chr for g in set(t))
        self.cidf = {g: math.log((n + 1) / (c + 1)) + 1 for g, c in cdf.items()}
        self.wvec = [self._vec(t, self.idf) for t in self.tok]
        self.cvec = [self._vec(t, self.cidf) for t in self.chr]
        self.code_graph = defaultdict(list)       # error code -> doc positions
        for i, d in enumerate(docs):
            for code in d.error_codes:
                self.code_graph[code].append(i)

    @staticmethod
    def _vec(toks, idf):
        tf = Counter(toks)
        v = {k: (1 + math.log(c)) * idf.get(k, 1.0) for k, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {k: x / norm for k, x in v.items()}

    @staticmethod
    def _cos(a, b):
        if len(a) > len(b):
            a, b = b, a
        return sum(x * b.get(k, 0.0) for k, x in a.items())

    def _bm25(self, q, i, k1=1.4, b=0.75):
        tf = Counter(self.tok[i])
        dl = len(self.tok[i])
        s = 0.0
        for w in q:
            if w in tf:
                f = tf[w]
                s += self.idf.get(w, 0) * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / self.avgdl))
        return s

    def search(self, query: str, codes: list[str], k: int, source_type: str | None = None):
        q_tok = tokens(query)
        q_w = self._vec(q_tok, self.idf)
        q_c = self._vec(char_ngrams(query), self.cidf)
        cand = [i for i, d in enumerate(self.docs) if source_type is None or d.source_type == source_type]
        bm = {i: self._bm25(q_tok, i) for i in cand}
        cs = {i: 0.55 * self._cos(q_w, self.wvec[i]) + 0.45 * self._cos(q_c, self.cvec[i]) for i in cand}
        r_bm = {i: r for r, i in enumerate(sorted(cand, key=lambda i: -bm[i]))}
        r_cs = {i: r for r, i in enumerate(sorted(cand, key=lambda i: -cs[i]))}
        graph_hits = {i for c in codes for i in self.code_graph.get(c, []) if i in bm}
        scored = []
        for i in cand:
            rrf = 1 / (60 + r_bm[i]) + 1 / (60 + r_cs[i])
            if i in graph_hits:
                rrf += 0.05
            relevance = min(1.0, cs[i] * 1.6 + (0.45 if i in graph_hits else 0.0))
            scored.append((rrf, i, relevance))
        scored.sort(reverse=True)
        results, seen = [], set()
        for rrf, i, rel in scored:
            d = self.docs[i]
            if d.id in seen:          # module-note chunks share one ID; keep the best chunk
                continue
            seen.add(d.id)
            results.append({"doc": d, "relevance": round(rel, 3), "rrf": round(rrf, 5),
                            "bm25": round(bm[i], 3), "code_match": i in graph_hits})
            if len(results) >= k:
                break
        return results


def build_index(tickets_path: str) -> Path:
    docs = load_past_tickets(tickets_path) + load_module_notes()
    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    out = config.INDEX_DIR / INDEX_FILE
    payload = {"tickets_path": str(tickets_path), "docs": to_json(docs)}
    # sort_keys + fixed input order => running `index` twice gives a byte-identical file.
    out.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False), encoding="utf-8")
    return out


_CACHE: Index | None = None


def load_index() -> Index:
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    path = config.INDEX_DIR / INDEX_FILE
    if not path.exists():
        # Friendly fallback: build from the default knowledge base if the user skipped `index`.
        build_index(str(config.DATA_DIR / "tickets" / "past_tickets.json"))
    payload = json.loads(path.read_text(encoding="utf-8"))
    _CACHE = Index(from_json(payload["docs"]))
    return _CACHE
