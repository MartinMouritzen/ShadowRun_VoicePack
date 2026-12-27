"""Runtime routes for variants that follow the SPEAKER's gender rather than the player's.

`$(s.he)` describes whoever is talking ("She slowly nods."), `$(l.he)` whoever is spoken to. Both
produce "<key>#m" / "<key>#f" recordings, and without a route the plugin picks by the player. A route
row in the index tells it to ask the game for `$(s.he)` instead. Hong Kong writes its own routes into
variants.json; the older extractions do not, so they are derived here from the authored text.
"""
import re

SPEAKER = re.compile(r"\$\+*\(s\.(?:he|him|his|hisher|man|guy|sir|honorific|freund)\)", re.I)
LISTENER = re.compile(r"\$\+*\(l\.(?!name\)|firstname\))[a-z_]+\)", re.I)


def with_speaker_routes(document, characters):
    """The declared routes plus one per node whose only varying words describe the speaker."""
    routes = dict(document.get("routes") or {})
    families = {}
    for segment, entry in (document.get("segments") or {}).items():
        families.setdefault(segment.split("~")[0], set()).update(entry.get("v") or {})
    for character in characters:
        for line in character.get("lines") or []:
            key = f"{line['c']}_{line['n']}"
            if line.get("runtimeActorId"):
                key += "@" + line["runtimeActorId"]
            if key in routes or key not in families or not SPEAKER.search(line.get("t") or ""):
                continue
            if LISTENER.search(line["t"]) or families[key] != {"m", "f"}:
                raise ValueError("Speaker and player variables share one line, declare its routes: " + key)
            routes[key] = {"f": {"$(s.he)": "she"}, "m": {"$(s.he)": "he"}}
    return routes


def index_rows(routes):
    """`#variant` rows: comments to older plugins, predicates to current ones."""
    for key, variants in sorted(routes.items()):
        for variant, predicates in sorted(variants.items()):
            fields = ["#variant", key, variant]
            for probe, value in predicates.items():
                fields.extend([probe, str(value)])
            if any(c in field for field in fields for c in "\t\r\n"):
                raise ValueError("Invalid variable route field")
            yield "\t".join(fields)
