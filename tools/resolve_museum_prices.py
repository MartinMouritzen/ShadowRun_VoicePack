#!/usr/bin/env python3
"""Resolve Hong Kong's museum labels from immutable scene integer defaults, never filler text."""
import argparse
import json
from pathlib import Path
import re
import urllib.request

from extract_bark_speakers import fields, f1, parameters, sub, subs, text


def resolve(scene, barks):
    defaults = {}
    for item in subs(scene, 5):
        name = text(sub(item, 6, 3))
        if name and name.startswith("Museum_Value_"):
            defaults[name] = next(value for field, wire, value in fields(item) if field == 1 and wire == 0)
    # These values are prices, not the changing accumulated loot counter. Refuse to materialize
    # a default if the scene has any action writing to that price variable later in the mission.
    for trigger in subs(scene, 1):
        for branch in subs(trigger, 4) + subs(trigger, 9):
            for action in subs(branch, 1):
                name = f1(action) or ""
                if "Variable" not in name or name.startswith("Get "):
                    continue
                args = parameters(action)
                targets = set(args[0].get("names") or []) if args else set()
                if targets & defaults.keys():
                    raise ValueError(f"Mutable museum price in {f1(trigger)}: {targets & defaults.keys()}")
    result = {}
    for key, bark in barks.items():
        match = re.fullmatch(r"(.+): ¥\$\(scene\.(Museum_Value_\w+)\)", bark.get("text") or "")
        if not match:
            continue
        label, variable = match.groups()
        value = defaults[variable]
        result[key] = {"sourceText": bark["text"], "spoken": f"{label}: {value} nuyen.",
                       "variable": variable, "value": value,
                       "source": "a2_museum_s1.srt.bytes: SceneDef field 5 integer default"}
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("scene", help="installed a2_museum_s1.srt.bytes")
    ap.add_argument("--apply", action="store_true", help="save the verified spoken edits through Voice Lab")
    ap.add_argument("--lab", default="http://localhost:3719")
    args = ap.parse_args()
    root = Path(__file__).resolve().parents[1]
    data = root / "app/data/hk"
    result = resolve(Path(args.scene).read_bytes(), json.loads((data / "barks.json").read_text()))
    if len(result) != 13:
        raise ValueError(f"Expected 13 reviewed museum labels; found {len(result)}")
    if args.apply:
        for key, row in result.items():
            request = urllib.request.Request(args.lab + "/api/text/set",
                data=json.dumps({"game": "srr-hk", "key": key, "text": row["spoken"]}).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=60) as response:
                reply = json.load(response)
            if not reply.get("ok"):
                raise ValueError(reply)
        (root / "docs/HK_MUSEUM_PRICE_SPEECH.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
