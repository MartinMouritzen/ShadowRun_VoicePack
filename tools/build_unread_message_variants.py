#!/usr/bin/env python3
"""Build HK computer narration for 0 through 6 unread messages and the explicit 7+ case.

Can refresh only these variants without rebuilding unrelated segmentation or scene values.
The full build_line_segments pass calls the same source-derived function.
"""
import argparse
import json
from pathlib import Path
import re

AXIS = "unread-messages"
TOKEN = re.compile(r"\$\+*\(scene\.numUnreadMessages\)", re.I)
PHRASE = re.compile(TOKEN.pattern + r"\s+unread messages\b", re.I)
WORDS = ("zero", "one", "two", "three", "four", "five", "six")


def build(characters, segments=None):
    out = {}
    for line in (characters.get("narrator") or {}).get("lines", []):
        raw = line.get("t") or ""
        if not TOKEN.search(raw):
            continue
        key = f'{line["c"]}_{line["n"]}'
        if (segments or {}).get(key) or not PHRASE.search(raw):
            raise ValueError(f"Unread-message narration needs review: {key}")
        values = {}
        for count, word in enumerate(WORDS):
            phrase = f"{word} unread message" + ("" if count == 1 else "s")
            values[f"unread{count}"] = PHRASE.sub(phrase, raw)
        values["unreadmany"] = PHRASE.sub("unread messages", raw)
        if any(re.search(r"\$\+*\(|\{\{", text) for text in values.values()):
            raise ValueError(f"Unresolved markup in unread-message narration: {key}")
        out[key] = {"axes": [AXIS], "v": values}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=Path(__file__).resolve().parents[1] / "app/data/hk")
    args = ap.parse_args()
    read = lambda name: json.loads((args.data / name).read_text())
    doc = read("variants.json")
    updated = build(read("characters.json"), read("line_segments.json"))
    doc["segments"] = {k: v for k, v in doc.get("segments", {}).items()
                       if AXIS not in v.get("axes", [])}
    doc["segments"].update(updated)
    (args.data / "variants.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    print(f"Unread-message variants: {len(updated)} nodes, {sum(len(v['v']) for v in updated.values())} runtime keys")


if __name__ == "__main__":
    main()
