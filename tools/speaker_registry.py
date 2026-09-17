"""Resolve conversation-node speaker records from ``speakers.cvsl.bytes``.

Hong Kong uses node field 15 (speaker_override_id) whenever neither an explicit scene reference
nor a source tag is present. Field 14 is an embedded ConversationSpeaker message, NOT a boolean.
The game prefers the registry ID over that embedded record. Verified against Hong Kong's
ConversationManager.ShowNodeText and ShadowrunDTO.ConversationNode on 2026-09-07.

The registry is conservative: a speaker record is used only when its normalized display name or
portrait identifies exactly one already-indexed scene actor.  Device/document records that have no
corresponding actor therefore continue through the extractor's existing fallback chain.
"""
import glob
import os


def load_speaker_registry(content_packs, packs, fields, decode_string):
    """Return ``speaker_uid -> {name, portrait, note, pack}`` for the requested packs."""
    result = {}
    for pack in packs:
        pattern = os.path.join(content_packs, pack, "data/misc/speakers.cvsl.bytes")
        for path in glob.glob(pattern):
            with open(path, "rb") as handle:
                data = handle.read()
            for field_no, wire_type, entry in fields(data):
                if field_no != 1 or wire_type != 2:
                    continue
                strings = {f: decode_string(v) for f, wt, v in fields(entry) if wt == 2}
                uid = strings.get(10)
                if uid:
                    result[uid] = {
                        "name": strings.get(2),
                        "portrait": strings.get(3),
                        "note": strings.get(1),
                        "pack": pack,
                    }
    return result


def decode_speaker(message, fields, decode_string):
    values = {f: decode_string(v) for f, wt, v in fields(message) if wt == 2}
    return {"name": values.get(2), "portrait": values.get(3), "note": values.get(1), "id": values.get(10)}


def decode_node_source(node, fields, decode_string):
    """Decode DTO fields 12–15, retaining the presence of an empty scene IDRef."""
    ref = tag = embedded = uid = None
    for number, wire, value in fields(node):
        if wire != 2:
            continue
        if number == 12:
            ref = next((decode_string(v) for f, w, v in fields(value) if f == 1 and w == 2), '')
        elif number == 13:
            tag = decode_string(value)
        elif number == 14:
            embedded = decode_speaker(value, fields, decode_string)
        elif number == 15:
            uid = decode_string(value)
    return ref, tag, embedded, uid


def resolve_registry_actor(speaker_uid, registry, actors, normalize):
    return resolve_speaker_actor(registry.get(speaker_uid), actors, normalize)


def resolve_speaker_actor(speaker, actors, normalize):
    """Resolve a displayed identity without assuming that reused art proves two people identical."""
    if not speaker:
        return None

    wanted_name = normalize(speaker.get("name"))
    if wanted_name:
        matches = [aid for aid, actor in actors.items()
                   if normalize(actor.get("name")) == wanted_name]
        # Scene files commonly contain several physical instances of the same character.  They
        # all collapse to the same output bucket, so choosing the first exact-name instance is
        # deterministic and does not weaken identity.
        if matches:
            return matches[0]

    wanted_portrait = normalize(speaker.get("portrait"))
    if wanted_portrait:
        matches = [aid for aid, actor in actors.items()
                   if normalize(actor.get("portrait")) == wanted_portrait]
        identities = {normalize(actors[aid].get("name")) for aid in matches}
        if matches and len(identities) == 1:
            return matches[0]
    return None


def resolve_node_actor(src_ref, src_tag, override_speaker, speaker_uid, actors, tag_lookup,
                       registry, normalize):
    """Mirror the runtime's scene reference -> tag -> registry ID -> embedded speaker order.

    A present but unresolved scene reference/tag still shadows registry metadata, as in the game.
    ``override_speaker`` is a decoded embedded record or None, never an enable flag.
    """
    if src_ref is not None:
        return (src_ref, "source-ref") if src_ref in actors else (None, "unresolved-source-ref")
    if src_tag:
        aid = tag_lookup(src_tag)
        return (aid, "source-tag") if aid else (None, "unresolved-source-tag")
    if speaker_uid:
        return resolve_registry_actor(speaker_uid, registry, actors, normalize), "speaker-registry"
    if override_speaker:
        return resolve_speaker_actor(override_speaker, actors, normalize), "embedded-speaker"
    return None, None
