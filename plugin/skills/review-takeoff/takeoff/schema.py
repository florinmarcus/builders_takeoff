"""Check a value against review.schema.v0.json with the standard library only (W1.5a, ADR 0006).

Only the JSON Schema keywords our schema uses are known. An unknown keyword is refused, never skipped, so the
schema file stays the contract. Problems are plain English, each starting with the place: 'sections/4/lines/0/unit:'.
"""
from __future__ import annotations

import re
from typing import Any

# Keywords that only describe; they check nothing. ('format' is not checked by default in JSON Schema either.)
_NOTES = {"$schema", "$id", "title", "description", "format", "$defs"}
_CHECKS = {"type", "const", "enum", "required", "properties", "additionalProperties", "items", "minItems",
           "maxItems", "minLength", "pattern", "minimum", "$ref", "if", "then", "else"}
KEYWORDS = frozenset(_NOTES | _CHECKS)

_TYPE_WORDS = {"object": "an object", "array": "a list", "string": "text", "integer": "a whole number",
               "number": "a number", "boolean": "true or false", "null": "null"}


def _is_type(value: Any, name: str) -> bool:
    if name == "integer":
        return (isinstance(value, int) and not isinstance(value, bool)) or (
            isinstance(value, float) and value.is_integer())
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, {"object": dict, "array": list, "string": str, "boolean": bool,
                              "null": type(None)}[name])


def _same(a: Any, b: Any) -> bool:
    """JSON equality: 1 == 1.0, but true is not 1."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    return a == b


def schema_problems(value: Any, schema: dict) -> list[str]:
    """All the places where value breaks schema, sorted by place. Empty means ok."""
    out: list[tuple[str, str]] = []
    _check(value, schema, schema, [], out)
    return [f"{place or '(top)'}: {msg}" for place, msg in sorted(out, key=lambda p: p[0])]


def _check(value: Any, node: dict, root: dict, path: list[str], out: list) -> None:
    unknown = set(node) - KEYWORDS
    if unknown:
        raise ValueError(f"schema keyword not known to takeoff.schema: {', '.join(sorted(unknown))}")

    def bad(msg: str, at: list[str] = path) -> None:
        out.append(("/".join(at), msg))

    if "$ref" in node:
        ref = node["$ref"]
        if not ref.startswith("#/"):
            raise ValueError(f"only local $ref is known, not {ref}")
        target = root
        for part in ref[2:].split("/"):
            target = target[part]
        _check(value, target, root, path, out)

    if "type" in node and not _is_type(value, node["type"]):
        bad(f"{value!r} is not {_TYPE_WORDS[node['type']]}")
        return
    if "const" in node and not _same(value, node["const"]):
        bad(f"{value!r} must be {node['const']!r}")
    if "enum" in node and not any(_same(value, e) for e in node["enum"]):
        bad(f"{value!r} is not one of: {', '.join(map(str, node['enum']))}")

    if isinstance(value, str):
        if "minLength" in node and len(value) < node["minLength"]:
            bad("must not be empty" if node["minLength"] == 1 else f"needs at least {node['minLength']} characters")
        if "pattern" in node and not re.search(node["pattern"], value):
            bad(f"{value!r} is not in the right form ({node['pattern']})")
    if _is_type(value, "number") and "minimum" in node and value < node["minimum"]:
        bad(f"{value!r} is less than {node['minimum']}")

    if isinstance(value, list):
        if "minItems" in node and len(value) < node["minItems"]:
            bad(f"needs at least {node['minItems']} items, has {len(value)}")
        if "maxItems" in node and len(value) > node["maxItems"]:
            bad("must be empty" if node["maxItems"] == 0 else
                f"may have at most {node['maxItems']} items, has {len(value)}")
        if "items" in node:
            for i, item in enumerate(value):
                _check(item, node["items"], root, path + [str(i)], out)

    if isinstance(value, dict):
        for key in node.get("required", []):
            if key not in value:
                bad(f"{key} is missing")
        props = node.get("properties", {})
        for key, sub in props.items():
            if key in value:
                _check(value[key], sub, root, path + [key], out)
        if node.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    bad(f"{key} is not allowed here")

    if "if" in node:
        probe: list = []
        _check(value, node["if"], root, path, probe)
        branch = node.get("else") if probe else node.get("then")
        if branch is not None:
            _check(value, branch, root, path, out)
