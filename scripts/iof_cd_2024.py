"""IOF 2024 control-description dictionary helpers (standard library only)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


DEFAULT_DICTIONARY = Path(__file__).resolve().parents[1] / "references" / "iof-2024-cd-symbols.json"

COLUMN_BY_PREFIX = {
    "0": "C",
    "1": "D",
    "2": "D",
    "3": "D",
    "4": "D",
    "5": "D",
    "6": "D",
    "7": "D",
    "8": "E",
    "9": "F",
    "10": "F",
    "11": "F",
    "12": "G",
    "13": "H",
    "14": "special",
    "15": "special",
    "16": "special",
}

DIRECTIONAL_G_CODES = {"12.1", "12.4", "12.5", "12.6", "12.7", "12.12"}
DIRECTIONS = {"N", "NE", "E", "SE", "S", "SW", "W", "NW"}

EXPLICIT_LEGACY_OVERRIDES = {
    "11.7": ("12.7", "G"),
    "11.8": ("12.7", "G"),
}


def load_dictionary(path: Path | str | None = None) -> dict[str, Any]:
    """Load the local IOF 2024 symbol dictionary."""
    target = Path(path) if path is not None else DEFAULT_DICTIONARY
    data = json.loads(target.read_text(encoding="utf-8"))
    if "symbols" not in data or not isinstance(data["symbols"], list):
        raise ValueError(f"Invalid control-description dictionary: {target}")
    return data


def _split_direction(code: str) -> tuple[str, str]:
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)([NSEW]{1,2})?", code.strip().upper())
    if not match:
        return code.strip().upper(), ""
    return match.group(1), match.group(2) or ""


def normalize_code(code: str, standard: str = "2024", data: dict[str, Any] | None = None) -> str:
    """Normalize a legacy alias to an IOF 2024 code; unknown codes pass through."""
    base, direction = _split_direction(str(code or ""))
    if standard.lower() not in ("2018", "legacy") or not data:
        return f"{base}{direction}"
    if base in EXPLICIT_LEGACY_OVERRIDES:
        return f"{EXPLICIT_LEGACY_OVERRIDES[base][0]}{direction}"
    for symbol in data["symbols"]:
        aliases = {str(a).upper() for a in symbol.get("aliases", [])}
        if base in aliases or f"{base}{direction}" in aliases:
            return f"{symbol['code']}{direction}"
    return f"{base}{direction}"


def lookup(query: str, standard: str = "2024", data: dict[str, Any] | None = None) -> dict[str, Any]:
    """Find dictionary entries by code, alias, English name, Chinese name, or map symbol."""
    data = data or load_dictionary()
    needle = str(query or "").strip().lower()
    if not needle:
        return {"query": query, "standard": standard, "matches": [], "candidates": []}
    base, direction = _split_direction(needle.upper())
    normalized_base, _ = _split_direction(normalize_code(base, standard, data))

    matches: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    for symbol in data["symbols"]:
        code = str(symbol.get("code", ""))
        fields = [
            code,
            str(symbol.get("name_en", "")),
            str(symbol.get("name_zh", "")),
            str(symbol.get("description_zh", "")),
            *[str(a) for a in symbol.get("aliases", [])],
            *[str(m) for m in symbol.get("map_symbols", [])],
        ]
        exact = any(needle == f.lower() for f in fields)
        alias_match = normalized_base == code and standard.lower() in ("2018", "legacy")
        partial = any(needle in f.lower() for f in fields)
        item = {
            "code": code,
            "column": symbol.get("column"),
            "name_en": symbol.get("name_en"),
            "name_zh": symbol.get("name_zh"),
            "description_zh": symbol.get("description_zh"),
            "directionality": symbol.get("directionality", {}),
            "map_symbols": symbol.get("map_symbols", []),
            "aliases": symbol.get("aliases", []),
            "page": symbol.get("page"),
            "examples": symbol.get("examples", []),
        }
        allowed_suffixes = set(item["directionality"].get("allowed_suffixes", []))
        code_match = normalized_base == code and (not direction or direction in allowed_suffixes or code in {"0.1", "0.2"})
        code_with_direction = f"{code}{direction}".lower()
        if exact or alias_match or code_match or needle == code_with_direction:
            matches.append(item)
        elif partial:
            candidates.append(item)
    return {
        "query": query,
        "standard": standard,
        "normalized_code": f"{normalized_base}{direction}" if normalized_base != base or direction else None,
        "matches": matches,
        "candidates": candidates[:20],
    }


def validate_cd_cols(iof_cols: dict[str, Any], standard: str = "2024", data: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate one control's A-H dictionary codes and cross-column dependencies."""
    data = data or load_dictionary()
    cols = {key: str(value or "").strip() for key, value in (iof_cols or {}).items()}
    errors: list[str] = []
    warnings: list[str] = []
    normalized: dict[str, str] = {}

    legacy = standard.lower() in ("2018", "legacy")
    codes_by_column = {
        str(symbol.get("code")): str(symbol.get("column"))
        for symbol in data["symbols"]
    }

    for key in ("C", "D", "E", "F", "G", "H"):
        raw = cols.get(key, "")
        if not raw:
            continue
        for part in re.split(r"[,;/]", raw):
            part = part.strip()
            if not part:
                continue
            candidate = normalize_code(part, standard, data)
            code, direction = _split_direction(candidate)
            if legacy and key == "F" and part.split("N")[0].split("E")[0].split("S")[0].split("W")[0] == "11.7":
                candidate, code, direction = "11.1", "11.1", ""
            normalized[key] = candidate
            if direction and direction not in DIRECTIONS:
                errors.append(f"Col {key}: invalid direction suffix in {part!r}")
                continue
            if code not in codes_by_column:
                errors.append(f"Col {key}: unknown {standard} code {part!r}")
                continue
            expected = codes_by_column[code]
            if legacy and expected == "F" and code == "12.7" and key == "G":
                expected = "G"
            if legacy and expected == "D" and key == "E":
                warnings.append(f"Col E: code {part!r} is a second control feature in legacy data")
                expected = "E"
            if expected != key and not (legacy and expected == "special"):
                errors.append(f"Col {key}: code {part!r} belongs to column {expected}")
            if expected == "G" and direction and code not in DIRECTIONAL_G_CODES:
                errors.append(f"Col {key}: code {code} does not accept direction suffix {direction}")
            if legacy and candidate != part.upper():
                warnings.append(f"Col {key}: legacy code {part} maps to {candidate}")

    b_col = cols.get("B", "")
    if b_col and not re.fullmatch(r"S[1-9][0-9]*|[0-9]+", b_col.upper()):
        errors.append(f"Col B: invalid control code {b_col!r}")
    elif b_col.isdigit() and int(b_col) <= 30:
        errors.append(f"Col B: control code must be > 30 (got {b_col})")

    raw_d = cols.get("D", "")
    if raw_d and re.search(r"[,;/]", raw_d):
        errors.append("Col D: only one control feature is permitted; use Col E for a second feature")

    f_base, _ = _split_direction(normalized.get("F", cols.get("F", "")))
    g_base, _ = _split_direction(normalized.get("G", cols.get("G", "")))
    if f_base in {"10.1", "10.2"} and not (normalized.get("D") and normalized.get("E")):
        errors.append(f"Col F {f_base}: crossing/junction requires both Col D and Col E features")
    if g_base == "12.14" and not (normalized.get("D") and normalized.get("E")):
        errors.append("Col G 12.14: between requires both Col D and Col E features")

    return {
        "ok": not errors,
        "standard": standard,
        "errors": errors,
        "warnings": warnings,
        "normalized": normalized,
    }
