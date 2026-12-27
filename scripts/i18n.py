# SPDX-License-Identifier: GPL-3.0-or-later
"""Interface languages.

The code is written in English. Each file in languages/ maps those texts to another language;
"language" holds the name shown in the settings and "font", optional, the font for its characters. A missing text stays in English.
"""
import json
import re

import paths

FOLDER = paths.APP / "languages"

_table = {}


def _read(file):
    try:
        data = json.loads(file.read_text("utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def available():
    """code -> name of the language."""
    files = {f.stem: _read(f).get("language") for f in sorted(FOLDER.glob("*.json"))}
    return {"en": "English", **{code: name for code, name in files.items() if name}}


def use(code):
    global _table
    _table = {} if code == "en" else {k: v for k, v in _read(FOLDER / f"{code}.json").items()
                                      if isinstance(v, str) and v}


def font():
    """Font for the characters that Segoe UI does not have. The same ideograms change between languages."""
    return _table.get("font", "Segoe UI")


def tr(text):
    if text in _table:
        return _table[text]
    numbered = re.fullmatch(r"(.+) (\d+)", text)  # such as "Front 2"
    return f"{_table.get(numbered[1], numbered[1])} {numbered[2]}" if numbered else text
