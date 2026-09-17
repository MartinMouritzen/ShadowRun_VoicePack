#!/usr/bin/env python3
"""Materialize Voice Lab node/context data from Shadowrun conversation graph links.

Usage:
  build_dialogue_context.py <ContentPacks_dir> <data_dir> <pack1[,pack2,...]>

The game stores one or more outgoing ConversationLink records in node field 5. Within each link,
field 1 is the optional player response and field 4 is the destination node index. The link's
field-7 id is its own identity, not its destination (an easy but silent mistake to make when
reverse-engineering the wire format). ``characters.json`` is the authority for the reviewed
speaker owner; the raw graph is used only for text and topology.
"""
import argparse
import glob
import hashlib
import json
import os
import re

GM_TYPES = {4, 6}
INPUT_TYPES = {7, 8}
NO_NODE = (1 << 64) - 1


def read_varint(blob, offset):
    result = shift = 0
    while True:
        byte = blob[offset]
        offset += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, offset
        shift += 7


def fields(blob):
    offset = 0
    while offset < len(blob):
        try:
            tag, offset = read_varint(blob, offset)
        except IndexError:
            return
        field, wire = tag >> 3, tag & 7
        if wire == 0:
            try:
                value, offset = read_varint(blob, offset)
            except IndexError:
                return
        elif wire == 1:
            value, offset = blob[offset:offset + 8], offset + 8
        elif wire == 2:
            try:
                length, offset = read_varint(blob, offset)
            except IndexError:
                return
            if offset + length > len(blob):
                return
            value, offset = blob[offset:offset + length], offset + length
        elif wire == 5:
            value, offset = blob[offset:offset + 4], offset + 4
        else:
            return
        yield field, wire, value


def sub(message, *path):
    current = message
    for wanted in path:
        current = next((value for field, wire, value in fields(current)
                        if field == wanted and wire == 2), None)
        if current is None:
            return None
    return current


def subs(message, wanted):
    return [value for field, wire, value in fields(message)
            if field == wanted and wire == 2]


def string(value):
    if value is None:
        return None
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError:
        return None


def varint(message, wanted, default=None):
    return next((value for field, wire, value in fields(message)
                 if field == wanted and wire == 0), default)


def node_uid(message):
    return string(sub(message, 1, 1)) or string(sub(message, 1))


def edge_links(message):
    result = []
    for edge in subs(message, 5):
        destination = varint(edge, 4, NO_NODE)
        choice = string(sub(edge, 1))
        choice = choice.strip() if choice else None
        if destination != NO_NODE:
            result.append((destination, choice))
    return result


def load_owners(data_dir):
    with open(os.path.join(data_dir, "characters.json"), encoding="utf-8") as handle:
        doc = json.load(handle)
    owners = {}
    cast = list(doc.get("characters") or [])
    for special, fallback in (("narrator", "Narrator"), ("unattributed", "Attribution Review")):
        if isinstance(doc.get(special), dict):
            cast.append({**doc[special], "id": special,
                         "name": doc[special].get("name") or fallback})
    for character in cast:
        for line in character.get("lines") or []:
            key = f"{line['c']}_{line['n']}"
            if key in owners and owners[key][0] != character["id"]:
                raise ValueError(f"dialogue key {key} has multiple reviewed owners")
            owners[key] = (character["id"], character.get("name") or character["id"],
                           line.get("y"))
    # A party-slot line has several reviewed owners, selected only when the scene runs. Context is
    # still useful before then, but labelling it "Attribution Review" implies the mapping is
    # unknown. It is known to be the runtime party member; qualified takes carry the actual names.
    dynamic_path = os.path.join(data_dir, "dialogue_speakers.json")
    if os.path.exists(dynamic_path):
        with open(dynamic_path, encoding="utf-8") as handle:
            dynamic = (json.load(handle).get("lines") or {})
        for key in dynamic:
            owners[key] = ("runtime-party", "Runtime party member", owners.get(key, (None, None, 1))[2])
    return owners


def build(content_packs, data_dir, packs):
    owners = load_owners(data_dir)
    raw_nodes = []
    refs = {}
    for pack in packs:
        pattern = os.path.join(content_packs, pack, "data", "convos", "*.convo.bytes")
        for path in sorted(glob.glob(pattern)):
            with open(path, "rb") as handle:
                blob = handle.read()
            convo = string(sub(blob, 1, 1)) or os.path.basename(path).split(".")[0]
            for message in subs(blob, 3):
                index = varint(message, 2)
                uid = node_uid(message)
                text = next((string(value) for field, wire, value in fields(message)
                             if field == 4 and wire == 2), None)
                if index is None or not uid:
                    continue
                key = f"{convo}_{index}"
                row = {"key": key, "convo": convo, "uid": uid, "index": index,
                       "type": varint(message, 6, 1), "text": text or "",
                       "edges": edge_links(message)}
                raw_nodes.append(row)
                refs[(convo, index)] = key

    nodes = {}
    graph = {}
    hidden = set()
    for row in raw_nodes:
        key, node_type = row["key"], row["type"]
        owner_id, owner_name, reviewed_type = owners.get(
            key, ("narrator" if node_type in GM_TYPES else "unattributed",
                  "Narrator" if node_type in GM_TYPES else "Attribution Review", node_type))
        if node_type in INPUT_TYPES or reviewed_type in INPUT_TYPES:
            owner_id, owner_name = "player", "Player"
        if row["text"].strip():
            nodes[key] = {"t": row["text"], "who": owner_id, "nm": owner_name,
                          "c": row["convo"], "n": row["index"], "y": node_type}
        else:
            hidden.add(key)
        for edge_index, (destination, choice) in enumerate(row["edges"]):
            target = refs.get((row["convo"], destination))
            if not target or target == key:
                continue
            source = key
            if choice:
                digest = hashlib.sha1(
                    f"{key}\0{edge_index}\0{choice}\0{target}".encode("utf-8")
                ).hexdigest()[:16]
                source = f"choice_{digest}"
                nodes[source] = {"t": choice, "who": "player", "nm": "Player",
                                 "c": row["convo"], "n": row["index"], "y": 7}
                graph.setdefault(key, []).append(source)
            graph.setdefault(source, []).append(target)

    # Empty control nodes carry conditions/actions but no words. Collapse them so Voice Lab shows
    # the actual preceding spoken line or player choice instead of an empty context row.
    outgoing = {}
    for key in nodes:
        found, queue, seen = [], list(graph.get(key, [])), set()
        while queue:
            target = queue.pop(0)
            if target in seen:
                continue
            seen.add(target)
            if target in hidden:
                queue.extend(graph.get(target, []))
            elif target in nodes and target != key:
                found.append(target)
        if found:
            outgoing[key] = list(dict.fromkeys(found))

    incoming = {}
    for source, targets in outgoing.items():
        for target in targets:
            incoming.setdefault(target, []).append(source)

    context = {}
    for key in nodes:
        prev, nxt = incoming.get(key, []), outgoing.get(key, [])
        if prev or nxt:
            context[key] = {"prev": prev, "next": nxt}
    return nodes, context


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("content_packs")
    parser.add_argument("data_dir")
    parser.add_argument("packs")
    args = parser.parse_args()
    nodes, context = build(args.content_packs, args.data_dir, args.packs.split(","))
    os.makedirs(args.data_dir, exist_ok=True)
    for name, value in (("nodes.json", nodes), ("context.json", context)):
        path = os.path.join(args.data_dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=1, sort_keys=True)
        print(f"wrote {path}: {len(value)} records")
    linked = sum(bool(row.get("prev") or row.get("next")) for row in context.values())
    print(f"linked context records: {linked}; reviewed speaker owners visible: "
          f"{sum(n['who'] not in ('narrator', 'player', 'unattributed') for n in nodes.values())}")


if __name__ == "__main__":
    main()
