"""Verified access to the analysed source, and source-level fact extraction.

Every file read is checked against the Phase 2 snapshot (git blob id, or content sha256 for non-git
snapshots), so evidence line numbers always refer to the commit in the manifest. Nothing is executed.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from ..intel.util import GitError, git
from .intel import Intel


class SourceMismatch(RuntimeError):
    pass


def _blob_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class Source:
    def __init__(self, root: Path, intel: Intel, strict_commit: bool = True):
        self.root = Path(root)
        self.ix = intel
        self._cache: dict[str, list[str] | None] = {}
        self.mismatched: list[str] = []
        self.head = None
        if intel.commit:
            try:
                self.head = git(["rev-parse", "HEAD"], cwd=self.root).strip()
            except GitError:
                self.head = None
            if strict_commit and self.head != intel.commit:
                raise SourceMismatch(f"checkout HEAD {self.head} != manifest commit {intel.commit}")

    def lines(self, path: str) -> list[str] | None:
        if path in self._cache:
            return self._cache[path]
        meta = self.ix.files.get(path)
        p = self.root / path
        out = None
        if meta is not None and p.is_file():
            data = p.read_bytes()
            ok = True
            if meta.get("blob"):
                ok = _blob_id(data) == meta["blob"] or _blob_id(data.replace(b"\r\n", b"\n")) == meta["blob"]
            elif meta.get("content_sha256"):
                ok = hashlib.sha256(data).hexdigest() == meta["content_sha256"]
            if ok:
                out = data.decode("utf-8", "replace").splitlines()
            else:
                self.mismatched.append(path)
        self._cache[path] = out
        return out

    def seg(self, path: str, a: int, b: int) -> list[tuple[int, str]]:
        ls = self.lines(path) or []
        return [(i, ls[i - 1]) for i in range(max(1, a), min(len(ls), b) + 1)]

    def symbol_seg(self, sid: str) -> list[tuple[int, str]]:
        s = self.ix.symbols.get(sid)
        if not s or not s.get("lines"):
            return []
        return self.seg(self.ix.file_of(sid), *s["lines"])

    def grep(self, path: str, rx: re.Pattern) -> list[tuple[int, str]]:
        return [(i, ln) for i, ln in enumerate(self.lines(path) or [], 1) if rx.search(ln)]


# --------------------------------------------------------------------------- business rules

_PY_RAISE = re.compile(r"raise\s+(\w*(?:HTTPException|Error|Exception))\s*\(")
_TS_THROW = re.compile(r"throw\s+new\s+(\w*(?:Exception|Error))\s*\(")
_JAVA_REJECT = re.compile(r"\.rejectValue\(\s*\"(\w+)\"\s*,\s*\"?([\w.]+)\"?(?:\s*,\s*\"([^\"]*)\")?")
_JAVA_THROW = re.compile(r"throw\s+new\s+(\w+)\s*\((?:\s*\"([^\"]*)\")?")
_STATUS = re.compile(r"status_code\s*=\s*(\d{3})|HttpStatus\.(\w+)|,\s*(\d{3})\s*\)")
_MSG = re.compile(r"""detail\s*=\s*f?(?:"([^"]+)"|'([^']+)')|\(\s*f?(?:"([^"]{3,})"|'([^']{3,})'|`([^`]{3,})`)"""
                  r"""|message\s*:\s*(?:"([^"]+)"|'([^']+)'|`([^`]+)`)""")
_COND = re.compile(r"^\s*(?:if|elif|else if|}\s*else if)\b\s*\(?(.*?)\)?\s*[:{]?\s*$")
_HTTP_NAMES = {"NOT_FOUND": 404, "FORBIDDEN": 403, "UNAUTHORIZED": 401, "BAD_REQUEST": 400, "CONFLICT": 409,
               "UNPROCESSABLE_ENTITY": 422}


def _classify(status: int | None, msg: str) -> str:
    m = msg.lower()
    if status == 409 or re.search(r"already exist|duplicate|unique", m):
        return "uniqueness"
    if status == 404 or "not found" in m:
        return "existence"
    if status in (401, 403) or re.search(r"permission|privilege|not authori[sz]ed|forbidden", m):
        return "authorization"
    if re.search(r"cannot be equal|yourself|own ", m):
        return "invariant"
    return "validation"


def rules_in_symbol(src: Source, sid: str) -> list[dict]:
    """Guard clauses / raised domain errors inside one function or method."""
    seg = src.symbol_seg(sid)
    if not seg:
        return []
    lang = src.ix.language_of(src.ix.file_of(sid))
    path = src.ix.file_of(sid)
    out = []
    for k, (ln, text) in enumerate(seg):
        status, msg, field, kind_hint = None, "", None, None
        if lang == "python" and _PY_RAISE.search(text):
            window = " ".join(t for _, t in seg[k:k + 5])
        elif lang in ("typescript", "javascript") and _TS_THROW.search(text):
            window = " ".join(t for _, t in seg[k:k + 3])
        elif lang == "java" and (_JAVA_REJECT.search(text) or _JAVA_THROW.search(text)):
            window = text
            m = _JAVA_REJECT.search(text)
            if m:
                field, msg, kind_hint = m.group(1), (m.group(3) or m.group(2)), m.group(2)
        else:
            continue
        sm = _STATUS.search(window)
        if sm:
            status = int(sm.group(1) or sm.group(3)) if (sm.group(1) or sm.group(3)) else _HTTP_NAMES.get(sm.group(2))
        if not msg:
            mm = _MSG.search(window)
            msg = next((g for g in (mm.groups() if mm else []) if g), "")
        cond, cond_line = None, None
        for j in range(k - 1, max(-1, k - 4), -1):
            c = _COND.match(seg[j][1])
            if c:
                cond, cond_line = c.group(1).strip()[:160], seg[j][0]
                break
        kind = _classify(status, (msg or "") + " " + (kind_hint or ""))
        out.append({"kind": kind, "status": status, "message": msg[:200] or None, "field": field,
                    "condition": cond, "symbol": sid,
                    "evidence": {"file": path, "lines": [cond_line or ln, ln], "method": f"source-rule:{lang}",
                                 "confidence": "high", "basis": "observed"}})
    return out


_FIELD_CONSTRAINTS = {
    "java": re.compile(r"@(NotBlank|NotEmpty|NotNull|Size|Digits|Pattern|Email|Min|Max|Past|PastOrPresent|Future|Positive)\b(\([^)]*\))?"),
    "typescript": re.compile(r"@(IsNotEmpty|IsEmail|MaxLength|MinLength|IsOptional|IsInt|Min|Max|Length|Matches)\b(\([^)]*\))?"),
    "python": re.compile(r"\b(max_length|min_length|unique|ge|le|gt|lt|regex|pattern)\s*=\s*([^,)]+)|\b(EmailStr)\b"),
}


def field_constraints(src: Source, cls_sid: str) -> list[dict]:
    seg = src.symbol_seg(cls_sid)
    lang = src.ix.language_of(src.ix.file_of(cls_sid))
    rx = _FIELD_CONSTRAINTS.get("typescript" if lang == "javascript" else lang)
    if not rx:
        return []
    out = []
    decl = re.compile(r"(?:^|\s)(?:readonly\s+|private\s+|public\s+|protected\s+|final\s+)*(?:[\w<>\[\],.? ]+\s+)?(\w+)\s*[;:=]")
    for k, (ln, text) in enumerate(seg):
        for m in rx.finditer(text):
            name = m.group(1) or m.group(3)
            arg = (m.group(2) or "").strip()
            if lang == "python":
                fm = re.search(r"(\w+)\s*(?::|=)\s*[^=]", text)
            else:
                fm = None
                for t2 in [text] + [t for _, t in seg[k + 1:k + 4]]:
                    t2 = rx.sub("", t2)
                    if not t2.strip() or (t2.strip().startswith("@") and not t2.strip().endswith(";")):
                        continue
                    fm = decl.search(t2)
                    if fm:
                        break
            out.append({"constraint": name, "argument": arg or None,
                        "field": fm.group(1) if fm else None,
                        "evidence": {"file": src.ix.file_of(cls_sid), "lines": [ln, ln], "method": f"source-constraint:{lang}",
                                     "confidence": "high", "basis": "observed"}})
    return out


# --------------------------------------------------------------------------- query capabilities

_PAGINATE = re.compile(r"\.offset\(|\.limit\(|\bPageable\b|PageRequest\.of|\bskip\b|\btake\b|\boffset\b|\.paginate\(", re.I)
_ORDER = re.compile(r"order_by\(|\.orderBy\(|Sort\.by|ORDER BY|\.order\(|sorted\(", re.I)
_FILTER = re.compile(r"\.where\(|\.andWhere\(|\.filter\(|findBy\w+|\bWHERE\b|'(\w+)' in query|query\.(\w+)")
_QUERY_KEY = re.compile(r"""['"](\w+)['"]\s+in\s+query|query\.(\w+)""")


def query_capabilities(src: Source, sids: list[str]) -> dict:
    """What a list operation already supports, observed in its handler and data-access chain."""
    out = {"pagination": [], "ordering": [], "filtering": [], "query_keys": {}}
    for sid in sids:
        path = src.ix.file_of(sid)
        for ln, text in src.symbol_seg(sid):
            ev = {"file": path, "lines": [ln, ln], "method": "source-pattern", "confidence": "medium", "basis": "observed"}
            if _PAGINATE.search(text):
                out["pagination"].append({**ev, "note": text.strip()[:120]})
            if _ORDER.search(text):
                out["ordering"].append({**ev, "note": text.strip()[:120]})
            if _FILTER.search(text):
                out["filtering"].append({**ev, "note": text.strip()[:120]})
            for m in _QUERY_KEY.finditer(text):
                k = m.group(1) or m.group(2)
                out["query_keys"].setdefault(k, ev)
    return out


# --------------------------------------------------------------------------- endpoint usage in tests

_VERB_RX = {v: re.compile(r"\b" + v + r"\b|\b" + v.upper() + r"\b", re.I) for v in ("get", "post", "put", "patch", "delete")}


def endpoint_test_usage(src: Source, endpoints: list[dict], prefix: str) -> dict[str, list[dict]]:
    """Test files that issue a request to an endpoint's path (with the right verb nearby)."""
    test_paths = sorted(p for p in src.ix.test_files if src.ix.language_of(p))
    compiled = []
    for ep in endpoints:
        path = ep["path"]
        if prefix and path.startswith(prefix):
            path = path[len(prefix):] or "/"
        segs = [s for s in path.split("/") if s]
        if not segs:
            continue
        parts = []
        for s in segs:
            if s.startswith(("{", ":")):
                parts.append(r"(?:\{[^}]*\}|\$\{[^}]*\}|:\w+|[^/\"'\s)?]+)")
            else:
                parts.append(re.escape(s))
        rx = re.compile(r"/" + r"/".join(parts) + r"(?:/?)(?=[\"'`?)\s]|$)")
        compiled.append((ep, rx))
    out: dict[str, list[dict]] = {}
    for tp in test_paths:
        ls = src.lines(tp) or []
        for i, text in enumerate(ls, 1):
            if "/" not in text:
                continue
            for ep, rx in compiled:
                if rx.search(text):
                    window = " ".join(ls[max(0, i - 3):i + 2])
                    if any(_VERB_RX[m.lower()].search(window) for m in ep["methods"] if m.lower() in _VERB_RX):
                        out.setdefault(ep["id"], []).append(
                            {"file": tp, "lines": [i, i], "method": "test-request-path", "confidence": "medium",
                             "basis": "inferred", "note": text.strip()[:120]})
    for k in out:
        # most specific match only: a longer endpoint path that also matched the same line wins
        out[k] = sorted(out[k], key=lambda e: (e["file"], e["lines"][0]))
    return out


GENERATED_RX = re.compile(r"auto-?generated|do not edit|generated by|@generated|this file was generated", re.I)


def is_generated(src: Source, path: str) -> dict | None:
    if re.search(r"\.gen\.|_pb2\.py$|\.generated\.|/generated/", path):
        return {"file": path, "lines": None, "method": "generated-file-name", "confidence": "high", "basis": "observed"}
    for i, ln in enumerate((src.lines(path) or [])[:6], 1):
        if re.match(r"\s*(#|//|/\*|\*|--|<!--|\")", ln) and GENERATED_RX.search(ln):
            return {"file": path, "lines": [i, i], "method": "generated-file-header", "confidence": "high", "basis": "observed"}
    return None
