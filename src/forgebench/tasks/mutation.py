"""Mutation testing restricted to the feature.

Mutants are generated only on lines that the reference patch adds to non-test files, plus the adapter's
hand-written semantic defects. Every mutant is classified before and after it runs:

* ``invalid``     – the mutated program is not well-formed (Python: ``ast.parse`` fails; Java: compilation
                    error reported by the build). Never counted as killed.
* ``equivalent``  – statically identical to the reference (same AST / same token stream). Never run.
* ``killed``      – at least one feature test fails or errors (a timeout also counts, and is flagged).
* ``survived``    – every feature test passes.

Score = killed / (killed + survived). Invalid and equivalent mutants are excluded from both numerator
and denominator, so they cannot inflate the score.
"""

from __future__ import annotations

import ast
import difflib
import hashlib
import re
from dataclasses import dataclass, field

MAX_MUTANTS = 16


@dataclass
class Mutant:
    id: str
    operator: str
    path: str
    line: int | None
    original: str
    mutated: str
    description: str
    kind: str = "operator"            # operator | semantic
    status: str = "pending"           # pending | invalid | equivalent | not_selected | killed | survived
    reason: str = ""
    failing_tests: list[str] = field(default_factory=list)
    seconds: float | None = None
    timed_out: bool = False
    spans: list = field(default_factory=list)   # semantic defects: (start, end) of every matched site

    def to_json(self) -> dict:
        d = {k: getattr(self, k) for k in ("id", "kind", "operator", "path", "line", "original", "mutated", "description",
                                            "status", "reason", "failing_tests", "seconds", "timed_out")}
        if self.kind == "semantic" and self.spans:
            # exact character sites in the formatted reference file, so the defect can be re-applied elsewhere
            # (e.g. Harbor negative checks) without guessing which occurrence was meant
            d["spans"] = [list(s) for s in self.spans]
        return d


# --------------------------------------------------------------------------- patch parsing
def added_lines(patch: str, is_test) -> dict[str, list[int]]:
    """{path: [new-file line numbers added by the patch]} for non-test files."""
    out: dict[str, list[int]] = {}
    path, ln = None, 0
    for line in patch.splitlines():
        if line.startswith("+++ "):
            p = line[4:]
            path = p[2:] if p.startswith("b/") else None
            if path and is_test(path):
                path = None
            continue
        m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
        if m:
            ln = int(m.group(1))
            continue
        if path is None or line.startswith("--- "):
            continue
        if line.startswith("+"):
            out.setdefault(path, []).append(ln)
            ln += 1
        elif line.startswith(" "):
            ln += 1
    return out


def changed_spans(patch: str, is_test) -> dict[str, dict[int, list[tuple[int, int]]]]:
    """{path: {new line number: character spans of changed tokens}} for lines the patch adds to non-test files.

    Each block of consecutive removed/added lines is compared token by token (the removed text against the added
    text, so a signature reflowed over several lines still lines up). Only tokens the reference inserted or replaced
    are mutation sites; an unchanged value that sits on a rewritten line (e.g. an existing `limit = 100`) is not."""
    out: dict[str, dict] = {}
    path, ln = None, 0
    removed: list[str] = []
    added: list[tuple[int, str]] = []

    def flush():
        if path is not None and added:
            a_toks = [t for text in removed for t in _TOK.findall(text)]
            b_toks = []   # (line number, match)
            for n, text in added:
                out.setdefault(path, {}).setdefault(n, [])
                b_toks += [(n, m) for m in _TOK.finditer(text)]
            sm = difflib.SequenceMatcher(None, a_toks, [m.group(0) for _, m in b_toks], autojunk=False)
            for op, _i1, _i2, j1, j2 in sm.get_opcodes():
                if op in ("replace", "insert"):
                    for n, m in b_toks[j1:j2]:
                        out[path][n].append((m.start(), m.end()))
        removed.clear()
        added.clear()

    for line in patch.splitlines():
        if line.startswith(("diff --git ", "+++ ", "--- ", "@@")) and not (added or removed) or line.startswith(("diff --git ", "@@")):
            flush()
            if line.startswith("+++ "):
                p = line[4:]
                path = p[2:] if p.startswith("b/") else None
                if path and is_test(path):
                    path = None
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
            if m:
                ln = int(m.group(1))
            continue
        if path is None:
            continue
        if line.startswith("+"):
            added.append((ln, line[1:]))
            ln += 1
        elif line.startswith("-"):
            removed.append(line[1:])
        elif line.startswith(" "):
            flush()
            ln += 1
    flush()
    return out


_TOK = re.compile(r'"(?:[^"\\]|\\.)*"|\w+|[^\w\s]')


def _touches(spans, start: int, end: int) -> bool:
    return any(start < b and a < end for a, b in spans or [])


# --------------------------------------------------------------------------- operators
def _ops(lang: str) -> list[tuple[str, str, str, str]]:
    """(operator, regex, replacement, description)."""
    common = [
        ("ROR", r"(?<![=!<>])==(?!=)", "!=", "== → !="),
        ("ROR", r"!=", "==", "!= → =="),
        ("ROR", r"(?<=\s)<=(?=\s)", "<", "<= → <"),
        ("ROR", r"(?<=\s)>=(?=\s)", ">", ">= → >"),
        ("ROR", r"(?<=\s)<(?=\s)", "<=", "< → <="),
        ("ROR", r"(?<=\s)>(?=\s)", ">=", "> → >="),
        ("AOR", r"(?<=\s)\+(?=\s)", "-", "+ → -"),
        ("AOR", r"(?<=\s)-(?=\s)", "+", "- → +"),
        ("INT", r"(?<![\w.])([1-9]\d*)(?![\w.])", "INCR", "integer literal n → n+1"),
        ("STR", r'"([^"\\\n]|\\.)+"', "STRMUT", "string literal altered"),
    ]
    if lang == "python":
        return common + [
            ("LCR", r"(?<=\s)and(?=\s)", "or", "and → or"),
            ("LCR", r"(?<=\s)or(?=\s)", "and", "or → and"),
            ("NEG", r"^(\s*(?:el)?if )(.+):$", "NEGIF", "negate if condition"),
            ("NONE", r"is not None", "is None", "is not None → is None"),
            ("NONE", r"is None", "is not None", "is None → is not None"),
            ("BOOL", r"\bTrue\b", "False", "True → False"),
            ("BOOL", r"\bFalse\b", "True", "False → True"),
            ("NOT", r"(?<=\s)not (?=\w)", "", "remove `not`"),
            ("CALL", r"\.icontains\(", ".contains(", "icontains → contains"),
            ("CALL", r"\.lower\(\)", "", "remove .lower()"),
            ("CALL", r"\.strip\(\)", "", "remove .strip()"),
            ("CALL", r"\.desc\(\)", ".asc()", "desc → asc"),
            ("STMT", r"^(\s*)(?!return\b|def\b|class\b|if\b|elif\b|else\b|for\b|while\b|with\b|try\b|except\b|@)(\S.*)$", "PASS",
             "delete statement"),
            ("RET", r"^(\s*)return (?!None\b).+$", "RETNONE", "return value → None"),
        ]
    return common + [
        ("LCR", r"&&", "||", "&& → ||"),
        ("LCR", r"\|\|", "&&", "|| → &&"),
        ("NEG", r"^(\s*(?:\}\s*else\s+)?if \()(.+)(\)\s*\{)$", "NEGIF", "negate if condition"),
        ("BOOL", r"\btrue\b", "false", "true → false"),
        ("BOOL", r"\bfalse\b", "true", "false → true"),
        ("NOT", r"(?<=[\s(])!(?=[\w(])", "", "remove `!`"),
        ("CALL", r"\.strip\(\)", "", "remove .strip()"),
        ("CALL", r"\.equalsIgnoreCase\(", ".equals(", "equalsIgnoreCase → equals"),
        ("STMT", r"^(\s*)((?:this\.|[a-z]\w*\.)[\w.()\"', ]*\);)$", "COMMENT", "delete statement"),
    ]


def _is_code(line: str, lang: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if lang == "python":
        return not (s.startswith("#") or s.startswith('"""') or s.startswith("import ") or s.startswith("from "))
    return not (s.startswith("//") or s.startswith("*") or s.startswith("/*") or s.startswith("import ")
                or s.startswith("package ") or s.startswith("@author"))


def _apply_op(line: str, m: re.Match, repl: str) -> str:
    if repl == "INCR":
        return line[:m.start()] + str(int(m.group(1)) + 1) + line[m.end():]
    if repl == "STRMUT":
        lit = m.group(0)
        inner = lit[1:-1]
        new = '""' if inner else '"x"'
        if inner and len(inner) > 1:
            new = '"' + inner + '_X"'
        return line[:m.start()] + new + line[m.end():]
    if repl == "NEGIF":
        if line.rstrip().endswith("{"):
            return f"{m.group(1)}!({m.group(2)}){m.group(3)}"
        return f"{m.group(1)}not ({m.group(2)}):"
    if repl == "PASS":
        return f"{m.group(1)}pass"
    if repl == "RETNONE":
        return f"{m.group(1)}return None"
    if repl == "COMMENT":
        return f"{m.group(1)}// {m.group(2)}"
    return line[:m.start()] + repl + line[m.end():]


def _in_string(line: str, pos: int) -> bool:
    return line[:pos].count('"') % 2 == 1


def generate(files: dict[str, str], added: dict[str, list[int]], lang: str,
             spans: dict[str, dict[int, list | None]] | None = None) -> tuple[list[Mutant], list[str]]:
    """All operator mutants on added code lines (deterministic order) and the operators with no site.

    With `spans` (from `changed_spans`), a site on a rewritten line is used only if it overlaps a changed token."""
    ops = _ops(lang)
    muts: list[Mutant] = []
    seen = set()
    used_ops = set()
    for path in sorted(added):
        lines = files[path].split("\n")
        depth = _bracket_depth(files[path]) if lang == "python" else {}
        in_doc = False
        for ln in added[path]:
            line = lines[ln - 1]
            if lang == "python" and line.strip().startswith('"""'):
                in_doc = not (line.strip().count('"""') == 2) and not in_doc
                continue
            if in_doc or not _is_code(line, lang):
                continue
            for op, rx, repl, desc in ops:
                for m in re.finditer(rx, line):
                    if op not in ("STR", "STMT", "NEG", "RET") and _in_string(line, m.start()):
                        continue
                    if spans is not None and not _touches(spans.get(path, {}).get(ln), m.start(), m.end()):
                        continue  # the reference did not change this token
                    new = _apply_op(line, m, repl)
                    if new == line:
                        continue
                    if op == "STMT" and lang == "python" and (depth.get(ln, 0) or not _standalone(line)):
                        break  # a continuation line inside brackets: deleting it can only give a syntax error
                    key = (path, ln, new)
                    if key in seen:
                        continue
                    seen.add(key)
                    used_ops.add(op)
                    mid = "M" + hashlib.sha1(f"{path}:{ln}:{new}".encode()).hexdigest()[:8]
                    muts.append(Mutant(mid, op, path, ln, line, new, desc))
                    if op in ("NEG", "STMT", "RET"):
                        break
    not_applicable = sorted({op for op, *_ in ops} - used_ops)
    return muts, not_applicable


def _bracket_depth(text: str) -> dict[int, int]:
    """Open-bracket depth at the start of each line (Python), from the tokenizer."""
    import io
    import tokenize
    out, depth = {}, 0
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            out.setdefault(tok.start[0], depth)
            if tok.type == tokenize.OP and tok.string in "([{":
                depth += 1
            elif tok.type == tokenize.OP and tok.string in ")]}":
                depth -= 1
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return out


def _standalone(line: str) -> bool:
    try:
        ast.parse(line.strip())
        return True
    except SyntaxError:
        return False


def semantic(files: dict[str, str], defects: list[dict]) -> list[Mutant]:
    """Adapter-written semantic defects; `find` matches modulo whitespace (the reference is formatter-normalised)."""
    out = []
    for d in defects:
        text = files.get(d["path"])
        mid = "S" + hashlib.sha1(d["name"].encode()).hexdigest()[:8]
        m = Mutant(mid, "semantic:" + d["name"], d["path"], None, d["find"], d["replace"], d["description"], kind="semantic")
        if text is None:
            m.status, m.reason = "invalid", "file not in reference"
            out.append(m)
            continue
        hits = list(_loose(d["find"]).finditer(text))
        occ = d.get("occurrence")   # None: must be unique; "all": every site; int: that site
        if not hits or (occ is None and len(hits) != 1) or (isinstance(occ, int) and abs(occ) > len(hits)):
            m.status, m.reason = "invalid", f"defect anchor matched {len(hits)}x in the formatted reference"
            out.append(m)
            continue
        chosen = hits if occ == "all" else [hits[occ if occ is not None else 0]]
        m.spans = [(h.start(), h.end()) for h in chosen]
        m.line = text.count("\n", 0, chosen[0].start()) + 1
        m.original = chosen[0].group(0)
        if len(chosen) > 1:
            m.description += f" ({len(chosen)} sites)"
        out.append(m)
    return out


def _loose(find: str) -> re.Pattern:
    toks = re.findall(r"\w+|[^\w\s]", find.strip())
    parts = []
    for t in toks:
        parts.append((r"(?:,\s*)?" if t in ")]}" else "") + re.escape(t))
    return re.compile(r"\s*".join(parts))


def mutate_text(text: str, m: Mutant) -> str:
    if m.kind == "semantic":
        for a, b in sorted(m.spans, reverse=True):
            text = text[:a] + m.mutated.strip() + text[b:]
        return text
    lines = text.split("\n")
    assert lines[m.line - 1] == m.original, (m.path, m.line)
    lines[m.line - 1] = m.mutated
    return "\n".join(lines)


def static_check(original: str, mutated: str, lang: str) -> tuple[str | None, str]:
    """('invalid'|'equivalent'|None, reason) decided without running anything."""
    if lang == "python":
        try:
            new = ast.parse(mutated)
        except SyntaxError as e:
            return "invalid", f"SyntaxError: {e.msg} (line {e.lineno})"
        if ast.dump(new) == ast.dump(ast.parse(original)):
            return "equivalent", "identical AST"
        return None, ""
    if _java_tokens(original) == _java_tokens(mutated):
        return "equivalent", "identical token stream"
    if mutated.count("{") != mutated.count("}") or mutated.count("(") != mutated.count(")"):
        return "invalid", "unbalanced brackets"
    return None, ""


def _java_tokens(src: str) -> list[str]:
    src = re.sub(r"//[^\n]*|/\*.*?\*/", " ", src, flags=re.S)
    return re.findall(r'"(?:[^"\\]|\\.)*"|\w+|[^\w\s]', src)


def select(muts: list[Mutant], cap: int = MAX_MUTANTS) -> list[Mutant]:
    """Semantic defects first, then operator mutants round-robin by operator (deterministic)."""
    cand = [m for m in muts if m.status == "pending"]
    sem = [m for m in cand if m.kind == "semantic"]
    by_op: dict[str, list[Mutant]] = {}
    for m in cand:
        if m.kind != "semantic":
            by_op.setdefault(m.operator, []).append(m)
    order = sem[:]
    queues = [by_op[k] for k in sorted(by_op)]
    while any(queues):
        for q in queues:
            if q:
                order.append(q.pop(0))
    chosen = order[:max(cap, len(sem))]
    for m in cand:
        if m not in chosen:
            m.status, m.reason = "not_selected", f"over the cap of {cap} mutants"
    return chosen


def score(muts: list[Mutant]) -> dict:
    c = {s: sum(1 for m in muts if m.status == s) for s in ("killed", "survived", "invalid", "equivalent", "not_selected", "pending")}
    valid = c["killed"] + c["survived"]
    return {"generated": len(muts), **c, "operator_mutants": sum(1 for m in muts if m.kind == "operator"),
            "semantic_defects": sum(1 for m in muts if m.kind == "semantic"),
            "semantic_killed": sum(1 for m in muts if m.kind == "semantic" and m.status == "killed"),
            "semantic_valid": sum(1 for m in muts if m.kind == "semantic" and m.status in ("killed", "survived")),
            "timeouts_counted_as_killed": sum(1 for m in muts if m.status == "killed" and m.timed_out),
            "semantic_killed_by_timeout": sum(1 for m in muts if m.kind == "semantic" and m.status == "killed" and m.timed_out),
            "score": round(c["killed"] / valid, 4) if valid else None,
            # the gate uses this: a timeout may be an infinite loop or a paused host, so it never helps a task pass
            "score_without_timeouts": round((c["killed"] - sum(1 for m in muts if m.status == "killed" and m.timed_out)) / valid, 4)
            if valid else None}
