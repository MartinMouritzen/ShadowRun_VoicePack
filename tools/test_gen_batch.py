"""Paid batch preflight: character scope must include barks and usable selected takes."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class LockedCoverageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = self.root = Path(self.tmp.name)
        tools = Path(__file__).resolve().parent
        (root / "games/shadowrun/tools").mkdir(parents=True)
        (root / "lab").mkdir()
        self.driver = root / "games/shadowrun/tools/gen_batch.py"
        shutil.copy(tools / "gen_batch.py", self.driver)
        for name in ("spoken.py", "attribution_guard.py", "bark_casting.py"):
            shutil.copy(tools.parents[2] / "lab" / name, root / "lab" / name)
        (root / "lab/magnific_voices.json").write_text(json.dumps({"voices": [
            {"voice_id": "mag_1"}, {"voice_id": "mag_2", "legacy": True}]}))
        self.data = root / "games/fixture/data"
        self.audio = root / "games/fixture/audio"
        self.data.mkdir(parents=True); self.audio.mkdir()
        (self.data.parent / "game.json").write_text(json.dumps({"textFormat": "gm-tags", "lineKeyPad": 0}))
        self.put("characters", {"characters": [
            {"id": "name_gaichu", "name": "Gaichû", "lines": [
                {"c": "abc", "n": 1, "t": "Ready."},
                {"c": "abc", "n": 2, "t": "A $(metatype)."}]},
            {"id": "name_gobbet", "name": "Gobbet", "lines": []},
            {"id": "retired", "name": "Retired", "lines": [{"c": "old", "n": 1, "t": "Hello."}]}],
            "narrator": {"lines": []}})
        self.put("voice_locks", {"locked": ["name_gaichu", "narrator", "bark:Tutorial", "retired"]})
        self.put("picks", {cid: {"voiceId": "mag_2" if cid == "retired" else "mag_1", "voiceName": cid}
                           for cid in ["name_gaichu", "name_gobbet", "narrator", "bark:Tutorial", "retired"]})
        self.put("barks", {
            "bark_fixed": {"speaker": "Gaichu", "text": "Ready for battle."},
            "bark_qi": {"speaker": "Runtime speaker", "text": "Qi."},
            "bark_tutorial": {"speaker": "Tutorial", "text": "Qi Point Found"},
            "bark_blocked": {"speaker": "Gaichu", "text": "Unresolved."}})
        self.put("bark_speakers", {"barks": {
            "bark_qi": {"classification": "dynamic", "candidates": [
                {"characterId": "name_gaichu", "actorName": "Gaichu", "runtimeKey": "gaichu"},
                {"characterId": "name_gobbet", "actorName": "Gobbet", "runtimeKey": "gobbet"}]},
            "bark_blocked": {"classification": "unresolved"}}})
        self.put("variants", {"segments": {"abc_2": {"v": {"elf": "An elf.", "ork": "An ork."}}}})
        self.put("text_edits", {"bark_qi": "Base edit.", "bark_qi@gaichu": "Qualified edit."})
        self.put("directed_prefix", {"name_gaichu": "[quiet] "})
        self.put("inspect", {"insp_1": {"spoken": "A box."}})
        self.put("tutorials", {"tut_1": {"text": "Spend Karma to improve your skills."}})

    def put(self, name, doc):
        (self.data / (name + ".json")).write_text(json.dumps(doc))

    def audit(self, *args):
        report = self.root / "report.json"
        subprocess.run([sys.executable, str(self.driver), "fixture", *args, "--dry-run",
                        "--report-json", str(report)], check=True, capture_output=True, text=True)
        return json.loads(report.read_text())

    def test_locked_cast_covers_every_surface_and_only_explicit_variants(self):
        report = self.audit("--locked")
        jobs = {j["lineKey"]: j for j in report["jobs"]}
        self.assertEqual(set(jobs), {"abc_1", "abc_2#elf", "abc_2#ork", "bark_fixed",
                                     "bark_qi@gaichu", "bark_tutorial", "insp_1", "tut_1"})
        self.assertEqual("[quiet] Qualified edit.", jobs["bark_qi@gaichu"]["text"])
        self.assertEqual("bark:Tutorial", jobs["bark_tutorial"]["voiceName"])
        self.assertEqual("bark:Tutorial", jobs["tut_1"]["voiceName"])
        self.assertEqual("narrator", jobs["tut_1"]["charId"])
        self.assertEqual(["bark_blocked", "old_1"], [j["lineKey"] for j in report["blocked"]])

    def test_named_character_batch_includes_fixed_and_dynamic_barks(self):
        jobs = {j["lineKey"] for j in self.audit("name_gaichu")["jobs"]}
        self.assertIn("bark_fixed", jobs)
        self.assertIn("bark_qi@gaichu", jobs)
        self.assertNotIn("bark_tutorial", jobs)

    def test_barks_ignore_old_voice_overrides_and_dialogue_audition_voice(self):
        self.put("bark_picks", {"Gaichu": {"voiceId": "mag_2"}})
        self.put("bark_overrides", {"bark_fixed": {"voiceId": "mag_2"},
                                    "bark_qi@gaichu": {"voiceId": "mag_2"}})
        self.put("seg_overrides", {"bark_fixed": {"voiceId": "mag_2"}})
        jobs = {j["lineKey"]: j for j in self.audit("name_gaichu", "--voice", "mag_3")["jobs"]}
        self.assertEqual("mag_1", jobs["bark_fixed"]["voiceId"])
        self.assertEqual("mag_1", jobs["bark_qi@gaichu"]["voiceId"])
        self.assertEqual("mag_3", jobs["abc_1"]["voiceId"])

    def test_runtime_actor_without_dialogue_uses_its_locked_bark_profile(self):
        self.put("picks", {"bark:Security Mage": {"voiceId": "mag_1", "voiceName": "Mage voice"}})
        self.put("voice_locks", {"locked": ["bark:Security Mage"]})
        self.put("barks", {"bark_qi": {"speaker": "Runtime speaker", "text": "Alert!"}})
        self.put("bark_speakers", {"barks": {"bark_qi": {"classification": "dynamic", "candidates": [
            {"characterId": "name_securitymage", "actorName": "Security Mage", "runtimeKey": "securitymage"}]}}})
        jobs = self.audit("--locked")["jobs"]
        self.assertEqual(["bark_qi@securitymage"], [j["lineKey"] for j in jobs])
        self.assertEqual("Mage voice", jobs[0]["voiceName"])

    def test_keep_existing_audio_promote_unselected_and_regenerate_missing_file(self):
        self.audio.joinpath("ready.mp3").write_bytes(b"fixture")
        self.audio.joinpath("old.mp3").write_bytes(b"fixture")
        self.put("takes", {
            "name_gaichu": {"abc_1": {"selected": "missing.mp3", "takes": [
                {"file": "missing.mp3", "voiceId": "mag_1"}]}},
            "_barks": {"bark_fixed": {"selected": None, "takes": [
                {"file": "ready.mp3", "voiceId": "mag_1",
                 "textHash": hashlib.sha1(b"[quiet] Ready for battle.").hexdigest()[:10]}]}},
            "retired": {"old_1": {"selected": "old.mp3", "takes": [
                {"file": "old.mp3", "voiceId": "mag_2"}]}}})
        report = self.audit("--locked")
        self.assertEqual(["bark_blocked"], [j["lineKey"] for j in report["blocked"]])
        self.assertEqual(["bark_fixed"], [p["lineKey"] for p in report["promotions"]])
        self.assertIn("abc_1", [j["lineKey"] for j in report["jobs"]])


if __name__ == "__main__":
    unittest.main()
