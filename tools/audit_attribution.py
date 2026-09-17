#!/usr/bin/env python3
"""Fail closed when extracted dialogue ownership no longer matches reviewed attribution data.

Usage: audit_attribution.py [dms|dragonfall|hk]

This checks the generated characters file, not merely the correction recipes: every node has one
owner, GM-speaker nodes are narrator-owned, every remaining unattributed node is an explicit
skip/review, and the final destination of every ordered reattribution or screen-speaker rule owns
its node. Running the rules in order matters because a broad historical correction can be refined
by a later rule.
"""
import json
import os
import sys

import line_moves


GAME = sys.argv[1] if len(sys.argv) > 1 else "hk"
if GAME not in ("dms", "dragonfall", "hk"):
    sys.exit(f"ERROR: unknown game {GAME!r}")

HERE = os.path.dirname(__file__)
ROOT = os.path.join(HERE, "..")


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def classified_unattributed(rule, node, dynamic_keys=None, convo=None):
    if not rule:
        return False
    target = (rule.get("nodes") or {}).get(str(node))
    return bool(rule.get("skip") or rule.get("review") or target in ("skip", "review")
                or (isinstance(target, dict) and target.get("dynamic"))
                or (convo, node) in (dynamic_keys or set()))


def main():
    data_dir = os.path.join(ROOT, "app", "data", GAME)
    chars = load(os.path.join(data_dir, "characters.json"))
    if not chars:
        sys.exit(f"ERROR: missing {data_dir}/characters.json")
    # The generated merge map is the live canonical identity graph. It includes both source-file
    # merge rules and merges performed through the Voice Lab.
    merges = load(os.path.join(data_dir, "merges.json"), {}) or {}
    rules = (load(os.path.join(HERE, "reattributions.json"), {}) or {}).get(GAME) or []
    screen = load(os.path.join(HERE, f"screen_splits_{GAME}.json"), {}) or {}
    screen_hand = load(os.path.join(HERE, f"screen_speakers_{GAME}.json"), {}) or {}
    suffix = "" if GAME == "dms" else f"_{GAME}"
    hand = load(os.path.join(HERE, f"unattributed_hand_attribution{suffix}.json"), {}) or {}
    dialogue_speakers = load(os.path.join(data_dir, "dialogue_speakers.json"), {}) or {}
    dynamic_keys = set()
    for key, row in (dialogue_speakers.get("lines") or {}).items():
        try:
            convo, node = key.rsplit("_", 1)
            dynamic_keys.add((convo, int(node)))
        except (ValueError, TypeError):
            pass

    owners = {}
    character_y6 = []
    source_mismatches = []
    buckets = [(c["id"], c.get("lines") or []) for c in chars.get("characters") or []]
    buckets += [("narrator", (chars.get("narrator") or {}).get("lines") or []),
                ("unattributed", (chars.get("unattributed") or {}).get("lines") or [])]
    for owner, lines in buckets:
        for line in lines:
            key = (line.get("c"), line.get("n"))
            if line.get("runtimeActorId"):
                key += (line["runtimeActorId"],)
            owners.setdefault(key, []).append(owner)
            source = line.get('sourceSpeaker') or {}
            expected_source = source.get('characterId')
            if expected_source and line_moves.resolve_merge_target(expected_source, merges) != owner:
                source_mismatches.append((key, expected_source, owner, source.get('name')))
            # HK's DTO enum was verified against its shipped data during the attribution audit.
            # Older games have existing y=6 routing that has not been migrated and must not be
            # silently reinterpreted by an HK-specific safety change.
            if GAME == "hk" and owner not in ("narrator", "unattributed") and line.get("y") == 6:
                character_y6.append((owner, key))

    errors = []
    errors.extend(f"game speaker {label!r} at {key} expected {expected}, found {owner}"
                  for key, expected, owner, label in source_mismatches)
    duplicate = [(key, found) for key, found in owners.items() if len(found) != 1]
    if duplicate:
        errors.extend(f"duplicate node {key}: {found}" for key, found in duplicate)
    if character_y6:
        errors.extend(f"GM-speaker node {key} remains under {owner}" for owner, key in character_y6)

    unclassified = []
    for line in (chars.get("unattributed") or {}).get("lines") or []:
        rule = (hand.get("convos") or {}).get(line.get("c"))
        if not classified_unattributed(rule, line.get("n"), dynamic_keys, line.get("c")):
            unclassified.append((line.get("c"), line.get("n"), line.get("cn")))
    errors.extend(f"unclassified unattributed node {key[:2]} ({key[2]})" for key in unclassified)

    # Later rules deliberately refine some older broad corrections. Model their final destination
    # in rule order, then inspect the generated file once rather than demanding every intermediate
    # owner still exist.
    expected = {}
    # A clean rebuild applies extraction corrections before screen splitting, but historical screen
    # plans can contain the intermediate owner that a later reattribution refined. Screen intent is
    # therefore loaded first and ordered reattributions get the final word.
    for rule in screen.get("moves") or []:
        for node in rule.get("nodes") or []:
            expected[(rule["convo"], node)] = rule["to"]
    for rule in rules:
        try:
            target = line_moves.resolve_merge_target(rule["to"], merges)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        for node in rule.get("nodes") or []:
            expected[(rule["convo"], node)] = target

    scoped = {(convo, node)
              for convos in (screen_hand.get("scoped_containers") or {}).values()
              for convo, nodes in convos.items() for node in nodes}
    # Scoped screen corrections were reviewed after the legacy reattribution set and deliberately
    # refine broad conversation-owner rules (notably Pirate -> Qiu). Reapply only this exact,
    # explicit subset; older generic screen moves remain subject to later reattribution refinements.
    for rule in screen.get("moves") or []:
        for node in rule.get("nodes") or []:
            if (rule["convo"], node) in scoped:
                expected[(rule["convo"], node)] = rule["to"]

    # Scoped containers are an explicit reviewed list used precisely for records that were hidden
    # under a named character or the generic Talker placeholder. Every listed node must survive
    # plan generation as either a move or a same-owner spoken cleanup, and none may be unresolved.
    planned_screen = {(m["convo"], n) for m in screen.get("moves") or []
                      for n in m.get("nodes") or []}
    for key in screen.get("spoken") or {}:
        convo, node = key.rsplit("_", 1)
        planned_screen.add((convo, int(node)))
    missing_scoped = sorted(scoped - planned_screen)
    errors.extend(f"scoped screen node {key} missing from generated plan"
                  for key in missing_scoped)
    unresolved_scoped = sorted(
        key for item in screen.get("unknown") or []
        for key in [(item.get("key") or "").rsplit("_", 1)]
        if len(key) == 2 and key[1].isdigit() and (key[0], int(key[1])) in scoped)
    errors.extend(f"scoped screen node {key[0]}_{key[1]} remains unresolved"
                  for key in unresolved_scoped)
    wrong_rules = []
    identities = load(os.path.join(HERE, f"identity_splits_{GAME}.json"), {}) or {}
    for profile in identities.get("profiles", []):
        for source in profile.get("nodeKeys", []):
            base, _, actor = source.partition("@")
            convo, node = base.rsplit("_", 1)
            key = (convo, int(node))
            if actor:
                expected.pop(key, None)
                key += (actor,)
            expected[key] = profile["id"]
    for key, target in expected.items():
        found = owners.get(key) or []
        if found != [target]:
            wrong_rules.append((key, target, found))
    errors.extend(f"reviewed node {key} expected {target}, found {found}"
                  for key, target, found in wrong_rules)

    if errors:
        for error in errors[:100]:
            print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(f"FAILED attribution audit: {len(errors)} error(s)")
    gm_summary = ", 0 character-owned GM-speaker nodes" if GAME == "hk" else ""
    print(f"{GAME}: attribution audit passed — {len(owners)} uniquely owned nodes, "
          f"{len(expected)} reviewed attribution/screen corrections, "
          f"{len((chars.get('unattributed') or {}).get('lines') or [])} explicit skips/reviews"
          f"{gm_summary}")


if __name__ == "__main__":
    main()
