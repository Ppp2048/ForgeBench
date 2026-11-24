"""Python adapter (tree-sitter-python)."""

from __future__ import annotations

import tree_sitter as ts
import tree_sitter_python as tsp

from .base import Adapter, SymbolTable, field, line, span, text

_LANG = ts.Language(tsp.language())
_PARSER = ts.Parser(_LANG)
_DEF_TYPES = ("function_definition", "class_definition")
_INTERFACE_BASES = {"Protocol", "typing.Protocol", "ABC", "abc.ABC"}


def py_literal(node: ts.Node | None, limit: int = 160) -> dict:
    """Literal value of an argument: {"str": s} | {"list": [...]} | {"expr": text}."""
    if node is None:
        return {"expr": ""}
    t = node.type
    if t == "string":
        raw = text(node)
        prefix = raw[: len(raw) - len(raw.lstrip("rRbBuUfF"))].lower()
        if "f" in prefix:
            return {"expr": text(node, limit)}
        return {"str": "".join(text(c) for c in node.named_children if c.type == "string_content")}
    if t == "concatenated_string":
        parts = [py_literal(c) for c in node.named_children]
        if all("str" in p for p in parts):
            return {"str": "".join(p["str"] for p in parts)}
    if t in ("list", "tuple", "set"):
        items = [py_literal(c) for c in node.named_children]
        if items and all("str" in i for i in items):
            return {"list": [i["str"] for i in items]}
    return {"expr": text(node, limit)}


def py_args(arg_list: ts.Node | None, max_pos: int = 4) -> tuple[list, dict]:
    pos, kw = [], {}
    if arg_list is None or arg_list.type != "argument_list":
        return pos, kw
    for c in arg_list.named_children:
        if c.type == "keyword_argument":
            kw[text(field(c, "name"))] = py_literal(field(c, "value"))
        elif c.type == "comment":
            continue
        elif len(pos) < max_pos:
            pos.append(py_literal(c))
    return pos, kw


def _decorator(dec: ts.Node) -> dict:
    expr = next((c for c in dec.named_children if c.type != "comment"), None)
    if expr is not None and expr.type == "call":
        args, kwargs = py_args(field(expr, "arguments"))
        d = {"name": text(field(expr, "function"), 120), "line": line(dec)}
        if args:
            d["args"] = args
        if kwargs:
            d["kwargs"] = kwargs
        return d
    return {"name": text(expr, 120), "line": line(dec)}


def _visibility(name: str) -> str:
    if name.startswith("__") and name.endswith("__"):
        return "special"
    if name.startswith("_"):
        return "private"
    return "public"


def _params(params: ts.Node | None) -> list[dict]:
    out = []
    if params is None:
        return out
    for p in params.named_children:
        rec: dict = {}
        if p.type == "identifier":
            rec["name"] = text(p)
        elif p.type in ("typed_parameter", "typed_default_parameter", "default_parameter"):
            name = field(p, "name") or next((c for c in p.named_children
                                             if c.type == "identifier"), None)
            rec["name"] = text(name)
            if field(p, "type") is not None:
                rec["type"] = text(field(p, "type"), 120)
            if field(p, "value") is not None:
                rec["default"] = text(field(p, "value"), 120)
        elif p.type in ("list_splat_pattern", "dictionary_splat_pattern"):
            rec["name"] = text(p)
        else:
            continue
        out.append(rec)
    return out


class PythonAdapter(Adapter):
    name = "python"
    version = "1"
    extensions = (".py", ".pyi")
    grammar_package = "tree-sitter-python"

    def parser_for(self, path: str) -> ts.Parser:
        return _PARSER

    def module_name(self, path: str, ctx: dict) -> str:
        """Dotted module name. Walk up while the parent directory is a package (has
        ``__init__.py``); otherwise use the path below a detected source root."""
        pkg_dirs: set[str] = ctx.get("py_package_dirs", set())
        parts = path.split("/")
        stem = parts[-1].rsplit(".", 1)[0]
        dirs = parts[:-1]
        i = len(dirs)
        while i > 0 and "/".join(dirs[:i]) in pkg_dirs:
            i -= 1
        if i < len(dirs):
            mod = dirs[i:] + ([] if stem == "__init__" else [stem])
        else:
            rel = dirs
            for root in sorted(ctx.get("py_source_roots", []), key=len, reverse=True):
                rp = root.split("/") if root else []
                if dirs[: len(rp)] == rp:
                    rel = dirs[len(rp):]
                    break
            mod = rel + ([] if stem == "__init__" else [stem])
        return ".".join(mod) or stem

    def _extract(self, root: ts.Node, path: str, facts: dict, ctx: dict) -> None:
        st = SymbolTable(path, facts)
        bindings: dict[str, dict] = {}
        ident_uses: dict[tuple[str, str | None], int] = {}
        extras = facts["extras"]
        top_names: set[str] = set()

        # work items: (node, scope_sid, class_sid, qual_prefix, decorators, outer_node)
        stack: list = [(c, None, None, "", None, None) for c in reversed(root.children)]
        while stack:
            node, scope, cls, prefix, decs, outer = stack.pop()
            t = node.type

            if t == "decorated_definition":
                defn = field(node, "definition")
                d = [_decorator(c) for c in node.named_children if c.type == "decorator"]
                for dc in node.named_children:
                    if dc.type == "decorator":
                        stack.append((dc, scope, cls, prefix, None, None))
                if defn is not None:
                    stack.append((defn, scope, cls, prefix, d, node))
                continue

            if t in _DEF_TYPES:
                name = text(field(node, "name"))
                qual = f"{prefix}{name}"
                at_class_level = cls is not None and scope == cls
                anchor = outer or node
                if t == "class_definition":
                    bases, kw = py_args(field(node, "superclasses"), max_pos=20)
                    base_txt = [b.get("str") or b.get("expr") for b in bases]
                    kind = "interface" if _INTERFACE_BASES & set(base_txt) else "class"
                    sid = st.add(name, qual, kind, anchor, scope, visibility=_visibility(name),
                                 decorators=decs, bases=base_txt, class_kwargs=kw or None,
                                 docstring=_docstring(field(node, "body")))
                    new_cls = sid
                else:
                    kind = "method" if at_class_level else "function"
                    params = field(node, "parameters")
                    rtype = field(node, "return_type")
                    is_async = any(c.type == "async" for c in node.children)
                    sig = text(params, 200) + (f" -> {text(rtype, 80)}" if rtype else "")
                    sid = st.add(name, qual, kind, anchor, scope, visibility=_visibility(name),
                                 decorators=decs, signature=sig, params=_params(params),
                                 is_async=is_async or None, docstring=_docstring(field(node, "body")))
                    new_cls = None
                if scope is None:
                    top_names.add(name)
                body = field(node, "body")
                for c in reversed(node.children):
                    if (body is not None and c == body) or c.type in ("identifier", "def", "class", ":", "async"):
                        continue
                    stack.append((c, scope, cls, prefix, None, None))
                if body is not None:
                    for c in reversed(body.children):
                        stack.append((c, sid, new_cls, qual + ".", None, None))
                continue

            if t == "import_statement":
                for c in node.named_children:
                    if c.type == "dotted_name":
                        mod = text(c)
                        facts["imports"].append({"module": mod, "kind": "import", "line": line(node),
                                                 "local": scope is not None or None})
                        bindings.setdefault(mod.split(".")[0], {"module": mod.split(".")[0]})
                    elif c.type == "aliased_import":
                        mod, alias = text(field(c, "name")), text(field(c, "alias"))
                        facts["imports"].append({"module": mod, "alias": alias, "kind": "import",
                                                 "line": line(node), "local": scope is not None or None})
                        bindings[alias] = {"module": mod}
                continue

            if t == "import_from_statement":
                mod = text(field(node, "module_name"))
                names = []
                for c in node.children_by_field_name("name"):
                    if c.type == "aliased_import":
                        n, a = text(field(c, "name")), text(field(c, "alias"))
                    else:
                        n, a = text(c), None
                    names.append({"name": n, "alias": a} if a else {"name": n})
                    bindings[a or n.split(".")[-1]] = {"module": mod, "name": n}
                if any(c.type == "wildcard_import" for c in node.children):
                    names.append({"name": "*"})
                facts["imports"].append({"module": mod, "names": names, "kind": "from",
                                         "line": line(node), "local": scope is not None or None})
                continue

            if t == "call":
                fn = field(node, "function")
                args, kwargs = py_args(field(node, "arguments"))
                rec = {"callee": text(fn, 120), "line": line(node), "caller": scope, "kind": "call"}
                if fn is not None and fn.type == "attribute":
                    rec["name"] = text(field(fn, "attribute"))
                    rec["object"] = text(field(fn, "object"), 120)
                elif fn is not None and fn.type == "identifier":
                    rec["name"] = text(fn)
                else:
                    rec["name"] = rec["callee"].rsplit(".", 1)[-1][:60]
                    rec["kind"] = "dynamic"
                if args:
                    rec["args"] = args
                if kwargs:
                    rec["kwargs"] = kwargs
                facts["calls"].append(rec)

            elif t == "expression_statement" and (scope is None or scope == cls):
                asg = node.named_children[0] if node.named_children else None
                if asg is not None and asg.type == "assignment":
                    self._assignment(asg, node, st, scope, cls, prefix, extras, top_names)

            elif t == "type_alias_statement" and scope is None:
                lhs = node.named_children[0] if node.named_children else None
                nm = text(lhs).split("[")[0]
                st.add(nm, prefix + nm, "type_alias", node, scope, visibility=_visibility(nm),
                       value=text(node.named_children[-1], 160))
                top_names.add(nm)

            elif t == "if_statement" and scope is None:
                cond = text(field(node, "condition"))
                if "__name__" in cond and "__main__" in cond:
                    extras["main_guard_line"] = line(node)

            elif t == "identifier":
                key = (text(node), scope)
                if key not in ident_uses:
                    ident_uses[key] = line(node)

            for c in reversed(node.children):
                stack.append((c, scope, cls, prefix, None, None))

        # Python 3 has no visibility keywords: exports are __all__ if present, else public
        # top-level names (inferred).
        dunder_all = extras.get("dunder_all")
        for s in facts["symbols"]:
            if s["parent"] is None:
                exported = s["name"] in dunder_all if dunder_all is not None else s["visibility"] == "public"
                s["exported"] = exported
                if exported:
                    facts["exports"].append({"name": s["name"], "line": s["lines"][0],
                                             "kind": "__all__" if dunder_all is not None else "public-top-level"})
        # references: identifier uses that name an import binding or a top-level definition
        for (name, scope), ln in ident_uses.items():
            if name in bindings or name in top_names:
                facts["refs"].append({"name": name, "line": ln, "caller": scope,
                                      "target": "import" if name in bindings else "local"})
        facts["extras"]["bindings"] = {k: bindings[k] for k in sorted(bindings)}

    def _assignment(self, asg, stmt, st, scope, cls, prefix, extras, top_names):
        left, right, typ = field(asg, "left"), field(asg, "right"), field(asg, "type")
        if left is None or left.type != "identifier":
            return
        name = text(left)
        if name == "__all__" and scope is None and right is not None:
            lit = py_literal(right, 10_000)
            if "list" in lit:
                extras["dunder_all"] = lit["list"]
            return
        value = None
        if right is not None:
            if right.type == "call":
                pos, kw = py_args(field(right, "arguments"))
                value = {"callee": text(field(right, "function"), 120)}
                if pos:
                    value["args"] = pos
                if kw:
                    value["kwargs"] = kw
            else:
                value = {"expr": text(right, 120)}
        kind = "attribute" if scope is not None else "variable"
        if kind == "variable" and typ is not None and text(typ) in ("TypeAlias", "typing.TypeAlias"):
            kind = "type_alias"
        st.add(name, prefix + name, kind, stmt, scope, visibility=_visibility(name),
               type=text(typ, 120) if typ is not None else None, value=value)
        if scope is None:
            top_names.add(name)


def _docstring(body: ts.Node | None) -> str | None:
    if body is None or not body.named_children:
        return None
    first = body.named_children[0]
    if first.type == "expression_statement" and first.named_children and \
            first.named_children[0].type == "string":
        s = py_literal(first.named_children[0]).get("str", "")
        return s.strip().split("\n")[0][:160] or None
    return None
