"""Java adapter (tree-sitter-java)."""

from __future__ import annotations

import re

import tree_sitter as ts
import tree_sitter_java as tsj

from .base import Adapter, SymbolTable, field, line, text

_PARSER = ts.Parser(ts.Language(tsj.language()))
_TYPE_DECLS = {
    "class_declaration": "class", "interface_declaration": "interface",
    "enum_declaration": "enum", "record_declaration": "record",
    "annotation_type_declaration": "annotation",
}
_GENERIC = re.compile(r"<.*>|\[\]|\.\.\.")


def simple_type(t: str) -> str:
    """``java.util.List<Foo>`` -> ``List``; ``Foo[]`` -> ``Foo``."""
    t = _GENERIC.sub("", t or "").strip()
    return t.rsplit(".", 1)[-1]


def java_literal(node: ts.Node | None, limit: int = 160) -> dict:
    if node is None:
        return {"expr": ""}
    if node.type == "string_literal":
        return {"str": "".join(text(c) for c in node.named_children
                               if c.type in ("string_fragment", "escape_sequence"))}
    if node.type == "element_value_array_initializer":
        items = [java_literal(c) for c in node.named_children]
        if all("str" in i for i in items):
            return {"list": [i["str"] for i in items]}
        return {"list_expr": [i.get("str") or i.get("expr") for i in items]}
    return {"expr": text(node, limit)}


def _annotation(node: ts.Node) -> dict:
    d = {"name": text(field(node, "name")), "line": line(node)}
    args = field(node, "arguments")
    if args is not None:
        pos, kw = [], {}
        for c in args.named_children:
            if c.type == "element_value_pair":
                kw[text(field(c, "key"))] = java_literal(field(c, "value"))
            elif c.type != "comment":
                pos.append(java_literal(c))
        if pos:
            d["args"] = pos
        if kw:
            d["kwargs"] = kw
    return d


def _modifiers(node: ts.Node) -> tuple[list[str], list[dict]]:
    mods, anns = [], []
    m = next((c for c in node.children if c.type == "modifiers"), None)
    if m is not None:
        for c in m.children:
            if c.type in ("marker_annotation", "annotation"):
                anns.append(_annotation(c))
            elif c.type not in ("line_comment", "block_comment"):
                mods.append(text(c))
    return mods, anns


def _visibility(mods: list[str], in_interface: bool) -> str:
    for v in ("public", "private", "protected"):
        if v in mods:
            return v
    return "public" if in_interface else "package"


def _params(params: ts.Node | None) -> list[dict]:
    out = []
    for p in (params.named_children if params is not None else []):
        if p.type not in ("formal_parameter", "spread_parameter", "receiver_parameter"):
            continue
        _m, anns = _modifiers(p)
        typ = field(p, "type")
        if typ is None:
            typ = next((c for c in p.named_children if c.type.endswith("type")
                        or c.type == "type_identifier"), None)
        name = field(p, "name")
        if name is None:
            vd = next((c for c in p.named_children if c.type == "variable_declarator"), None)
            name = field(vd, "name") if vd is not None else None
        rec = {"name": text(name), "type": text(typ, 120)}
        if anns:
            rec["decorators"] = anns
        out.append(rec)
    return out


class JavaAdapter(Adapter):
    name = "java"
    version = "1"
    extensions = (".java",)
    grammar_package = "tree-sitter-java"

    def parser_for(self, path: str) -> ts.Parser:
        return _PARSER

    def module_name(self, path: str, ctx: dict) -> str:
        return path.rsplit(".", 1)[0]  # replaced by package.Class once the package is known

    def _extract(self, root: ts.Node, path: str, facts: dict, ctx: dict) -> None:
        st = SymbolTable(path, facts)
        bindings: dict[str, dict] = {}
        package = ""
        type_uses: dict[tuple[str, str | None], int] = {}
        mains = []

        stack: list = [(c, None, None, "", False) for c in reversed(root.children)]
        while stack:
            node, scope, cls, prefix, in_iface = stack.pop()
            t = node.type
            if t == "package_declaration":
                package = text(next((c for c in node.named_children
                                     if c.type in ("scoped_identifier", "identifier")), None))
                continue
            if t == "import_declaration":
                is_static = any(c.type == "static" for c in node.children)
                name = text(next((c for c in node.named_children
                                  if c.type in ("scoped_identifier", "identifier")), None))
                wildcard = any(c.type == "asterisk" for c in node.named_children)
                facts["imports"].append({"module": name, "line": line(node),
                                         "kind": ("static-" if is_static else "") +
                                                 ("wildcard" if wildcard else "import")})
                if not wildcard:
                    owner, _, last = name.rpartition(".")
                    bindings[last] = ({"module": owner, "name": last, "static": True} if is_static
                                      else {"module": name})
                continue

            if t in _TYPE_DECLS:
                name = text(field(node, "name"))
                kind = _TYPE_DECLS[t]
                mods, anns = _modifiers(node)
                bases, impls = [], []
                sc = field(node, "superclass")
                if sc is not None:
                    bases = [text(c, 120) for c in sc.named_children]
                for c in node.named_children:
                    if c.type in ("super_interfaces", "extends_interfaces"):
                        tl = next((x for x in c.named_children if x.type == "type_list"), c)
                        names = [text(x, 120) for x in tl.named_children]
                        (bases if kind == "interface" else impls).extend(names)
                sid = st.add(name, prefix + name, kind, node, scope,
                             visibility=_visibility(mods, in_iface), modifiers=mods,
                             decorators=anns, bases=bases, implements=impls,
                             exported="public" in mods or None)
                body = field(node, "body")
                if t == "record_declaration":
                    for p in _params(field(node, "parameters")):
                        st.add(p["name"], f"{prefix}{name}.{p['name']}", "field", node, sid,
                               visibility="private", type=p["type"], modifiers=["final"])
                if body is not None:
                    members = list(body.named_children)
                    for c in members:
                        if c.type == "enum_body_declarations":
                            members.extend(c.named_children)
                    for c in reversed(members):
                        if c.type == "enum_body_declarations":
                            continue
                        stack.append((c, sid, sid, prefix + name + ".", kind in ("interface", "annotation")))
                continue

            if t in ("method_declaration", "constructor_declaration", "compact_constructor_declaration",
                     "annotation_type_element_declaration"):
                name = text(field(node, "name"))
                mods, anns = _modifiers(node)
                params = _params(field(node, "parameters"))
                rtype = text(field(node, "type"), 120) or None
                kind = "method" if t != "constructor_declaration" else "constructor"
                if t == "compact_constructor_declaration":
                    kind = "constructor"
                sig = f"({', '.join(p['type'] + ' ' + p['name'] for p in params)})" + \
                      (f" -> {rtype}" if rtype else "")
                locals_ = {p["name"]: simple_type(p["type"]) for p in params}
                body = field(node, "body")
                if body is not None:
                    for n in _iter_locals(body):
                        locals_.setdefault(n[0], n[1])
                abstract = body is None
                sid = st.add(name, prefix + name, kind, node, scope,
                             visibility=_visibility(mods, in_iface), modifiers=mods + (["abstract"] if abstract and "abstract" not in mods and in_iface else []),
                             decorators=anns, signature=sig, params=params, return_type=rtype,
                             local_types=locals_ or None)
                if name == "main" and "static" in mods and params and "String" in params[0]["type"]:
                    mains.append({"symbol": sid, "line": line(node)})
                for c in reversed(node.children):
                    if c.type in ("identifier", "modifiers"):
                        continue
                    stack.append((c, sid, cls, prefix + name + ".", False))
                continue

            if t in ("field_declaration", "constant_declaration") and cls is not None and scope == cls:
                mods, anns = _modifiers(node)
                typ = text(field(node, "type"), 120)
                for d in node.children_by_field_name("declarator"):
                    nm = text(field(d, "name"))
                    st.add(nm, prefix + nm, "field", node, scope,
                           visibility=_visibility(mods, in_iface), modifiers=mods, decorators=anns,
                           type=typ, value={"expr": text(field(d, "value"), 120)} if field(d, "value") else None)
                for c in reversed(node.children):
                    if c.type != "modifiers":
                        stack.append((c, scope, cls, prefix, False))
                continue

            if t in ("method_invocation", "object_creation_expression"):
                args = field(node, "arguments")
                pos = [java_literal(a) for a in (args.named_children if args is not None else [])
                       if a.type not in ("line_comment", "block_comment")][:4]
                if t == "method_invocation":
                    obj = field(node, "object")
                    rec = {"name": text(field(node, "name")), "line": line(node), "caller": scope,
                           "kind": "call", "callee": text(node, 120).split("(")[0]}
                    if obj is not None:
                        rec["object"] = text(obj, 120)
                else:
                    typ = text(field(node, "type"), 120)
                    rec = {"name": simple_type(typ), "callee": typ, "line": line(node),
                           "caller": scope, "kind": "new"}
                if pos:
                    rec["args"] = pos
                facts["calls"].append(rec)

            elif t in ("type_identifier", "identifier") and scope is not None:
                nm = text(node)
                if t == "type_identifier" or (nm[:1].isupper() and nm in bindings):
                    key = (nm, scope)
                    if key not in type_uses:
                        type_uses[key] = line(node)

            for c in reversed(node.children):
                stack.append((c, scope, cls, prefix, False))

        facts["package"] = package or None
        stem = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        facts["module"] = f"{package}.{stem}" if package else stem
        for (name, scope), ln in type_uses.items():
            facts["refs"].append({"name": name, "line": ln, "caller": scope,
                                  "target": "import" if name in bindings else "type"})
        for s in facts["symbols"]:
            if s["parent"] is None and s.get("visibility") == "public":
                facts["exports"].append({"name": s["name"], "line": s["lines"][0], "kind": "public-type"})
        facts["extras"]["bindings"] = {k: bindings[k] for k in sorted(bindings)}
        if mains:
            facts["extras"]["main_methods"] = mains


def _iter_locals(body: ts.Node):
    stack = [body]
    while stack:
        n = stack.pop()
        if n.type in ("local_variable_declaration", "resource"):
            typ = simple_type(text(field(n, "type")))
            if n.type == "resource":
                yield (text(field(n, "name")), typ)
            for d in n.children_by_field_name("declarator"):
                yield (text(field(d, "name")), typ)
        elif n.type in ("enhanced_for_statement",):
            yield (text(field(n, "name")), simple_type(text(field(n, "type"))))
        elif n.type in ("class_body", "lambda_expression"):
            continue
        stack.extend(n.named_children)
