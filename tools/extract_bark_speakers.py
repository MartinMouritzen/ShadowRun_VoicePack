#!/usr/bin/env python3
"""Extract speaker semantics for actor-targeted scene barks.

The ordinary extras extractor resolves the actor named by a Display Text over Actor action.  It
cannot resolve actions aimed at ``Triggering Actor`` or a numbered ``Get Map Item (Player)`` party
slot. Sometimes a trigger condition pins the triggering actor to one map actor, and sometimes it
intentionally means whichever eligible actor fired the event. A numbered Player slot is likewise
runtime party state: whoever the player brought in that position owns the bubble.

This stage keeps those two cases separate and writes app/data/<game>/bark_speakers.json.  With
--apply-fixed it also updates only barks proven to have one fixed speaker; hand attribution for all
other barks is preserved.

Usage:
  extract_bark_speakers.py <ContentPacks> <out_dir> <pack1[,pack2,...]> [--apply-fixed]
"""
import argparse
import hashlib
import json
import os
import re
from bark_attribution import apply_reviews


def rv(b, i):
    r = s = 0
    while True:
        if i >= len(b):
            raise IndexError
        x = b[i]; i += 1; r |= (x & 0x7f) << s
        if not x & 0x80:
            return r, i
        s += 7


def fields(b):
    i = 0
    while i < len(b):
        try:
            tag, i = rv(b, i); f, wt = tag >> 3, tag & 7
            if wt == 0:
                v, i = rv(b, i); yield f, wt, v
            elif wt == 1:
                yield f, wt, b[i:i + 8]; i += 8
            elif wt == 2:
                n, i = rv(b, i)
                if i + n > len(b): return
                yield f, wt, b[i:i + n]; i += n
            elif wt == 5:
                yield f, wt, b[i:i + 4]; i += 4
            else:
                return
        except IndexError:
            return


def subs(m, fn):
    return [v for f, wt, v in fields(m) if f == fn and wt == 2]


def sub(m, *path):
    for fn in path:
        m = next((v for f, wt, v in fields(m) if f == fn and wt == 2), None)
        if m is None: return None
    return m


def text(b):
    try: return b.decode("utf-8") if b is not None else None
    except (UnicodeDecodeError, AttributeError): return None


def f1(m):
    return text(sub(m, 1)) if m is not None else None


def md5key(t):
    return "bark_" + hashlib.md5(t.encode("utf-8")).hexdigest()[:16]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def parameters(call):
    """Decode the expression and preset value carried by each scene-call parameter."""
    out = []
    for p in subs(call, 2):
        inner = sub(p, 5)
        if inner is None:
            out.append({"expression": None}); continue
        names, value = [], None
        for x in subs(inner, 2):
            n = text(sub(x, 4))
            if n: names.append(n)
            for f, wt, v in fields(x):
                if f == 1 and wt == 0: value = v
        preset = next(("IsOrIsNot" for n in names if "IsOrIsNot" in n), None)
        preset = preset or next((n for n in names if n in ("FactionList", "Race")), None)
        ids = []
        def collect_ids(m, depth=0):
            if depth > 6: return
            for _, wt, v in fields(m):
                if wt != 2: continue
                s = text(v)
                if s and re.fullmatch(r"[0-9a-f]{24}", s): ids.append(s)
                collect_ids(v, depth + 1)
        collect_ids(inner)
        out.append({"expression": f1(inner), "preset": preset, "value": value,
                    "names": names, "actorIds": ids})
    return out


def action_text_and_target(action):
    ps = subs(action, 2)
    target = f1(sub(ps[0], 5)) if ps and sub(ps[0], 5) is not None else None
    strings = []
    for p in ps:
        for f, wt, v in fields(p):
            if f == 4 and wt == 2:
                s = text(v)
                if s and len(s.strip()) >= 3: strings.append(s.strip())
    return (strings[-1] if strings else None), target


def actor_condition(cond, actor_by_id):
    ps = parameters(cond)
    if not ps or ps[0].get("expression") != "Triggering Actor": return None
    op = next((p.get("value") for p in ps if p.get("preset") == "IsOrIsNot"), None)
    rhs = next((p for p in ps[1:] if p.get("expression") in
                ("Get Map Item (Actor)", "Player", "Triggering Actor")), None)
    if rhs is None: return None
    aid = (rhs.get("actorIds") or [None])[0]
    a = actor_by_id.get(aid or "", {})
    return {"is": op == 1, "expression": rhs.get("expression"), "actorId": aid,
            "actorName": a.get("name"), "sheetId": a.get("sheetId")}


def decoded_constraints(conditions, factions, actor_by_id):
    result = {"teamIs": [], "teamIsNot": [], "raceIs": [], "raceIsNot": [],
              "actors": []}
    for c in conditions:
        name, ps = f1(c), parameters(c)
        if name in ("Compare Actor Team", "Compare Actor Race") and ps and \
                ps[0].get("expression") == "Triggering Actor":
            op = next((p.get("value") for p in ps if p.get("preset") == "IsOrIsNot"), None)
            preset = "FactionList" if name == "Compare Actor Team" else "Race"
            val = next((p.get("value") for p in ps if p.get("preset") == preset), None)
            if val is None: continue
            if preset == "FactionList":
                val = factions[val] if val < len(factions) else val
                result["teamIs" if op == 1 else "teamIsNot"].append(val)
            else:
                result["raceIs" if op == 1 else "raceIsNot"].append(val)
        elif name == "Comparison (Actor)":
            a = actor_condition(c, actor_by_id)
            if a: result["actors"].append(a)
    return {k: v for k, v in result.items() if v}


def candidate_rows(config, constraints):
    if "Shadowrunners" not in constraints.get("teamIs", []): return []
    race_is, race_not = set(constraints.get("raceIs", [])), set(constraints.get("raceIsNot", []))
    out = []
    for c in config.get("candidates", []):
        if not c.get("spoken", True): continue
        race = c.get("race")
        if race_is and race not in race_is: continue
        if race in race_not: continue
        out.append({k: c[k] for k in ("characterId", "actorName", "runtimeKey") if c.get(k)})
    return out


def party_slot_candidates(config):
    """Every speaking companion who can occupy a numbered Player party slot.

    The reviewed config intentionally excludes the protagonist, Dante, spirits and drones. Unlike a
    Triggering Actor action, a Get Map Item (Player) action need not carry a Shadowrunners-team
    condition: the expression itself already means a player-controlled party position.
    """
    return [{k: c[k] for k in ("characterId", "actorName", "runtimeKey") if c.get(k)}
            for c in config.get("candidates", []) if c.get("spoken", True)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("content_packs")
    ap.add_argument("out_dir")
    ap.add_argument("packs")
    ap.add_argument("--apply-fixed", action="store_true")
    a = ap.parse_args()
    packs = a.packs.split(",")
    barks_path = os.path.join(a.out_dir, "barks.json")
    barks = json.load(open(barks_path))
    cfg_path = os.path.join(a.out_dir, "bark_party_candidates.json")
    cfg = json.load(open(cfg_path)) if os.path.exists(cfg_path) else {"candidates": []}

    # Sheets are global to the installed game; actor instances in the selected scenes reference them.
    sheets = {}
    for root, _, files in os.walk(a.content_packs):
        for fn in files:
            if not fn.endswith(".ch_sht.bytes"): continue
            d = open(os.path.join(root, fn), "rb").read()
            uid, arch, portrait, name = text(sub(d, 1)), text(sub(d, 2)), None, text(sub(d, 13))
            p = sub(d, 11)
            if p is not None: portrait = text(sub(p, 1)) or text(p)
            if uid: sheets[uid] = {"name": name, "archetype": arch, "portrait": portrait}

    occurrences = []
    for pack in packs:
        for surface in ("scenes", "maps"):
            root = os.path.join(a.content_packs, pack, "data", surface)
            if not os.path.isdir(root): continue
            for fn in sorted(os.listdir(root)):
                if not fn.endswith((".srt.bytes", ".srm.bytes")): continue
                path = os.path.join(root, fn); d = open(path, "rb").read()
                factions = [text(sub(x, 1)) or "" for x in subs(d, 52)]
                actor_by_id = {}
                for prop in subs(d, 4):
                    aid, ci = text(sub(prop, 10, 1)), sub(prop, 100)
                    if not aid: continue
                    sid = text(sub(ci, 2)) if ci is not None else None
                    sh = sheets.get(sid or "", {})
                    nm = ((text(sub(ci, 8)) if ci is not None else None) or text(sub(prop, 8))
                          or sh.get("name") or sh.get("archetype") or f1(prop))
                    actor_by_id[aid] = {"name": nm, "sheetId": sid}
                for trigger in subs(d, 1):
                    trigger_name = f1(trigger)
                    conds = [c for block in subs(trigger, 3) for c in subs(block, 1)]
                    constraints = decoded_constraints(conds, factions, actor_by_id)
                    pinned = [x for x in constraints.get("actors", [])
                              if x.get("is") and x.get("expression") == "Get Map Item (Actor)"
                              and x.get("actorName")]
                    # Some Director's Cut scenes address fixed crew through numbered Player slots.
                    # The older campaign data names the actor directly; keep the audited mapping in
                    # the game data rather than guessing every nonzero Player slot is fixed (most
                    # such slots genuinely mean whoever occupies that party position).
                    manual = next((x for x in cfg.get("fixedTriggerSpeakers", [])
                                   if x.get("scene") == fn and x.get("trigger") == trigger_name), None)
                    if manual:
                        pinned = [{"actorName": manual["speaker"], "sheetId": manual.get("sheetId")}]
                    for branch in subs(trigger, 4) + subs(trigger, 9):
                        for action in subs(branch, 1):
                            if f1(action) != "Display Text over Actor": continue
                            spoken, target = action_text_and_target(action)
                            if not spoken or target not in ("Triggering Actor", "Get Map Item (Player)"):
                                continue
                            action_params = parameters(action)
                            party_slot = (action_params[0].get("value") if target == "Get Map Item (Player)"
                                          and action_params else None)
                            classification = "fixed" if len({x["actorName"] for x in pinned}) == 1 else "dynamic"
                            row = {"key": md5key(spoken), "text": spoken, "pack": pack,
                                   "scene": fn, "trigger": trigger_name, "classification": classification,
                                   "target": target, "constraints": constraints}
                            if party_slot is not None: row["partySlot"] = party_slot
                            if classification == "fixed":
                                row["speaker"] = pinned[0]["actorName"]
                                row["sheetId"] = pinned[0].get("sheetId")
                            else:
                                row["candidates"] = (party_slot_candidates(cfg)
                                                     if target == "Get Map Item (Player)"
                                                     else candidate_rows(cfg, constraints))
                            occurrences.append(row)

    grouped = {}
    for row in occurrences:
        g = grouped.setdefault(row["key"], {"text": row["text"], "occurrences": []})
        g["occurrences"].append({k: v for k, v in row.items() if k not in ("key", "text")})
    for key, g in grouped.items():
        kinds = {o["classification"] for o in g["occurrences"]}
        speakers = {o.get("speaker") for o in g["occurrences"] if o.get("speaker")}
        g["classification"] = "fixed" if kinds == {"fixed"} and len(speakers) == 1 else "dynamic"
        if g["classification"] == "fixed":
            o = next(o for o in g["occurrences"] if o.get("speaker"))
            g["speaker"], g["sheetId"] = o["speaker"], o.get("sheetId")
        else:
            candidates = {}
            for o in g["occurrences"]:
                for c in o.get("candidates", []): candidates[c["runtimeKey"]] = c
            g["candidates"] = [candidates[k] for k in sorted(candidates)]

    review_path = os.path.join(a.out_dir, "bark_attribution_reviews.json")
    reviews = json.load(open(review_path)) if os.path.exists(review_path) else {}
    reviewed_barks, grouped = apply_reviews(barks, grouped, reviews)
    out = {"version": 1, "sourcePacks": packs, "barks": grouped,
           "stats": {"occurrences": len(occurrences),
                     "fixedOccurrences": sum(r["classification"] == "fixed" for r in occurrences),
                     "dynamicOccurrences": sum(r["classification"] == "dynamic" for r in occurrences),
                     "fixedKeys": sum(g["classification"] == "fixed" for g in grouped.values()),
                     "dynamicKeys": sum(g["classification"] == "dynamic" for g in grouped.values()),
                     "reviewedKeys": len(reviews.get("barks") or {}),
                     "unresolvedKeys": sum(g["classification"] == "unresolved" for g in grouped.values()),
                     "nonvoiceableKeys": sum(g["classification"] == "nonvoiceable" for g in grouped.values())}}
    out_path = os.path.join(a.out_dir, "bark_speakers.json")
    with open(out_path, "w") as f: json.dump(out, f, ensure_ascii=False, indent=1)

    changed = []
    if a.apply_fixed:
        # This flag applies the complete audited ownership decision as well: runtime variants,
        # unresolved evidence and unspoken source text must remain consistent in the Lab.
        barks = reviewed_barks
        for key, g in grouped.items():
            if g["classification"] != "fixed" or key not in barks: continue
            if key in (reviews.get("barks") or {}):
                continue
            if barks[key].get("speaker") == g["speaker"] and barks[key].get("sheetId") == g.get("sheetId"):
                continue
            barks[key]["speaker"] = g["speaker"]
            barks[key]["sheetId"] = g.get("sheetId")
            barks[key]["attribution"] = "trigger-condition"
            changed.append(key)
        with open(barks_path, "w") as f: json.dump(barks, f, ensure_ascii=False, indent=1)
    print(f"bark speakers: {out['stats']} -> {out_path}")
    if a.apply_fixed:
        print(f"applied {len(changed)} fixed-speaker attribution(s), "
              f"{len(reviews.get('barks') or {})} reviewed decisions")


if __name__ == "__main__":
    main()
