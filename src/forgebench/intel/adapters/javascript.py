"""JavaScript / TypeScript adapter (tree-sitter-javascript, tree-sitter-typescript).

.js/.jsx/.mjs/.cjs use the JavaScript grammar; .ts/.mts/.cts use TypeScript; .tsx uses TSX.
"""

from __future__ import annotations

import tree_sitter as ts
import tree_sitter_javascript as tsj
import tree_sitter_typescript as tst

from .base import Adapter, SymbolTable, field, line, span, text

_JS = ts.Parser(ts.Language(tsj.language()))
_TS = ts.Parser(ts.Language(tst.language_typescript()))
_TSX = ts.Parser(ts.Language(tst.language_tsx()))

_FUNC_VALUES = ("arrow_function", "function_expression", "function", "generator_function")
_CLASS_TYPES = ("class_declaration", "abstract_class_declaration", "class")
_MEMBER_TYPES = ("method_definition", "method_signature", "abstract_method_signature",
                 "public_field_definition", "field_definition", "property_signature")


def js_literal(node: ts.Node | None, limit: int = 160) -> dict:
    if node is None:
        return {"expr": ""}
    t = node.type
    if t == "string":
        return {"str": "".join(text(c) for c in node.named_children
                               if c.type in ("string_fragment", "escape_sequence"))}
    if t == "template_string" and not any(c.type == "template_substitution"
                                          for c in node.named_children):
        return {"str": "".join(text(c) for c in node.named_children
                               if c.type in ("string_fragment", "escape_sequence"))}
    if t == "array":
        items = [js_literal(c) for c in node.named_children]
        if items and all("str" in i for i in items):
            return {"list": [i["str"] for i in items]}
    if t in ("arrow_function", "function_expression", "function"):
        return {"expr": "<function>"}
    return {"expr": text(node, limit)}


def js_args(args: ts.Node | None, max_pos: int = 10) -> list:
    if args is None or args.type != "arguments":
        return []
    out = []
    for c in args.named_children:
        if c.type == "comment":
            continue
        if len(out) >= max_pos:
            break
        out.append(js_literal(c))
    return out


def _decorator(dec: ts.Node) -> dict:
    expr = next((c for c in dec.named_children if c.type != "comment"), None)
    if expr is not None and expr.type == "call_expression":
        d = {"name": text(field(expr, "function"), 120), "line": line(dec)}
        args = js_args(field(expr, "arguments"))
        if args:
            d["args"] = args
        return d
    return {"name": text(expr, 120), "line": line(dec)}


def _params(params: ts.Node | None) -> list[dict]:
    out = []
    if params is None:
        return out
    for p in params.named_children:
        rec: dict = {}
        if p.type in ("required_parameter", "optional_parameter"):
            pat = field(p, "pattern")
            rec["name"] = text(pat, 60)
            typ = field(p, "type")
            if typ is not None:
                rec["type"] = text(typ, 120).lstrip(": ").strip()
            decs = [_decorator(c) for c in p.named_children if c.type == "decorator"]
            if decs:
                rec["decorators"] = decs
        elif p.type in ("identifier", "assignment_pattern", "rest_pattern", "object_pattern",
                        "array_pattern"):
            rec["name"] = text(p, 60)
        else:
            continue
        out.append(rec)
    return out


class JavaScriptAdapter(Adapter):
    name = "javascript"
    version = "3"
    extensions = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")
    grammar_package = "tree-sitter-javascript+tree-sitter-typescript"

    def language_for(self, path: str) -> str:
        p = path.lower()
        if p.endswith(".tsx"):
            return "tsx"
        if p.endswith((".ts", ".mts", ".cts")):
            return "typescript"
        return "javascript"

    def parser_for(self, path: str) -> ts.Parser:
        lang = self.language_for(path)
        return {"tsx": _TSX, "typescript": _TS}.get(lang, _JS)

    def module_name(self, path: str, ctx: dict) -> str:
        stem = path.rsplit(".", 1)[0]
        if stem.endswith(".d"):
            stem = stem[:-2]
        return stem

    def _extract(self, root: ts.Node, path: str, facts: dict, ctx: dict) -> None:
        st = SymbolTable(path, facts)
        bindings: dict[str, dict] = {}
        ident_uses: dict[tuple[str, str | None], int] = {}
        top_names: set[str] = set()
        default_export: list[str] = []

        # (node, scope, class_sid, prefix, exported, decorators)
        stack: list = [(c, None, None, "", False, None) for c in reversed(root.children)]
        while stack:
            node, scope, cls, prefix, exported, decs = stack.pop()
            t = node.type

            if t == "export_statement":
                is_default = any(c.type == "default" for c in node.children)
                d = [_decorator(c) for c in node.named_children if c.type == "decorator"]
                decl = field(node, "declaration")
                src = field(node, "source")
                if decl is not None:
                    stack.append((decl, scope, cls, prefix, "default" if is_default else True, d))
                    continue
                if src is not None:  # re-export
                    spec = js_literal(src).get("str", text(src))
                    names = [{"name": text(field(s, "name")), "alias": text(field(s, "alias")) or None}
                             for c in node.named_children if c.type == "export_clause"
                             for s in c.named_children if s.type == "export_specifier"]
                    star = any(c.type == "*" for c in node.children)
                    facts["imports"].append({"module": spec, "kind": "reexport", "line": line(node),
                                             "names": names or ([{"name": "*"}] if star else [])})
                    for n in names:
                        facts["exports"].append({"name": n["alias"] or n["name"], "line": line(node),
                                                 "kind": "reexport", "source": spec})
                    if star:
                        facts["exports"].append({"name": "*", "line": line(node), "kind": "reexport",
                                                 "source": spec})
                    continue
                for c in node.named_children:
                    if c.type == "export_clause":
                        for s in c.named_children:
                            if s.type == "export_specifier":
                                nm = text(field(s, "name"))
                                al = text(field(s, "alias")) or nm
                                facts["exports"].append({"name": al, "local": nm, "line": line(node),
                                                         "kind": "named"})
                val = field(node, "value")
                if is_default and val is not None:
                    if val.type == "identifier":
                        default_export.append(text(val))
                    facts["exports"].append({"name": "default", "line": line(node), "kind": "default",
                                             "local": text(val, 80)})
                    stack.append((val, scope, cls, prefix, False, None))
                continue

            if t == "import_statement":
                spec = js_literal(field(node, "source")).get("str", "")
                is_type = any(c.type == "type" for c in node.children)
                names = []
                for clause in node.named_children:
                    if clause.type != "import_clause":
                        continue
                    for c in clause.named_children:
                        if c.type == "identifier":
                            names.append({"name": "default", "alias": text(c)})
                            bindings[text(c)] = {"module": spec, "name": "default"}
                        elif c.type == "namespace_import":
                            al = text(next((x for x in c.named_children if x.type == "identifier"), None))
                            names.append({"name": "*", "alias": al})
                            bindings[al] = {"module": spec}
                        elif c.type == "named_imports":
                            for s in c.named_children:
                                if s.type != "import_specifier":
                                    continue
                                nm = text(field(s, "name"))
                                al = text(field(s, "alias")) or None
                                names.append({"name": nm, "alias": al} if al else {"name": nm})
                                bindings[al or nm] = {"module": spec, "name": nm}
                facts["imports"].append({"module": spec, "names": names, "line": line(node),
                                         "kind": "import-type" if is_type else "import"})
                continue

            if t in ("function_declaration", "generator_function_declaration",
                     "function_signature"):
                name = text(field(node, "name"))
                sid = self._func(st, node, name, prefix + name, scope, exported, decs, "function")
                if scope is None:
                    top_names.add(name)
                self._push_body(stack, node, sid, None, prefix + name + ".")
                continue

            if t in _CLASS_TYPES and field(node, "name") is not None:
                name = text(field(node, "name"))
                own_decs = [_decorator(c) for c in node.named_children if c.type == "decorator"]
                bases, impls = [], []
                for h in node.named_children:
                    if h.type != "class_heritage":
                        continue
                    for c in h.named_children:
                        if c.type == "extends_clause":
                            bases += [text(v, 120) for v in c.children_by_field_name("value")] or \
                                     [text(x, 120) for x in c.named_children if x.type != "type_arguments"]
                        elif c.type == "implements_clause":
                            impls += [text(x, 120) for x in c.named_children]
                        else:
                            bases.append(text(c, 120))
                mods = ["abstract"] if t == "abstract_class_declaration" else []
                sid = st.add(name, prefix + name, "class", node, scope,
                             visibility="public" if exported else "module", exported=bool(exported),
                             default_export=exported == "default" or None,
                             decorators=(decs or []) + own_decs, bases=bases, implements=impls,
                             modifiers=mods)
                if scope is None:
                    top_names.add(name)
                body = field(node, "body")
                if body is not None:
                    pending: list[dict] = []
                    for c in body.named_children:
                        if c.type == "decorator":
                            pending.append(_decorator(c))
                            continue
                        if c.type in _MEMBER_TYPES:
                            self._member(st, c, sid, prefix + name + ".", pending, stack)
                        else:
                            stack.append((c, sid, sid, prefix + name + ".", False, None))
                        pending = []
                continue

            if t == "interface_declaration":
                name = text(field(node, "name"))
                ext = [text(x, 120) for c in node.named_children if c.type == "extends_type_clause"
                       for x in c.named_children]
                sid = st.add(name, prefix + name, "interface", node, scope,
                             visibility="public" if exported else "module", exported=bool(exported),
                             bases=ext)
                top_names.add(name)
                body = field(node, "body")
                for c in (body.named_children if body is not None else []):
                    if c.type in ("property_signature", "method_signature"):
                        self._member(st, c, sid, prefix + name + ".", [], None)
                continue

            if t in ("type_alias_declaration", "enum_declaration"):
                name = text(field(node, "name"))
                st.add(name, prefix + name, "type_alias" if t == "type_alias_declaration" else "enum",
                       node, scope, visibility="public" if exported else "module",
                       exported=bool(exported), value=text(field(node, "value"), 160) or None)
                top_names.add(name)
                continue

            if t in ("lexical_declaration", "variable_declaration"):
                for decl in node.named_children:
                    if decl.type != "variable_declarator":
                        continue
                    self._declarator(st, decl, node, scope, prefix, exported, bindings, facts,
                                     stack, top_names)
                continue

            if t == "expression_statement" and scope is None:
                e = node.named_children[0] if node.named_children else None
                if e is not None and e.type == "assignment_expression":
                    lhs = text(field(e, "left"))
                    if lhs == "module.exports" or lhs.startswith(("module.exports.", "exports.")):
                        nm = "default" if lhs == "module.exports" else lhs.rsplit(".", 1)[-1]
                        rhs = field(e, "right")
                        facts["exports"].append({"name": nm, "line": line(node), "kind": "commonjs",
                                                 "local": text(rhs, 80)})
                        if lhs == "module.exports" and rhs is not None and rhs.type == "object":
                            # module.exports = { a, b: impl } also exposes each key by name
                            for p in rhs.named_children:
                                if p.type == "shorthand_property_identifier":
                                    facts["exports"].append({"name": text(p), "line": line(p),
                                                             "kind": "commonjs-key", "local": text(p)})
                                elif p.type == "pair":
                                    k = text(field(p, "key")).strip("'\"")
                                    facts["exports"].append({"name": k, "line": line(p), "kind": "commonjs-key",
                                                             "local": text(field(p, "value"), 80)})

            if t in ("call_expression", "new_expression"):
                self._call(node, scope, facts, bindings)

            elif t in ("identifier", "type_identifier"):
                key = (text(node), scope)
                if key not in ident_uses:
                    ident_uses[key] = line(node)

            for c in reversed(node.children):
                stack.append((c, scope, cls, prefix, False, None))

        for nm in default_export:
            for s in facts["symbols"]:
                if s["name"] == nm and s["parent"] is None:
                    s["exported"] = True
                    s["default_export"] = True
        exported_names = {e.get("local", e["name"]) for e in facts["exports"]}
        for s in facts["symbols"]:
            if s["parent"] is None:
                if s.get("exported") is None:
                    s["exported"] = s["name"] in exported_names
                if s["exported"] and not any(e["name"] in (s["name"], "default") and e.get("kind") != "reexport"
                                             and e.get("local", s["name"]) == s["name"]
                                             for e in facts["exports"]):
                    facts["exports"].append({"name": s["name"], "line": s["lines"][0],
                                             "kind": "default" if s.get("default_export") else "declaration"})
        for (name, scope), ln in ident_uses.items():
            if name in bindings or name in top_names:
                facts["refs"].append({"name": name, "line": ln, "caller": scope,
                                      "target": "import" if name in bindings else "local"})
        facts["extras"]["bindings"] = {k: bindings[k] for k in sorted(bindings)}

    # ------------------------------------------------------------ pieces

    def _func(self, st, node, name, qual, scope, exported, decs, kind, anchor=None):
        params = field(node, "parameters")
        rt = field(node, "return_type")
        is_async = any(c.type == "async" for c in node.children)
        return st.add(name, qual, kind, anchor or node, scope,
                      visibility="public" if exported else "module",
                      exported=bool(exported) if scope is None else None,
                      default_export=exported == "default" or None, decorators=decs,
                      signature=(text(params, 200) + (text(rt, 80) if rt is not None else "")) or None,
                      params=_params(params), is_async=is_async or None)

    def _push_body(self, stack, node, sid, cls, prefix):
        for c in reversed(node.children):
            if c.type in ("identifier", "property_identifier"):
                continue
            stack.append((c, sid, cls, prefix, False, None))

    def _member(self, st, node, cls_sid, prefix, pending, stack):
        name_node = field(node, "name") or field(node, "property")
        name = text(name_node)
        mods = [text(c) for c in node.children if c.type in ("static", "readonly", "abstract",
                                                            "async", "override", "get", "set")]
        acc = next((text(c) for c in node.named_children if c.type == "accessibility_modifier"), None)
        vis = acc or ("private" if name.startswith("#") else "public")
        decs = pending + [_decorator(c) for c in node.named_children if c.type == "decorator"]
        if node.type in ("method_definition", "method_signature", "abstract_method_signature"):
            params = field(node, "parameters")
            rt = field(node, "return_type")
            sid = st.add(name, prefix + name, "constructor" if name == "constructor" else "method",
                         node, cls_sid, visibility=vis, decorators=decs, modifiers=mods,
                         signature=(text(params, 200) + (text(rt, 80) if rt is not None else "")) or None,
                         params=_params(params))
            if name == "constructor" and params is not None:  # TS parameter properties
                for p in params.named_children:
                    acc_p = next((text(c) for c in p.named_children
                                  if c.type == "accessibility_modifier"), None)
                    ro = any(c.type == "readonly" for c in p.children)
                    if acc_p or ro:
                        typ = field(p, "type")
                        pn = text(field(p, "pattern"))
                        st.add(pn, prefix + pn, "field", p, cls_sid, visibility=acc_p or "public",
                               modifiers=["readonly"] if ro else None,
                               type=text(typ, 120).lstrip(": ").strip() if typ is not None else None)
            if stack is not None:
                self._push_body(stack, node, sid, cls_sid, prefix + name + ".")
        else:
            typ = field(node, "type")
            st.add(name, prefix + name, "field", node, cls_sid, visibility=vis, decorators=decs,
                   modifiers=mods, type=text(typ, 120).lstrip(": ").strip() if typ is not None else None)
            val = field(node, "value")
            if val is not None and stack is not None:
                stack.append((val, cls_sid, cls_sid, prefix, False, None))

    def _declarator(self, st, decl, stmt, scope, prefix, exported, bindings, facts, stack, top_names):
        name_node, val = field(decl, "name"), field(decl, "value")
        # CommonJS require bindings
        if val is not None and val.type == "call_expression" and text(field(val, "function")) == "require":
            spec = (js_args(field(val, "arguments"), 1) or [{}])[0].get("str")
            if spec is not None:
                names = []
                if name_node.type == "identifier":
                    bindings[text(name_node)] = {"module": spec}
                    names.append({"name": "*", "alias": text(name_node)})
                elif name_node.type == "object_pattern":
                    for p in name_node.named_children:
                        if p.type == "shorthand_property_identifier_pattern":
                            bindings[text(p)] = {"module": spec, "name": text(p)}
                            names.append({"name": text(p)})
                        elif p.type == "pair_pattern":
                            k, v = text(field(p, "key")), text(field(p, "value"))
                            bindings[v] = {"module": spec, "name": k}
                            names.append({"name": k, "alias": v})
                facts["imports"].append({"module": spec, "names": names, "kind": "require",
                                         "line": line(stmt), "local": scope is not None or None})
                return
        if scope is not None or name_node is None or name_node.type != "identifier":
            stack.append((decl, scope, None, prefix, False, None))
            return
        name = text(name_node)
        top_names.add(name)
        anchor = stmt if len(stmt.named_children) == 1 else decl
        if val is not None and val.type in _FUNC_VALUES:
            sid = self._func(st, val, name, prefix + name, scope, exported, None, "function",
                             anchor=anchor)
            self._push_body(stack, val, sid, None, prefix + name + ".")
            return
        value = None
        if val is not None and val.type in ("call_expression", "new_expression"):
            fn = field(val, "function") or field(val, "constructor")
            value = {"callee": text(fn, 120)}
            a = js_args(field(val, "arguments"))
            if a:
                value["args"] = a
        elif val is not None:
            value = {"expr": text(val, 120)}
        typ = field(decl, "type")
        st.add(name, prefix + name, "variable", anchor, scope,
               visibility="public" if exported else "module", exported=bool(exported),
               type=text(typ, 120).lstrip(": ").strip() if typ is not None else None, value=value,
               modifiers=[text(stmt.children[0])] if stmt.children else None)
        if val is not None:
            stack.append((val, scope, None, prefix, False, None))

    def _call(self, node, scope, facts, bindings):
        is_new = node.type == "new_expression"
        fn = field(node, "constructor" if is_new else "function")
        args = js_args(field(node, "arguments"))
        if fn is not None and fn.type == "import":  # dynamic import()
            spec = (args or [{}])[0].get("str")
            if spec:
                facts["imports"].append({"module": spec, "kind": "dynamic", "line": line(node),
                                         "local": scope is not None or None})
            return
        if fn is not None and fn.type == "identifier" and text(fn) == "require" and scope is not None:
            spec = (args or [{}])[0].get("str")
            if spec:
                facts["imports"].append({"module": spec, "kind": "require", "line": line(node),
                                         "local": True})
        rec = {"callee": text(fn, 120), "line": line(node), "caller": scope,
               "kind": "new" if is_new else "call"}
        if fn is not None and fn.type == "member_expression":
            rec["name"] = text(field(fn, "property"))
            rec["object"] = text(field(fn, "object"), 120)
        elif fn is not None and fn.type == "identifier":
            rec["name"] = text(fn)
        else:
            rec["name"] = rec["callee"].rsplit(".", 1)[-1][:60]
            if not is_new:
                rec["kind"] = "dynamic"
        if args:
            rec["args"] = args
        facts["calls"].append(rec)
