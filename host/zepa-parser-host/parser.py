#!/usr/bin/env python3
"""Minimal non-Rust Zepa parser host."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_LEXER_PATH = Path(__file__).resolve().parent.parent / "zepa-lexer-host" / "lexer.py"
_spec = importlib.util.spec_from_file_location("zepa_lexer_host", str(_LEXER_PATH))
_lexer_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_lexer_module)
lex = _lexer_module.lex

SCHEMA_VERSION = 1


def _quoted(value: str) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def _span(line: int, column: int, length: int) -> dict:
    return {"column": column, "length": length, "line": line}


def _span_json(span: dict) -> str:
    return json.dumps(span, ensure_ascii=False, separators=(',', ':'))


def _json_value(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return _quoted(str(value))


def _expr_json(node: dict) -> str:
    kind = node.get("kind")
    span = node.get("span", {})
    span_str = _span_json(span)
    if kind == "literal":
        return '{"kind":"literal","literal_kind":' + _quoted(node.get("literal_kind", "")) + ',"span":' + span_str + ',"value":' + _json_value(node.get("value")) + "}"
    if kind == "name":
        return '{"kind":"name","name":' + _quoted(node.get("name", "")) + ',"span":' + span_str + "}"
    if kind == "unary":
        return '{"kind":"unary","op":' + _quoted(node.get("op", "")) + ',"span":' + span_str + ',"value":' + _expr_json(node.get("value", {})) + "}"
    if kind == "binary":
        return '{"kind":"binary","left":' + _expr_json(node.get("left", {})) + ',"op":' + _quoted(node.get("op", "")) + ',"right":' + _expr_json(node.get("right", {})) + ',"span":' + span_str + "}"
    if kind == "conditional":
        return '{"kind":"conditional","condition":' + _expr_json(node.get("condition", {})) + ',"else_value":' + _expr_json(node.get("else_value", {})) + ',"span":' + span_str + ',"then_value":' + _expr_json(node.get("then_value", {})) + "}"
    if kind == "call":
        args = node.get("args", [])
        args_str = ",".join(
            ('{"kind":"positional","value":' + _expr_json(a.get("value", {})) + "}")
            if a.get("kind") == "positional"
            else ('{"kind":"named","name":' + _quoted(a.get("name", "")) + ',"value":' + _expr_json(a.get("value", {})) + "}")
            for a in args
        )
        return '{"kind":"call","args":[' + args_str + '],"callee":' + _expr_json(node.get("callee", {})) + ',"span":' + span_str + "}"
    if kind == "index":
        return '{"kind":"index","index":' + _expr_json(node.get("index", {})) + ',"span":' + span_str + ',"target":' + _expr_json(node.get("target", {})) + "}"
    if kind == "map":
        entries = node.get("entries", [])
        entries_str = ",".join(
            '{"key":' + _expr_json(e.get("key", {})) + ',"value":' + _expr_json(e.get("value", {})) + "}"
            for e in entries
        )
        return '{"kind":"map","entries":[' + entries_str + '],"span":' + span_str + "}"
    if kind == "list":
        elements = node.get("elements", [])
        elements_str = ",".join(_expr_json(e) for e in elements)
        return '{"kind":"list","elements":[' + elements_str + '],"span":' + span_str + "}"
    if kind == "await":
        return '{"kind":"await","span":' + span_str + ',"value":' + _expr_json(node.get("value", {})) + "}"
    if kind == "propagate":
        return '{"kind":"propagate","span":' + span_str + ',"value":' + _expr_json(node.get("value", {})) + "}"
    if kind == "member":
        return '{"kind":"member","member":' + _quoted(node.get("member", "")) + ',"span":' + span_str + ',"target":' + _expr_json(node.get("target", {})) + "}"
    return json.dumps(node, ensure_ascii=False)


def _stmt_json(node: dict, line_number: int = 0) -> str:
    kind = node.get("kind")
    span = node.get("span", {})
    span_str = _span_json(span)
    if kind == "expression":
        return '{"kind":"expression","payload":' + _expr_json(node.get("value", {})) + ',"span":' + span_str + ',"value":' + _expr_json(node.get("value", {})) + "}"
    if kind == "assignment":
        return '{"kind":"assignment","name":' + _quoted(node.get("name", "")) + ',"span":' + span_str + ',"value":' + _expr_json(node.get("value", {})) + "}"
    if kind == "declaration":
        annotation = node.get("annotation")
        annotation_str = "null" if annotation is None else _quoted(annotation)
        exported = node.get("exported", False)
        return '{"annotation":' + annotation_str + ',"exported":' + ("true" if exported else "false") + ',"kind":"declaration","name":' + _quoted(node.get("name", "")) + ',"span":' + span_str + ',"value":' + _expr_json(node.get("value", {})) + "}"
    if kind == "say":
        return '{"kind":"say","payload":' + _expr_json(node.get("value", {})) + ',"span":' + span_str + ',"value":' + _expr_json(node.get("value", {})) + "}"
    if kind == "raise":
        return '{"kind":"raise","payload":' + _expr_json(node.get("value", {})) + ',"span":' + span_str + ',"value":' + _expr_json(node.get("value", {})) + "}"
    if kind == "return":
        value = node.get("value")
        value_str = "null" if value is None else _expr_json(value)
        return '{"kind":"return","span":' + span_str + ',"value":' + value_str + "}"
    if kind == "break":
        return '{"kind":"break","span":' + span_str + "}"
    if kind == "continue":
        return '{"kind":"continue","span":' + span_str + "}"
    if kind == "if":
        else_branch = node.get("else_branch")
        else_str = "null" if else_branch is None else '{"statements":[' + ",".join(_stmt_json(s) for s in else_branch.get("statements", [])) + ']}'
        then_str = '{"statements":[' + ",".join(_stmt_json(s) for s in node.get("then_branch", {}).get("statements", [])) + ']}'
        return '{"condition":' + _expr_json(node.get("condition", {})) + ',"else_branch":' + else_str + ',"kind":"if","span":' + span_str + ',"then_branch":' + then_str + "}"
    if kind == "while":
        body_str = '{"statements":[' + ",".join(_stmt_json(s) for s in node.get("body", {}).get("statements", [])) + ']}'
        # Owned-parser shape: else_branch present only when the
        # source has a while/else block (previously dropped here
        # even though _parse_while_statement collected it).
        else_branch = node.get("else_branch")
        else_str = ""
        if else_branch is not None:
            else_str = ',"else_branch":{"statements":[' + ",".join(_stmt_json(s) for s in else_branch.get("statements", [])) + ']}'
        return '{"body":' + body_str + ',"condition":' + _expr_json(node.get("condition", {})) + else_str + ',"kind":"while","span":' + span_str + "}"
    if kind == "for":
        body_str = '{"statements":[' + ",".join(_stmt_json(s) for s in node.get("body", {}).get("statements", [])) + ']}'
        return '{"binding":' + _quoted(node.get("binding", "")) + ',"body":' + body_str + ',"iterable":' + _expr_json(node.get("iterable", {})) + ',"kind":"for","span":' + span_str + "}"
    if kind == "try_catch":
        body_str = '{"statements":[' + ",".join(_stmt_json(s) for s in node.get("body", {}).get("statements", [])) + ']}'
        catch_str = '{"statements":[' + ",".join(_stmt_json(s) for s in node.get("catch_body", {}).get("statements", [])) + ']}'
        binding = node.get("binding")
        binding_str = "null" if binding is None else _quoted(binding)
        return '{"binding":' + binding_str + ',"body":' + body_str + ',"catch_body":' + catch_str + ',"kind":"try_catch","span":' + span_str + "}"
    if kind == "function":
        params = node.get("params", [])
        params_str = ",".join(
            '{"annotation":' + ("null" if p.get("annotation") is None else _quoted(p["annotation"])) + ',"default":' + ("null" if p.get("default") is None else _quoted(p["default"])) + ',"name":' + _quoted(p.get("name", "")) + "}"
            for p in params
        )
        type_params = node.get("type_params", [])
        type_params_str = ",".join(_quoted(t) for t in type_params)
        return_type = node.get("return_type")
        return_type_str = "null" if return_type is None else _quoted(return_type)
        body_str = '{"statements":[' + ",".join(_stmt_json(s) for s in node.get("body", {}).get("statements", [])) + ']}'
        constraints = node.get("constraints", [])
        constraints_str = ",".join(
            '{"bound":' + _quoted(c.get("bound", "")) + ',"parameter":' + _quoted(c.get("parameter", "")) + "}"
            for c in constraints
        )
        parts = ['"body":' + body_str, '"exported":' + ("true" if node.get("exported", False) else "false"), '"is_async":' + ("true" if node.get("is_async", False) else "false"), '"kind":"function"', '"name":' + _quoted(node.get("name", "")), '"params":[' + params_str + ']', '"return_type":' + return_type_str, '"span":' + span_str, '"visibility":' + _quoted(node.get("visibility", "public"))]
        if type_params:
            parts.append('"type_params":[' + ('"' + '","'.join(type_params) + '"' if type_params else '') + ']')
        if constraints:
            parts.append('"constraints":[' + constraints_str + ']')
        return "{" + ",".join(parts) + "}"
    if kind == "class":
        body_str = '{"statements":[' + ",".join(_stmt_json(s) for s in node.get("body", {}).get("statements", [])) + ']}'
        base = node.get("base")
        base_str = "null" if base is None else _quoted(base)
        parents = node.get("parents", [])
        traits = node.get("traits", [])
        interfaces = node.get("interfaces", [])
        trait_selections = node.get("trait_selections", [])
        class_parts = ['"base":' + base_str + ',"body":' + body_str]
        if parents:
            class_parts.append('"parents":[' + ",".join(_quoted(p) for p in parents) + ']')
        if traits:
            class_parts.append('"traits":[' + ",".join(_quoted(t) for t in traits) + ']')
        if interfaces:
            class_parts.append('"interfaces":[' + ",".join(_quoted(i) for i in interfaces) + ']')
        if trait_selections:
            trait_selections_str = ",".join(
                '{"as":' + _quoted(ts.get("as", "")) + ',"method":' + _quoted(ts.get("method", "")) + ',"trait":' + _quoted(ts.get("trait", "")) + "}"
                for ts in trait_selections
            )
            class_parts.append('"trait_selections":[' + trait_selections_str + ']')
        class_parts.append('"kind":"class"')
        class_parts.append('"name":' + _quoted(node.get("name", "")))
        class_parts.append('"span":' + span_str)
        return "{" + ",".join(class_parts) + "}"
    if kind in ("trait", "interface"):
        body_str = '{"statements":[' + ",".join(_stmt_json(s) for s in node.get("body", {}).get("statements", [])) + ']}'
        return '{"body":' + body_str + ',"kind":"' + kind + '","name":' + _quoted(node.get("name", "")) + ',"span":' + span_str + "}"
    if kind == "trait_use":
        return '{"kind":"trait_use","method":' + _quoted(node.get("method", "")) + ',"name":' + _quoted(node.get("name", "")) + ',"span":' + span_str + ',"trait":' + _quoted(node.get("trait", "")) + "}"
    if kind == "module":
        return '{"kind":"module","name":' + _quoted(node.get("name", "")) + ',"span":' + span_str + "}"
    if kind == "import":
        alias = node.get("alias")
        alias_str = "null" if alias is None else _quoted(alias)
        return '{"alias":' + alias_str + ',"explicit":' + ("true" if node.get("explicit", False) else "false") + ',"kind":"import","path":' + _quoted(node.get("path", "")) + ',"span":' + span_str + "}"
    if kind == "type_alias":
        type_params = node.get("type_params", [])
        return '{"kind":"type_alias","name":' + _quoted(node.get("name", "")) + ',"span":' + span_str + ',"target":' + _quoted(node.get("target", "")) + ',"type_params":[' + ('"' + '","'.join(type_params) + '"' if type_params else '') + ']}}'
    if kind == "invalid_statement":
        return '{"kind":"invalid_statement","message":' + _quoted(node.get("message", "")) + ',"span":' + span_str + "}"
    return '{"kind":' + _quoted(kind) + ',"span":' + span_str + "}"


def _diagnostics_json(diagnostics: list[dict], source_name: str) -> str:
    def _diag_to_json(d):
        code = _quoted(d.get("code", ""))
        column = "null" if d.get("column") is None else str(d.get("column"))
        help_text = _quoted(d.get("help", ""))
        line = "null" if d.get("line") is None else str(d.get("line"))
        message = _quoted(d.get("message", ""))
        sn = _quoted(d.get("source_name", source_name))
        return '{"code":' + code + ',"column":' + column + ',"help":' + help_text + ',"line":' + line + ',"message":' + message + ',"severity":"error","source_name":' + sn + "}"
    diag_list = ",".join(_diag_to_json(d) for d in diagnostics)
    return '{"diagnostics":[' + diag_list + '],"kind":"zepa.diagnostics","schema_version":' + str(SCHEMA_VERSION) + ',"source_name":' + _quoted(source_name) + "}"


def _find_top_level(value: str, char: str):
    depth = 0
    in_string = False
    string_char = ""
    i = 0
    while i < len(value):
        ch = value[i]
        if in_string:
            if ch == "\\":
                i += 1
            elif ch == string_char:
                in_string = False
        elif ch in ('"', "'"):
            in_string = True
            string_char = ch
        elif ch == char and depth == 0:
            return i
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        i += 1
    return None


def _split_top_level(value: str, sep: str):
    parts = []
    current = ""
    depth = 0
    in_string = False
    string_char = ""
    i = 0
    while i < len(value):
        ch = value[i]
        if in_string:
            current += ch
            if ch == "\\" and i + 1 < len(value):
                i += 1
                current += value[i]
            elif ch == string_char:
                in_string = False
                string_char = ""
        elif ch in ("\"", "'"):
            in_string = True
            string_char = ch
            current += ch
        elif ch in "([{":
            depth += 1
            current += ch
        elif ch in ")]}":
            depth -= 1
            current += ch
        elif ch == sep[0] and depth == 0 and not in_string and value[i:i + len(sep)] == sep:
            parts.append(current)
            current = ""
            i += len(sep)
            continue
        else:
            current += ch
        i += 1
    if current:
        parts.append(current)
    return parts


def _split_top_level_offsets(value: str, sep: str):
    """_split_top_level with each part's offset in `value`.

    Span parity: arguments/elements/entries after the first were
    rebased to the first part's column because the plain splitter
    discards where each part started.
    """
    parts = []
    current = ""
    start = 0
    depth = 0
    in_string = False
    string_char = ""
    i = 0
    while i < len(value):
        ch = value[i]
        if in_string:
            current += ch
            if ch == "\\" and i + 1 < len(value):
                i += 1
                current += value[i]
            elif ch == string_char:
                in_string = False
                string_char = ""
        elif ch in ("\"", "'"):
            in_string = True
            string_char = ch
            current += ch
        elif ch in "([{":
            depth += 1
            current += ch
        elif ch in ")]}":
            depth -= 1
            current += ch
        elif ch == sep[0] and depth == 0 and value[i:i + len(sep)] == sep:
            parts.append((current, start))
            current = ""
            i += len(sep)
            start = i
            continue
        else:
            current += ch
        i += 1
    if current:
        parts.append((current, start))
    return parts


def _is_numeric(value: str) -> bool:
    if not value:
        return False
    for ch in value:
        if ch not in "0123456789":
            return False
    return True


def _indent_width(line: str) -> int:
    trimmed = line.lstrip()
    if not trimmed:
        return 0
    return len(line) - len(trimmed)


def _find_last_top_level_op(value: str, level):
    """Last top-level (depth-0, outside strings) operator from level."""
    depth = 0
    in_string = False
    string_char = ""
    found = None
    i = 0
    while i < len(value):
        ch = value[i]
        if in_string:
            if ch == "\\":
                i += 1
            elif ch == string_char:
                in_string = False
        elif ch in ('"', "'"):
            in_string = True
            string_char = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif depth == 0:
            for op, op_name in level:
                if value[i:i + len(op)] == op:
                    found = (i, op, op_name)
                    break
        i += 1
    return found


def _split_params(param_str: str):
    """Split a parameter list at commas outside (), [], {} and <>.

    Generic annotations contain commas (`map<text, number>`) that
    the generic top-level splitter would cut in half.
    """
    parts = []
    current = ""
    depth = 0
    angle = 0
    in_string = False
    string_char = ""
    i = 0
    while i < len(param_str):
        ch = param_str[i]
        if in_string:
            current += ch
            if ch == "\\" and i + 1 < len(param_str):
                i += 1
                current += param_str[i]
            elif ch == string_char:
                in_string = False
        elif ch in ('"', "'"):
            in_string = True
            string_char = ch
            current += ch
        elif ch in "([{":
            depth += 1
            current += ch
        elif ch in ")]}":
            depth -= 1
            current += ch
        elif ch == "<" and depth == 0:
            angle += 1
            current += ch
        elif ch == ">" and depth == 0 and angle > 0:
            angle -= 1
            current += ch
        elif ch == "," and depth == 0 and angle == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
        i += 1
    if current.strip():
        parts.append(current)
    return parts


def _unescape_text(raw: str) -> str:
    """Rust lexer escape set: n/t/r/quote/backslash, other = itself."""
    out = []
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch == "\\" and i + 1 < len(raw):
            esc = raw[i + 1]
            out.append({"n": "\n", "t": "\t", "r": "\r"}.get(esc, esc))
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _parse_expression_str(raw: str, start_column: int = 1):
    if not raw or not raw.strip():
        return {"kind": "name", "name": raw.strip(), "span": _span(1, start_column, len(raw))}

    value = raw.strip()

    if value.startswith("if ") and " then " in value and " else " in value:
        then_parts = value.split(" then ", 1)
        if len(then_parts) == 2:
            condition_text = then_parts[0][3:]
            value_parts = then_parts[1].split(" else ", 1)
            if len(value_parts) == 2:
                condition = _parse_expression_str(condition_text, 1)
                if "span" in condition:
                    condition["span"] = _span(1, 1, len(condition_text))
                then_value = _parse_expression_str(value_parts[0], start_column + len(then_parts[0]) + 6)
                else_value = _parse_expression_str(value_parts[1], start_column + len(then_parts[0]) + 6 + len(value_parts[0]) + 6)
                return {
                    "kind": "conditional",
                    "condition": condition,
                    "else_value": else_value,
                    "span": _span(1, start_column, len(value)),
                    "then_value": then_value,
                }

    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1]
        elements = []
        if inner.strip():
            for part, offset in _split_top_level_offsets(inner, ","):
                lead = len(part) - len(part.lstrip())
                elements.append(_parse_expression_str(part.strip(), start_column + 1 + offset + lead))
        return {"kind": "list", "elements": elements, "span": _span(1, start_column, len(value))}

    if value.startswith("{") and value.endswith("}"):
        inner = value[1:-1]
        entries = []
        if inner.strip():
            for raw_part, offset in _split_top_level_offsets(inner, ","):
                lead = len(raw_part) - len(raw_part.lstrip())
                part = raw_part.strip()
                entry_column = start_column + 1 + offset + lead
                if ":" in part:
                    colon_idx = _find_top_level(part, ":")
                    if colon_idx is not None:
                        key = _parse_expression_str(part[:colon_idx].strip(), entry_column)
                        value_text = part[colon_idx + 1:]
                        value_lead = len(value_text) - len(value_text.lstrip())
                        val = _parse_expression_str(value_text.strip(), entry_column + colon_idx + 1 + value_lead)
                        entries.append({"key": key, "value": val})
        return {"kind": "map", "entries": entries, "span": _span(1, start_column, len(value))}

    # Binary levels BEFORE await/not/negate prefixes: Rust prefix
    # operand is parse_expression(7) (postfix only), so
    # `await y + 1` is `(await y) + 1` and `not y and z` is
    # `(not y) and z`. Splitting at the last top-level operator
    # of each level also gives Rust left-associativity and is
    # string/depth aware (`"a and b"`, `f(1 + 2)` never split).
    for level in [
        [(" or ", "or")],
        [(" and ", "and")],
        [(" <= ", "less_equal"), (" >= ", "greater_equal"), (" == ", "equal"), (" != ", "not_equal"), (" < ", "less"), (" > ", "greater")],
        [(" + ", "add"), (" - ", "subtract")],
        [(" * ", "multiply"), (" / ", "divide"), (" % ", "remainder")],
    ]:
        found = _find_last_top_level_op(value, level)
        if found is not None:
            index, op, op_name = found
            left = _parse_expression_str(value[:index], start_column)
            right = _parse_expression_str(value[index + len(op):], start_column + index + len(op))
            left_span = left.get("span", _span(1, start_column, 0))
            right_span = right.get("span", _span(1, start_column, 0))
            bin_span = _span(1, left_span["column"], right_span["column"] + right_span["length"] - left_span["column"])
            return {"kind": "binary", "left": left, "op": op_name, "right": right, "span": bin_span}

    if value.startswith("await "):
        operand_text = value[6:].strip()
        operand = _parse_expression_str(operand_text, start_column + 6)
        return {"kind": "await", "span": _span(1, start_column, len(value)), "value": operand}

    if value.startswith("not "):
        operand_text = value[4:].strip()
        operand = _parse_expression_str(operand_text, start_column + 4)
        unary_length = len(value)
        if operand_text.startswith("("):
            unary_length -= 1
        return {"kind": "unary", "op": "not", "span": _span(1, start_column, unary_length), "value": operand}

    if value.startswith("-"):
        operand_text = value[1:].strip()
        operand = _parse_expression_str(operand_text, start_column + 1)
        return {"kind": "unary", "op": "negate", "span": _span(1, start_column, len(value)), "value": operand}

    last_inner_node = None
    while value.startswith("(") and value.endswith(")"):
        inner = value[1:-1].strip()
        if not inner:
            break
        depth = 0
        balanced = True
        in_string = False
        string_char = ""
        for ch in inner:
            if in_string:
                if ch == string_char:
                    in_string = False
            elif ch in ('"', "'"):
                in_string = True
                string_char = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth < 0:
                    balanced = False
                    break
        if not balanced or depth != 0:
            break
        inner_node = _parse_expression_str(inner, start_column + 1)
        inner_span = inner_node.get("span", _span(1, start_column + 1, len(inner)))
        last_inner_node = inner_node
        value = inner
        start_column = inner_span["column"]

    if last_inner_node is not None:
        return last_inner_node

    result = _parse_postfix_str(value, start_column)
    if result.get("kind") != "name" or result.get("name") != value:
        return result

    if value == "true":
        return {"kind": "literal", "literal_kind": "bool", "span": _span(1, start_column, 4), "value": True}
    if value == "false":
        return {"kind": "literal", "literal_kind": "bool", "span": _span(1, start_column, 5), "value": False}
    if value == "none":
        return {"kind": "literal", "literal_kind": "none", "span": _span(1, start_column, 4), "value": None}
    if value.startswith("\"") and value.endswith("\""):
        return {"kind": "literal", "literal_kind": "text", "span": _span(1, start_column, len(value)), "value": _unescape_text(value[1:-1])}
    if value.startswith("'") and value.endswith("'"):
        return {"kind": "literal", "literal_kind": "text", "span": _span(1, start_column, len(value)), "value": _unescape_text(value[1:-1])}
    if _is_numeric(value):
        return {"kind": "literal", "literal_kind": "number", "span": _span(1, start_column, len(value)), "value": int(value)}
    if "." in value and not _is_numeric(value.split(".")[0]):
        parts = value.split(".")
        if len(parts) > 1 and parts[0].strip():
            target = {"kind": "name", "name": parts[0].strip(), "span": _span(1, start_column, len(parts[0]))}
            consumed = len(parts[0])
            for p in parts[1:]:
                p = p.strip()
                if p:
                    consumed += 1 + len(p)
                    # Rust/owned member span covers target.member whole.
                    member_span = _span(1, start_column, consumed)
                    target = {"kind": "member", "member": p, "span": member_span, "target": target}
            return target
    return {"kind": "name", "name": value, "span": _span(1, start_column, len(value))}


def _parse_postfix_str(value: str, start_column: int):
    if not value or not value.strip():
        return {"kind": "name", "name": value, "span": _span(1, start_column, len(value))}

    open_paren = _find_top_level(value, "(")
    if open_paren is not None and value.endswith(")"):
        callee_str = value[:open_paren].strip()
        args_str = value[open_paren + 1:-1]
        callee = _parse_expression_str(callee_str, start_column)
        args = []
        if args_str.strip():
            for raw_arg, offset in _split_top_level_offsets(args_str, ","):
                lead = len(raw_arg) - len(raw_arg.lstrip())
                arg = raw_arg.strip()
                arg_column = start_column + open_paren + 1 + offset + lead
                if "=" in arg and not arg.startswith("{"):
                    eq_idx = _find_top_level(arg, "=")
                    if eq_idx is not None and arg[eq_idx:eq_idx + 2] != "==":
                        name = arg[:eq_idx].strip()
                        value_text = arg[eq_idx + 1:]
                        value_lead = len(value_text) - len(value_text.lstrip())
                        val = _parse_expression_str(value_text.strip(), arg_column + eq_idx + 1 + value_lead)
                        args.append({"kind": "named", "name": name, "value": val})
                        continue
                val = _parse_expression_str(arg, arg_column)
                args.append({"kind": "positional", "value": val})
        call_span = _span(1, start_column, len(value))
        return {"args": args, "callee": callee, "kind": "call", "span": call_span}

    open_bracket = _find_top_level(value, "[")
    if open_bracket is not None and value.endswith("]"):
        target_str = value[:open_bracket].strip()
        index_str = value[open_bracket + 1:-1].strip()
        target = _parse_expression_str(target_str, start_column)
        index = _parse_expression_str(index_str, start_column + open_bracket + 1)
        idx_span = _span(1, start_column, len(value))
        return {"index": index, "kind": "index", "span": idx_span, "target": target}

    dot_idx = _find_top_level(value, ".")
    if dot_idx is not None:
        target_str = value[:dot_idx].strip()
        member_str = value[dot_idx + 1:].strip()
        target = _parse_expression_str(target_str, start_column)
        member_span = _span(1, start_column, len(value))
        return {"kind": "member", "member": member_str, "span": member_span, "target": target}

    return {"kind": "name", "name": value, "span": _span(1, start_column, len(value))}


def _fix_await_span(node, line_number):
    """Expression spans are expression-relative (line 1) on the
    Rust reference, await included; no rebasing. (Owned parser
    rebases expression lines to the statement line -- declared
    span-convention residual, not mirrored here.)"""
    return node


def _parse_declaration(line: str, line_number: int):
    if not line.startswith("let "):
        return None
    rest = line[4:].strip()
    eq_idx = _find_top_level(rest, "=")
    if eq_idx is None:
        return None
    name_part = rest[:eq_idx].strip()
    annotation = None
    if ":" in name_part:
        colon_idx = _find_top_level(name_part, ":")
        if colon_idx is not None:
            name = name_part[:colon_idx].strip()
            annotation = name_part[colon_idx + 1:].strip()
        else:
            name = name_part
    else:
        name = name_part
    expr_str = rest[eq_idx + 1:].strip()
    value = _fix_await_span(_parse_expression_str(expr_str, 1), line_number)
    return {
        "annotation": annotation,
        "exported": False,
        "kind": "declaration",
        "name": name,
        "span": _span(line_number, 1, len(line)),
        "value": value,
    }


def _parse_assignment(line: str, line_number: int):
    eq_idx = _find_top_level(line, "=")
    if eq_idx is None:
        return None
    name = line[:eq_idx].strip()
    expr_str = line[eq_idx + 1:].strip()
    value = _fix_await_span(_parse_expression_str(expr_str, 1), line_number)
    return {
        "kind": "assignment",
        "name": name,
        "span": _span(line_number, 1, len(line)),
        "value": value,
    }


def _parse_simple_stmt(keyword: str, rest: str, line_number: int, body_column: int = 1):
    if keyword in ("break", "continue"):
        return {"kind": keyword, "span": _span(line_number, body_column, len(keyword))}
    value = _fix_await_span(_parse_expression_str(rest.strip(), 1), line_number) if rest else None
    if keyword == "say":
        return {"kind": "say", "span": _span(line_number, body_column, len(keyword) + 1 + len(rest.strip())), "value": value}
    if keyword == "raise":
        return {"kind": "raise", "span": _span(line_number, body_column, len(keyword) + 1 + len(rest.strip())), "value": value}
    return {"kind": "expression", "span": _span(line_number, body_column, len(keyword) + 1 + len(rest.strip())), "value": value}


def _strip_fn_prefixes(trimmed: str):
    """(rest, is_async, visibility, exported) for fn headers.

    Prefixes may combine (`export async fn`, `private async fn`
    methods); previously only bare/async at top level dispatched,
    so visibility/async class methods fell through to expression
    statements, diverging from Rust/owned.
    """
    is_async = False
    visibility = "public"
    exported = False
    rest = trimmed
    changed = True
    while changed:
        changed = False
        for prefix in ("export ", "public ", "private ", "protected ", "async "):
            if rest.startswith(prefix):
                if prefix == "export ":
                    exported = True
                elif prefix == "async ":
                    is_async = True
                else:
                    visibility = prefix.strip()
                rest = rest[len(prefix):].lstrip()
                changed = True
    return rest, is_async, visibility, exported


def _is_function_header(trimmed: str) -> bool:
    rest, _, _, _ = _strip_fn_prefixes(trimmed)
    return rest.startswith("fn ")


def _parse_function_header(trimmed: str, line_number: int, body_column: int = 1):
    rest, is_async, visibility, exported = _strip_fn_prefixes(trimmed)
    header = rest[3:] if rest.startswith("fn ") else rest
    raw_name = header.split("(")[0].strip() if "(" in header else header.strip()
    name = raw_name
    type_params = []
    constraints = []
    if "<" in raw_name and raw_name.endswith(">"):
        name = raw_name.split("<", 1)[0].strip()
        inner = raw_name[len(name) + 1:-1]
        for candidate in _split_params(inner):
            candidate = candidate.strip()
            if not candidate:
                continue
            if ":" in candidate:
                param, bound = candidate.split(":", 1)
                type_params.append(param.strip())
                constraints.append({"bound": bound.strip(), "parameter": param.strip()})
            elif " extends " in candidate:
                param, bound = candidate.split(" extends ", 1)
                type_params.append(param.strip())
                constraints.append({"bound": bound.strip(), "parameter": param.strip()})
            else:
                type_params.append(candidate)
    params = []
    if "(" in header and ")" in header:
        open_idx = header.index("(")
        depth = 0
        close_idx = len(header) - 1
        for j in range(open_idx, len(header)):
            if header[j] == "(":
                depth += 1
            elif header[j] == ")":
                depth -= 1
                if depth == 0:
                    close_idx = j
                    break
        param_str = header[open_idx + 1:close_idx]
        for p in _split_params(param_str):
            p = p.strip()
            if not p:
                continue
            # Default value: `name: text = "world"` / `name = 1`.
            # The annotation must not swallow the default.
            default = None
            eq_idx = _find_top_level(p, "=")
            if eq_idx is not None and p[eq_idx:eq_idx + 2] != "==":
                default = p[eq_idx + 1:].strip()
                p = p[:eq_idx].strip()
            if ":" in p:
                colon_idx = _find_top_level(p, ":")
                param_name = p[:colon_idx].strip()
                annotation = p[colon_idx + 1:].strip()
                params.append({"annotation": annotation, "default": default, "name": param_name})
            else:
                params.append({"annotation": None, "default": default, "name": p})
    return_type = None
    if "->" in header:
        rt = header.split("->", 1)[1].strip()
        if rt.endswith(":"):
            rt = rt[:-1]
        return_type = rt.strip()
    header_len = len(trimmed)
    return {
        "body": {"statements": []},
        "constraints": constraints,
        "exported": exported,
        "is_async": is_async,
        "kind": "function",
        "name": name,
        "params": params,
        "return_type": return_type,
        "span": _span(line_number, body_column, header_len),
        "type_params": type_params,
        "visibility": visibility,
    }


def _parse_block(lines: list[str], start_index: int, indent: int):
    statements = []
    i = start_index
    while i < len(lines):
        line = lines[i]
        trimmed = line.lstrip()
        if not trimmed:
            i += 1
            continue
        current_indent = _indent_width(line)
        if current_indent < indent:
            break
        if current_indent > indent:
            break
        result = _parse_line_statement(line, i + 1, current_indent + 1, lines, i)
        if isinstance(result, tuple):
            stmt, next_i = result
            if stmt:
                statements.append(stmt)
            i = next_i
        else:
            stmt = result
            if stmt:
                statements.append(stmt)
            i += 1
    return {"next": i, "statements": statements}


def _parse_line_statement(line: str, line_number: int, body_column: int, lines: list[str], line_index: int):
    trimmed = line.strip()
    if trimmed.startswith("let "):
        stmt = _parse_declaration(trimmed, line_number)
        if stmt:
            stmt["span"] = _span(line_number, body_column, len(trimmed))
        return stmt
    if trimmed.startswith("return"):
        rest = trimmed[7:].strip() if len(trimmed) > 7 else ""
        value = _fix_await_span(_parse_expression_str(rest, 1), line_number) if rest else None
        return {"kind": "return", "span": _span(line_number, body_column, len(trimmed)), "value": value}
    if trimmed.startswith("say "):
        return _parse_simple_stmt("say", trimmed[4:].strip(), line_number, body_column)
    if trimmed.startswith("raise "):
        return _parse_simple_stmt("raise", trimmed[6:].strip(), line_number, body_column)
    if trimmed == "break":
        return _parse_simple_stmt("break", "", line_number, body_column)
    if trimmed == "continue":
        return _parse_simple_stmt("continue", "", line_number, body_column)
    if trimmed.startswith("import "):
        rest = trimmed[7:].strip()
        parts = rest.split(" as ", 1)
        path = parts[0].strip()
        alias = parts[1].strip() if len(parts) > 1 else None
        # explicit = `import` keyword (vs `use`), Rust semantics.
        return {"explicit": True, "kind": "import", "path": path.strip('"'), "span": _span(line_number, body_column, len(trimmed)), "alias": alias}
    if trimmed.startswith("module "):
        name = trimmed[7:].strip()
        return {"kind": "module", "name": name, "span": _span(line_number, body_column, len(trimmed))}
    if trimmed.startswith("use "):
        rest = trimmed[4:].strip()
        parts = rest.split(" as ", 1)
        trait_name = parts[0].strip()
        method = ""
        name = parts[1].strip() if len(parts) > 1 else ""
        return {"kind": "trait_use", "span": _span(line_number, body_column, len(trimmed)), "trait": trait_name, "method": method, "name": name}
    if trimmed.startswith("type "):
        rest = trimmed[5:].strip()
        parts = rest.split(" = ", 1)
        name = parts[0].strip()
        target = parts[1].strip() if len(parts) > 1 else ""
        return {"kind": "type_alias", "name": name, "span": _span(line_number, body_column, len(trimmed)), "target": target, "type_params": []}
    if trimmed.startswith("if "):
        stmt, next_index = _parse_if_statement(line, line_number, body_column, lines, line_index)
        return (stmt, next_index)
    if trimmed.startswith("while "):
        stmt, next_index = _parse_while_statement(trimmed, line_number, body_column, lines, line_index)
        return (stmt, next_index)
    if trimmed.startswith("for "):
        stmt, next_index = _parse_for_statement(trimmed, line_number, body_column, lines, line_index)
        return (stmt, next_index)
    if trimmed == "try:":
        stmt, next_index = _parse_try_statement(trimmed, line_number, body_column, lines, line_index)
        return (stmt, next_index)
    if _is_function_header(trimmed):
        stmt, next_index = _parse_function_statement(line, line_number, body_column, lines, line_index)
        return (stmt, next_index)
    if trimmed.startswith("class "):
        stmt, next_index = _parse_class_statement(line, line_number, body_column, lines, line_index)
        return (stmt, next_index)
    if trimmed.startswith("trait ") or trimmed.startswith("interface "):
        stmt, next_index = _parse_trait_statement(line, line_number, body_column, lines, line_index)
        return (stmt, next_index)

    stmt = _parse_assignment(trimmed, line_number)
    if stmt:
        stmt["span"] = _span(line_number, body_column, len(trimmed))
        return stmt
    expr = _fix_await_span(_parse_expression_str(trimmed, 1), line_number)
    return {"kind": "expression", "span": _span(line_number, body_column, len(trimmed)), "value": expr}


def _parse_if_statement(line: str, line_number: int, body_column: int, lines: list[str], line_index: int):
    trimmed = line.strip()
    rest = trimmed[3:].strip()
    condition_text = rest[:-1].strip() if rest.endswith(":") else rest.strip()
    cond = _parse_expression_str(condition_text, 1)
    if "span" in cond:
        cond["span"] = _span(1, 1, len(condition_text))
    header_len = len(trimmed)
    current_indent = _indent_width(line)
    stmt = {"condition": cond, "else_branch": None, "kind": "if", "span": _span(line_number, body_column, header_len), "then_branch": {"statements": []}}
    next_index = line_index + 1

    if line_index + 1 < len(lines):
        next_line = lines[line_index + 1]
        next_indent = _indent_width(next_line)
        if next_indent > current_indent:
            result = _parse_block(lines, line_index + 1, next_indent)
            stmt["then_branch"] = {"statements": result["statements"]}
            next_index = result["next"]

            if result["next"] < len(lines):
                next_after = lines[result["next"]]
                next_trimmed = next_after.lstrip()
                next_indent_after = _indent_width(next_after)
                if next_indent_after == current_indent and (next_trimmed == "else:" or next_trimmed.startswith("else:")):
                    else_result = _parse_block(lines, result["next"] + 1, next_indent_after + 4)
                    stmt["else_branch"] = {"statements": else_result["statements"]}
                    next_index = else_result["next"]

    return (stmt, next_index)


def _parse_while_statement(trimmed: str, line_number: int, body_column: int, lines: list[str], line_index: int):
    rest = trimmed[6:].strip()
    condition_text = rest[:-1].strip() if rest.endswith(":") else rest.strip()
    cond = _parse_expression_str(condition_text, 1)
    if "span" in cond:
        cond["span"] = _span(1, 1, len(condition_text))
    header_len = len(trimmed)
    header_indent = _indent_width(lines[line_index])
    stmt = {"body": {"statements": []}, "condition": cond, "kind": "while", "span": _span(line_number, body_column, header_len)}
    next_index = line_index + 1

    if line_index + 1 < len(lines):
        next_line = lines[line_index + 1]
        next_indent = _indent_width(next_line)
        if next_indent > header_indent:
            result = _parse_block(lines, line_index + 1, next_indent)
            stmt["body"] = {"statements": result["statements"]}
            next_index = result["next"]

            if result["next"] < len(lines):
                else_line = lines[result["next"]]
                else_trimmed = else_line.lstrip()
                else_indent = _indent_width(else_line)
                if else_indent == header_indent and (else_trimmed == "else:" or else_trimmed.startswith("else:")):
                    else_result = _parse_block(lines, result["next"] + 1, else_indent + 4)
                    stmt["else_branch"] = {"statements": else_result["statements"]}
                    next_index = else_result["next"]

    return (stmt, next_index)


def _parse_for_statement(trimmed: str, line_number: int, body_column: int, lines: list[str], line_index: int):
    rest = trimmed[4:].strip()
    rest = rest[:-1].strip() if rest.endswith(":") else rest.strip()
    parts = rest.split(" in ", 1)
    binding = parts[0].strip() if parts else ""
    iterable_str = parts[1].strip() if len(parts) > 1 else ""
    iterable = _parse_expression_str(iterable_str, 1)
    if "span" in iterable:
        iterable["span"] = _span(1, 1, len(iterable_str))
    header_len = len(trimmed)
    stmt = {"binding": binding, "body": {"statements": []}, "iterable": iterable, "kind": "for", "span": _span(line_number, body_column, header_len)}
    next_index = line_index + 1

    if line_index + 1 < len(lines):
        next_line = lines[line_index + 1]
        next_indent = _indent_width(next_line)
        if next_indent > _indent_width(trimmed):
            result = _parse_block(lines, line_index + 1, next_indent)
            stmt["body"] = {"statements": result["statements"]}
            next_index = result["next"]

    return (stmt, next_index)


def _parse_try_statement(trimmed: str, line_number: int, body_column: int, lines: list[str], line_index: int):
    header_len = len(trimmed)
    header_indent = _indent_width(lines[line_index])
    stmt = {"binding": None, "body": {"statements": []}, "catch_body": {"statements": []}, "kind": "try_catch", "span": _span(line_number, body_column, header_len)}
    next_index = line_index + 1

    if line_index + 1 < len(lines):
        next_line = lines[line_index + 1]
        next_indent = _indent_width(next_line)
        if next_indent > header_indent:
            result = _parse_block(lines, line_index + 1, next_indent)
            stmt["body"] = {"statements": result["statements"]}
            next_index = result["next"]

            if result["next"] < len(lines):
                catch_line = lines[result["next"]]
                catch_trimmed = catch_line.lstrip()
                catch_indent = _indent_width(catch_line)
                if (catch_trimmed.startswith("catch") or catch_trimmed == "catch:") and catch_indent == header_indent:
                    binding_text = catch_trimmed[len("catch"):].strip().rstrip(":").strip()
                    stmt["binding"] = binding_text or None
                    catch_result = _parse_block(lines, result["next"] + 1, catch_indent + 4)
                    stmt["catch_body"] = {"statements": catch_result["statements"]}
                    next_index = catch_result["next"]

    return (stmt, next_index)


def _parse_function_statement(line: str, line_number: int, body_column: int, lines: list[str], line_index: int):
    trimmed = line.strip()
    stmt = _parse_function_header(trimmed, line_number, body_column)
    header_indent = _indent_width(line)
    next_index = line_index + 1

    if line_index + 1 < len(lines):
        next_line = lines[line_index + 1]
        next_indent = _indent_width(next_line)
        if next_indent > header_indent:
            result = _parse_block(lines, line_index + 1, next_indent)
            stmt["body"] = {"statements": result["statements"]}
            next_index = result["next"]

    return (stmt, next_index)


def _parse_class_statement(line: str, line_number: int, body_column: int, lines: list[str], line_index: int):
    trimmed = line.strip()
    header_len = len(trimmed)
    name = trimmed[6:].strip().rstrip(":")
    header_indent = _indent_width(line)
    stmt = {"base": None, "body": {"statements": []}, "kind": "class", "name": name, "span": _span(line_number, body_column, header_len)}
    next_index = line_index + 1

    if line_index + 1 < len(lines):
        next_line = lines[line_index + 1]
        next_indent = _indent_width(next_line)
        if next_indent > header_indent:
            result = _parse_block(lines, line_index + 1, next_indent)
            stmt["body"] = {"statements": result["statements"]}
            next_index = result["next"]

    return (stmt, next_index)


def _parse_trait_statement(line: str, line_number: int, body_column: int, lines: list[str], line_index: int):
    trimmed = line.strip()
    keyword = "trait" if trimmed.startswith("trait ") else "interface"
    name = trimmed[len(keyword):].strip().rstrip(":")
    header_len = len(trimmed)
    header_indent = _indent_width(line)
    stmt = {"body": {"statements": []}, "kind": keyword, "name": name, "span": _span(line_number, body_column, header_len)}
    next_index = line_index + 1

    if line_index + 1 < len(lines):
        next_line = lines[line_index + 1]
        next_indent = _indent_width(next_line)
        if next_indent > header_indent:
            result = _parse_block(lines, line_index + 1, next_indent)
            stmt["body"] = {"statements": result["statements"]}
            next_index = result["next"]

    return (stmt, next_index)


def _parse_program(source: str, source_name: str):
    # CRLF/CR normalize like the owned parser (parse_general).
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    lines = source.split("\n")

    indent_stack = [0]
    depth = 0
    for i, line in enumerate(lines):
        trimmed = line.lstrip()
        if not trimmed:
            continue
        current = _indent_width(line)
        if current % 4 != 0:
            return None, [{"code": "ZEPA-SYNTAX-001", "column": None, "help": "check the surrounding syntax and delimiters", "line": i + 1, "message": f"invalid indentation at line {i + 1}", "severity": "error", "source_name": source_name}]
        top = indent_stack[-1] if indent_stack else 0
        if current > top:
            if current != top + 4:
                return None, [{"code": "ZEPA-SYNTAX-001", "column": None, "help": "indent one level at a time", "line": i + 1, "message": f"unexpected indentation at line {i + 1}", "severity": "error", "source_name": source_name}]
            indent_stack.append(current)
            depth += 1
        else:
            found = None
            for j in range(len(indent_stack) - 1, -1, -1):
                if indent_stack[j] == current:
                    found = j
                    break
            if found is None:
                return None, [{"code": "ZEPA-SYNTAX-001", "column": None, "help": "dedent to an existing block level", "line": i + 1, "message": f"inconsistent dedent at line {i + 1}", "severity": "error", "source_name": source_name}]
            depth = found
            indent_stack = indent_stack[:depth + 1]

    lexed = lex(source, source_name)
    if isinstance(lexed, str):
        tokens = json.loads(lexed)
    else:
        tokens = lexed

    if tokens.get("kind") in ("zepa.diagnostics", "zap.diagnostics"):  # dual-read legacy kind
        return None, tokens.get("diagnostics", [])

    token_list = tokens.get("tokens", [])
    # Stack-based delimiter matching, mirroring owned parser.zp
    # delimiter_diagnostics: mismatched pairs ([)] and unclosed braces
    # are errors, spans are expression-relative, and the EOF token is
    # ignored for the last position (files ending in a newline).
    stack = []
    base_line = 1
    base_column = 1
    boundary_line = 1
    boundary_end = 0
    last_line = 1
    last_column = 1
    expr_started = False
    prev_kind = ""
    prev_value = ""
    # Keywords after which an expression is expected, so an extra
    # closer is 'expected expression, got R...' (Rust wording);
    # after a complete expression it is 'unexpected token after
    # expression'. Mirrors owned parser.zp delimiter_diagnostics.
    expr_keywords = {"say", "return", "raise", "not", "await", "if", "elif", "while", "for", "in", "let", "fn", "class", "import", "export", "try", "catch", "except", "else", "trait", "interface", "module", "async", "public", "private", "protected"}
    openers = {"left_bracket": "[", "left_brace": "{", "left_paren": "("}
    closers = {"right_bracket": "]", "right_brace": "}", "right_paren": ")"}
    closer_names = {"right_bracket": "RBracket", "right_brace": "RBrace", "right_paren": "RParen"}
    matching = {"[": "]", "{": "}", "(": ")"}

    def _diag(line, column, message):
        return [{"code": "ZEPA-SYNTAX-001", "column": column, "help": "check the surrounding syntax and delimiters", "line": line, "message": message, "severity": "error", "source_name": source_name}]

    for token in token_list:
        kind = token.get("kind")
        span = token.get("span", {})
        if kind != "end":
            last_line = span.get("line", 1)
            last_column = span.get("column", 1) + span.get("length", 0)
        if not stack and not expr_started:
            if kind in ("name", "number", "text", "left_bracket", "left_brace", "left_paren"):
                base_line = span.get("line", 1)
                base_column = span.get("column", 1)
                expr_started = True
        if kind in openers:
            stack.append(openers[kind])
        elif kind in closers:
            if not stack:
                column = span.get("column", 1) - boundary_end
                if span.get("line") != boundary_line or column < 1:
                    column = span.get("column")
                if prev_kind in ("number", "text", "right_bracket", "right_brace", "right_paren") or (prev_kind == "name" and prev_value not in expr_keywords):
                    message = "unexpected token after expression at {}:{}".format(span.get("line"), column)
                else:
                    message = "expected expression, got {} at {}:{}".format(closer_names[kind], span.get("line"), column)
                return None, _diag(span.get("line"), column, message)
            top = stack[-1]
            if matching[top] != closers[kind]:
                expected = matching[top]
                line = span.get("line", 1)  # physical line, as owned
                column = span.get("column", 1)
                if span.get("line") == base_line:
                    column = span.get("column", 1) - base_column + 1
                message = "expected '{}' at {}:{}".format(expected, line, column)
                return None, _diag(line, column, message)
            stack.pop()
        if kind == "equal" and not stack:
            boundary_line = span.get("line", 1)
            boundary_end = span.get("column", 1) + span.get("length", 0)
            expr_started = False
        if kind == "name" and token.get("value") in ("say", "return", "raise"):
            boundary_line = span.get("line", 1)
            boundary_end = span.get("column", 1) + span.get("length", 0)
            expr_started = False
        if kind != "end":
            prev_kind = kind
            prev_value = token.get("value") if kind == "name" else ""

    if stack:
        expected = matching[stack[-1]]
        line = last_line  # physical line, as owned
        column = last_column
        if last_line == base_line:
            column = last_column - base_column + 1
        message = "expected '{}' at {}:{}".format(expected, line, column)
        return None, _diag(line, column, message)

    # `3.14`: no float literal in the language; Rust reports
    # expected member name after '.', got Number(14) with null
    # line/column. Token sequence number-dot-number mirrors it
    # (string contents are single text tokens, never matched).
    for a, b, c in zip(token_list, token_list[1:], token_list[2:]):
        if a.get("kind") == "number" and b.get("kind") == "dot" and c.get("kind") == "number":
            return None, [{"code": "ZEPA-SYNTAX-001", "column": None, "help": "check the surrounding syntax and delimiters", "line": None, "message": "expected member name after '.', got Number({})".format(c.get("value")), "severity": "error", "source_name": source_name}]

    for i, line in enumerate(lines):
        trimmed = line.lstrip()
        # Generic defaults (`fn f<T = number>`) are rejected by
        # Rust and owned (all prefix forms); mirror the wording.
        if _is_function_header(trimmed) and "<" in trimmed and "(" in trimmed:
            raw_name = _strip_fn_prefixes(trimmed)[0][3:].split("(", 1)[0].strip()
            if "<" in raw_name and raw_name.endswith(">"):
                inner = raw_name[raw_name.index("<") + 1:-1]
                for candidate in _split_params(inner):
                    candidate = candidate.strip()
                    if "=" in candidate:
                        return None, [{"code": "ZEPA-SYNTAX-001", "column": 1, "help": "Review the surrounding syntax.", "kind": "SyntaxError", "line": i + 1, "message": "invalid generic type parameter '{}'".format(candidate), "notes": [], "severity": "error", "source_name": source_name}]
        if trimmed.startswith("let ") and "=" not in trimmed:
            return None, [{"code": "ZEPA-SYNTAX-001", "column": None, "help": "check the surrounding syntax and delimiters", "line": None, "message": "declaration expects '='", "severity": "error", "source_name": source_name}]

    statements = []
    i = 0
    while i < len(lines):
        line = lines[i]
        trimmed = line.lstrip()
        if not trimmed:
            i += 1
            continue
        current_indent = _indent_width(line)
        if current_indent != 0:
            i += 1
            continue
        result = _parse_line_statement(line, i + 1, 1, lines, i)
        if isinstance(result, tuple):
            stmt, next_i = result
            if stmt:
                statements.append(stmt)
            i = next_i
        else:
            stmt = result
            if stmt:
                statements.append(stmt)
            i += 1

    ast = {"ast": {"statements": statements}, "kind": "zepa.ast", "schema_version": SCHEMA_VERSION, "source_name": source_name}
    return ast, []


def parse_ast(source: str, source_name: str) -> str:
    ast, diagnostics = _parse_program(source, source_name)
    if diagnostics:
        return _diagnostics_json(diagnostics, source_name)
    statements_str = ",".join(_stmt_json(s) for s in ast["ast"]["statements"])
    return '{"ast":{"statements":[' + statements_str + ']},"kind":"zepa.ast","schema_version":' + str(SCHEMA_VERSION) + ',"source_name":' + _quoted(source_name) + "}"


def parse_diagnostics(source: str, source_name: str) -> str:
    ast, diagnostics = _parse_program(source, source_name)
    if diagnostics:
        return _diagnostics_json(diagnostics, source_name)
    return '{"diagnostics":[],"kind":"zepa.diagnostics","schema_version":' + str(SCHEMA_VERSION) + ',"source_name":' + _quoted(source_name) + "}"


def main():
    if len(sys.argv) < 3:
        print("Usage: parser.py <ast|diagnostics> <file.zp>", file=sys.stderr)
        sys.exit(1)
    mode = sys.argv[1]
    file_path = sys.argv[2]
    source = Path(file_path).read_text(encoding="utf-8")
    source_name = Path(file_path).as_posix()
    if mode == "ast":
        print(parse_ast(source, source_name))
    elif mode == "diagnostics":
        print(parse_diagnostics(source, source_name))
    else:
        print(f"Unknown mode: {mode}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
