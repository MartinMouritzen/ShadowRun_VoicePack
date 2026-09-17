"""Conservative scene scoping for actorless Shadowrun conversation triggers."""
import os
import re


def scene_key(value):
    name = os.path.basename(value or "").split(".", 1)[0]
    return re.sub(r"[^a-z0-9]", "", name.lower())


def conversation_scene_key(conversation_name):
    # Editor convention: <scene-file-stem>-<conversation-label>. A hyphenless name carries no
    # reliable scene evidence and must not borrow an actor from an arbitrary map.
    value = conversation_name or ""
    return scene_key(value.split("-", 1)[0]) if "-" in value else ""


def resolve_scoped_trigger(conversation_name, candidates):
    """Return ``(actor_id, reason)`` from ``[(scene, actor_id), ...]``.

    Only an exact normalised scene-stem match is accepted. Returning no actor is safe: the caller
    quarantines actorless nodes as unattributed. Guessing from a trigger in another chapter is not.
    """
    wanted = conversation_scene_key(conversation_name)
    if not wanted:
        return None, "conversation name has no scene prefix"
    hits = [(scene, actor) for scene, actor in candidates if scene_key(scene) == wanted]
    actors = sorted({actor for _, actor in hits})
    if len(actors) == 1:
        return actors[0], "scene-matched trigger"
    if len(actors) > 1:
        return None, "multiple actors are bound in the matching scene"
    if candidates:
        return None, "only cross-scene trigger bindings exist"
    return None, "no trigger binding exists"
