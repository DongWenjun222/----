from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_CONFIG = {
    "symbols": "all",
    "rule": "fixed",
    "roll_days": 5,
    "confirm_days": 3,
    "price_field": "settle",
    "output_excel": "output/roll_yield_report.xlsx",
    "refresh": False,
    "plots": {
        "roll_nav": "output/roll_yield_nav.png",
        "annual": "output/annual_roll_yield.png",
    },
}


def load_config(path: str | Path) -> dict[str, Any]:
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with config_path.open("r", encoding="utf-8") as fh:
        user_config = json.loads(_strip_json_comments(fh.read()))

    config = _deep_merge(DEFAULT_CONFIG, user_config)
    _validate_config(config, config_path)
    return config


def _strip_json_comments(text: str) -> str:
    output: list[str] = []
    in_string = False
    escaped = False
    i = 0

    while i < len(text):
        char = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""

        if in_string:
            output.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            i += 1
            continue

        if char == '"':
            in_string = True
            output.append(char)
            i += 1
            continue

        if char == "/" and nxt == "/":
            i += 2
            while i < len(text) and text[i] not in "\r\n":
                i += 1
            continue

        if char == "/" and nxt == "*":
            i += 2
            while i + 1 < len(text) and not (text[i] == "*" and text[i + 1] == "/"):
                output.append("\n" if text[i] in "\r\n" else " ")
                i += 1
            i += 2
            continue

        output.append(char)
        i += 1

    return "".join(output)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _validate_config(config: dict[str, Any], config_path: Path) -> None:
    missing = [key for key in ("start", "end") if not config.get(key)]
    if missing:
        joined = ", ".join(missing)
        raise ValueError(f"{config_path} is missing required field(s): {joined}")

    if config["rule"] not in {"fixed", "volume", "oi"}:
        raise ValueError("rule must be one of: fixed, volume, oi")

    if config["price_field"] not in {"settle", "close"}:
        raise ValueError("price_field must be one of: settle, close")

    if not isinstance(config.get("plots"), dict):
        raise ValueError("plots must be an object")
