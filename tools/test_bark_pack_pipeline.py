"""Exercise reviewed keeper selection through the real encoder and runtime index writer."""
import contextlib
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bark_attribution import apply_reviews

with patch.object(sys, "argv", ["build_voicepack.py", "hk"]):
    import build_voicepack as pack


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required for the encoding integration")
class BarkPackPipelineTests(unittest.TestCase):
    def test_only_eligible_selected_variants_reach_the_runtime_index(self):
        source = Path(__file__).resolve().parents[1] / "app/data/hk"
        reviews = json.loads((source / "bark_attribution_reviews.json").read_text())
        keys = ["bark_bd452c22d5791272", "bark_6d63da263de6d791", "bark_b5fd8b32d5540927", "bark_7e85a094aa581ea8"]
        reviews["barks"] = {k: reviews["barks"][k] for k in keys}
        raw = {k: {"text": r["text"], "speaker": "Unknown"} for k, r in reviews["barks"].items()}
        barks, speakers = apply_reviews(raw, {}, reviews)
        qi, bad, status, effect = keys
        valid = [qi + "@gaichu", qi + "@gobbet", bad + "@gobbet", bad + "@tsangguard", status]
        invalid = [qi, qi + "@duncan", bad, effect]
        real_run = subprocess.run

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data, audio, out = root / "data", root / "audio", root / "pack"
            data.mkdir(); audio.mkdir(); (out / "clips").mkdir(parents=True)
            real_run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                      "sine=frequency=440:duration=0.2", str(audio / "selected.mp3")], check=True)
            shutil.copy2(audio / "selected.mp3", audio / "unselected.mp3")
            takes = {k: {"selected": "selected.mp3", "takes": [
                {"file": "selected.mp3", "voiceId": "fixture"},
                {"file": "unselected.mp3", "voiceId": "fixture"}]} for k in valid + invalid}
            for name, value in {
                "characters.json": {"characters": []}, "takes.json": {"_barks": takes},
                "barks.json": barks, "bark_speakers.json": {"barks": speakers},
            }.items():
                (data / name).write_text(json.dumps(value))

            def run(args, **kwargs):
                # This fixture has no dialogue. Do not audit or mutate the user's unrelated cast.
                if len(args) > 1 and str(args[1]).endswith("audit_attribution.py"):
                    return subprocess.CompletedProcess(args, 0, stdout="Fixture has no dialogue", stderr="")
                return real_run(args, **kwargs)

            with patch.multiple(pack, GAME="hk", DATA=str(data), AUDIO=str(audio),
                                OUT=str(out), CLIPS=str(out / "clips")), \
                    patch.object(pack.subprocess, "run", run), contextlib.redirect_stdout(io.StringIO()):
                pack.main()
            manifest = json.loads((out / "voicepack.json").read_text())["lines"]
            self.assertEqual(set(valid), set(manifest))
            selected_clip = "clips/" + hashlib.sha1(b"selected.mp3").hexdigest()[:16] + ".ogg"
            self.assertTrue((out / selected_clip).is_file())
            for key in valid:
                self.assertEqual([selected_clip], manifest[key])
            index = {line.split("\t")[0]: line.split("\t")[1:]
                     for line in (out / "voicepack.index").read_text().splitlines()
                     if line and not line.startswith("#")}
            # Same normalization as RuntimeActorKey for these source actor names.
            for base, actor in [(qi, "Gaichu"), (qi, "Gobbet"), (bad, "Tsang Guard")]:
                runtime = "".join(c for c in actor.lower() if c.isalnum())
                self.assertEqual([selected_clip], index[base + "@" + runtime])
            self.assertNotIn(qi, index)
            self.assertNotIn(bad, index)


if __name__ == "__main__":
    unittest.main()
