"""Reviewed floating-text ownership shared by extraction and standalone pack builds."""
import copy
import hashlib


def apply_reviews(barks, speakers, reviews):
    """Overlay audited decisions; reject reviews whose source text has changed."""
    barks, speakers = copy.deepcopy(barks), copy.deepcopy(speakers)
    for key, review in (reviews.get("barks") or {}).items():
        text = review.get("text", "")
        if key != "bark_" + hashlib.md5(text.encode()).hexdigest()[:16] or \
                key not in barks or barks[key].get("text") != text:
            raise ValueError(f"Stale bark attribution review: {key}")
        kind = review.get("classification")
        if kind not in ("fixed", "dynamic", "unresolved", "nonvoiceable"):
            raise ValueError(f"Invalid bark attribution classification: {key}")
        if kind == "dynamic" and not review.get("candidates"):
            raise ValueError(f"No explicit runtime candidates: {key}")
        info = copy.deepcopy(review)
        info["occurrences"] = copy.deepcopy(review.get("sources") or [])
        speakers[key] = info
        bark = barks[key]
        bark.update(attribution="manual-bark-review", attributionReason=review["reason"],
                    attributionStatus=kind,
                    scenes=list(dict.fromkeys(s["scene"].split(".")[0]
                                for s in review.get("sources", []) if s.get("scene"))))
        if kind == "fixed":
            bark["speaker"] = review["speaker"]
            bark["characterId"] = review.get("characterId")
            for field in ("gender", "genderEvidence"):
                if review.get(field):
                    bark[field] = review[field]
        elif kind == "dynamic":
            bark["speaker"] = "Runtime speaker"
            bark.pop("characterId", None)
        elif kind == "nonvoiceable":
            # An exclusion is source metadata, not a member of the cast. Keep any
            # historical ownership evidence in the review instead of inventing a speaker.
            bark["speaker"] = None
            bark.pop("characterId", None)
        elif review.get("speaker"):
            bark["speaker"] = review["speaker"]
        bark["nonvoiceable"] = kind == "nonvoiceable"
    return barks, speakers


def bark_key_issue(key, barks, speakers):
    """Do not pack generic runtime takes, obsolete candidates or unreviewed source text."""
    stem = key.split("~", 1)[0].split("#", 1)[0]
    base, _, runtime = stem.partition("@")
    bark, info = barks.get(base, {}), speakers.get(base, {})
    if bark.get("nonvoiceable") or info.get("classification") == "nonvoiceable":
        return "Excluded source text: " + (info.get("reason") or bark.get("attributionReason") or "not voiceable")
    if info.get("classification") == "unresolved":
        return "Speaker attribution remains unresolved"
    if info.get("classification") == "dynamic":
        if not runtime:
            return "Runtime speaker requires an explicit actor-qualified take"
        if runtime not in {c.get("runtimeKey") for c in info.get("candidates", [])}:
            return "Runtime speaker is not an eligible candidate"
    elif runtime and info:
        return "Fixed speaker does not use an actor-qualified take"
    return None
