"""Source identity shared by the standalone main pack and optional narrator projection."""
import hashlib
from pathlib import Path


SOURCE_FILES = (
    "characters.json", "line_segments.json", "text_edits.json", "directed.json",
    "directed_prefix.json", "spoken_overrides.json", "variants.json", "inspect.json",
    "barks.json", "bark_speakers.json", "bark_segments_hand.json", "merges.json",
    "seg_overrides.json", "picks.json",
)


def source_snapshot(data):
    root = Path(data)
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            if (root / name).is_file() else None for name in SOURCE_FILES}
