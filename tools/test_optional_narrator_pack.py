"""Verify isolated keeper selection through optional runtime bindings and ZIP packaging."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_optional_narrator as addon


class OptionalNarratorPackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.profile = self.repo / "games/srr-hk-tyranny-narrator"
        self.data = self.profile / "data"
        self.audio = self.profile / "audio"
        self.source = self.repo / "games/shadowrun/app/data/hk"
        self.base = self.repo / "games/shadowrun/voicepack/hk"
        for directory in (self.data, self.audio, self.source, self.base / "clips"):
            directory.mkdir(parents=True)
        self.write(self.profile / "game.json", {"lineKeyPad": 0, "textFormat": "gm-tags"})
        self.write(self.source / "characters.json", {"characters": [{"id": "npc", "lines": []}]})
        self.write(self.source / "picks.json", {"narrator": {"voiceId": "default-voice"}})
        self.write(self.source / "takes.json", {"narrator": {"old": {"selected": "default.mp3"}}})
        self.write(self.data / "characters.json", {"characters": [], "narrator": {"id": "narrator", "lines": [
            {"c": "cv", "n": 1, "t": "She looks up."},
            {"k": "bark_story", "t": "Rain falls. Neon shines."},
            {"c": "cv", "n": 2, "t": "You are $(l.race)."}]}})
        self.write(self.data / "line_segments.json", {
            "cv_1": [{"who": "gm", "t": "She looks up."}],
            "bark_story": [{"who": "gm", "t": "Rain falls."}, {"who": "gm", "t": "Neon shines."}]})
        self.write(self.data / "variants.json", {"segments": {"cv_2": {"v": {
            "human": "You are human.", "elf": "You are an elf."}}}})
        self.bindings = {"version": 1, "game": "srr-hk", "profile": "srr-hk-tyranny-narrator",
                         "voice": {"voiceId": addon.VOICE_ID},
                         "sourceFingerprints": {"characters.json": addon.digest(self.source / "characters.json")},
                         "lines": {"cv_1": ["cv_1~g0", None],
                                   "bark_story": ["bark_story~g0", "bark_story~g1"],
                                   "cv_2#human": ["cv_2#human"], "cv_2#elf": ["cv_2#elf"]},
                         "wholeLines": ["bark_story", "cv_2#human", "cv_2#elf"]}
        self.write(self.data / "runtime_bindings.json", self.bindings)
        self.main = {"cv_1": ["clips/narrator.ogg", "clips/character.ogg"],
                     "bark_story": ["clips/whole-story.ogg"],
                     "cv_2#human": ["clips/human.ogg"], "cv_2#elf": ["clips/elf.ogg"]}
        self.save_main()
        (self.repo / "games/shadowrun/LICENSE").write_text("Fixture license\n")
        self.project = addon.Project("hk", self.repo)
        texts = addon.PlanIndex(str(self.data), self.project.config).texts("narrator")
        self.takes = {key: {"selected": key + ".mp3", "takes": [{"file": key + ".mp3",
                     "voiceId": addon.VOICE_ID, "textHash": addon.text_hash(text)}]} for key, text in texts.items()}
        for key in texts:
            (self.audio / (key + ".mp3")).write_bytes(("fixture-audio-" + key).encode())
        self.write(self.data / "takes.json", {"narrator": self.takes})
        self.source_before = {str(p): p.read_bytes() for p in self.source.iterdir()}

    @staticmethod
    def write(path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    def save_main(self):
        for clips in self.main.values():
            for clip in clips:
                (self.base / clip).write_bytes(b"original-default-audio")
        self.write(self.base / "voicepack.json", {"version": 1, "game": "srr-hk", "lines": self.main,
                                                 "sourceFingerprints": self.bindings["sourceFingerprints"]})
        (self.base / "voicepack.index").write_text("\n".join(k + "\t" + "\t".join(v) for k, v in self.main.items()) + "\n")

    @staticmethod
    def encode(source, destination):
        destination.write_bytes(b"fixture-encoded-" + source.read_bytes())

    def test_optional_mixed_and_whole_sequences_preserve_default_data(self):
        report = addon.build(self.project, encoder=self.encode)
        self.assertTrue(report["complete"])
        rows = [r.split("\t") for r in (self.project.output / "narrator.index").read_text().splitlines() if not r.startswith("#")]
        mixed = next(r for r in rows if r[0] == "cv_1")
        self.assertEqual(mixed[:3], ["cv_1", "0", "clips/narrator.ogg"])
        self.assertEqual(1, sum(r[0] == "cv_1" for r in rows))
        story = next(r for r in rows if r[0] == "bark_story")
        self.assertEqual(story[:3], ["bark_story", "*", "clips/whole-story.ogg"])
        self.assertEqual(5, len(story))
        self.assertEqual(self.source_before, {str(p): p.read_bytes() for p in self.source.iterdir()})
        self.assertEqual(self.main, addon.index_lines(self.base / "voicepack.index"))
        self.assertNotIn("cv_2", {r[0] for r in rows})

    def test_missing_explicit_variant_blocks_release_and_keeps_existing_zip(self):
        del self.takes["cv_2#elf"]
        self.write(self.data / "takes.json", {"narrator": self.takes})
        destination = self.repo / "keep.zip"
        destination.write_bytes(b"existing-release")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            addon.build(self.project, distribution=destination, encoder=self.encode)
        self.assertEqual(b"existing-release", destination.read_bytes())

    def test_stale_words_wrong_voice_empty_file_and_traversal_are_not_coverage(self):
        self.takes["cv_1~g0"]["takes"][0]["textHash"] = "old-words"
        self.takes["cv_2#human"]["takes"][0]["voiceId"] = "default-voice"
        (self.audio / "cv_2#elf.mp3").write_bytes(b"")
        entry = self.takes["bark_story~g0"]
        entry["selected"] = entry["takes"][0]["file"] = "../escape.mp3"
        self.write(self.data / "takes.json", {"narrator": self.takes})
        report = self.project.inspect()[0]
        self.assertEqual(1, report["selectedSegments"])
        self.assertEqual(4, len(report["missingSegments"]))

    def test_source_changes_refuse_even_partial_build(self):
        self.write(self.source / "characters.json", {"characters": []})
        with self.assertRaisesRegex(ValueError, "refresh"):
            addon.build(self.project, allow_partial=True, encoder=self.encode)

    def test_partial_build_preserves_incomplete_story_as_whole_default(self):
        del self.takes["bark_story~g1"]
        self.write(self.data / "takes.json", {"narrator": self.takes})
        report = addon.build(self.project, allow_partial=True, encoder=self.encode)
        self.assertFalse(report["complete"])
        index = (self.project.output / "narrator.index").read_text()
        self.assertNotIn("bark_story\t", index)
        self.assertIn("cv_1\t", index)
        with self.assertRaisesRegex(ValueError, "partial local test"):
            addon.build(self.project, allow_partial=True, distribution=self.repo / "bad.zip", encoder=self.encode)

    def test_main_layout_change_is_reported_and_not_overlaid(self):
        self.main["cv_1"] = ["clips/character.ogg"]
        self.save_main()
        report = self.project.inspect()[0]
        self.assertTrue(any("segment layout" in issue["reason"] for issue in report["issues"]))
        addon.build(self.project, allow_partial=True, encoder=self.encode)
        self.assertNotIn("cv_1\t", (self.project.output / "narrator.index").read_text())

    def test_whole_row_cannot_contain_character_slot(self):
        self.project.bindings["wholeLines"].append("cv_1")
        with self.assertRaisesRegex(ValueError, "character segment"):
            self.project.inspect()

    def test_dist_contains_only_optional_audio_index_and_installation_files(self):
        path = self.repo / "narrator.zip"
        with patch.object(addon, "release_coverage") as gate:
            addon.build(self.project, distribution=path, encoder=self.encode)
        self.assertEqual(2, gate.call_count)
        gate.assert_called_with(self.project)
        with zipfile.ZipFile(path) as archive:
            members = archive.namelist()
            self.assertIsNone(archive.testzip())
            self.assertIn("BepInEx/plugins/SRRVoices/voicepack/narrator/narrator.index", members)
            self.assertFalse(any(name.endswith("voicepack.index") or name.endswith(".dll") for name in members))
            self.assertTrue(all(name.startswith("BepInEx/plugins/SRRVoices/voicepack/narrator/")
                                or name in ("README-Tyranny-Narrator.txt", "LICENSE-SRRVoices.txt") for name in members))
            self.assertIn(b"1.10.0", archive.read("README-Tyranny-Narrator.txt"))

    def test_main_game_incomplete_blocks_distribution(self):
        with self.assertRaisesRegex(ValueError, "main-game coverage"):
            addon.build(self.project, distribution=self.repo / "bad.zip", encoder=self.encode)

    def test_cached_audio_is_reused_and_corruption_is_reencoded(self):
        with patch.object(addon, "encode", wraps=self.encode) as encoder:
            addon.build(self.project, encoder=encoder)
            count = encoder.call_count
            addon.build(self.project, encoder=encoder)
            self.assertEqual(count, encoder.call_count)
            next((self.project.output / "clips").glob("*.ogg")).write_bytes(b"broken")
            addon.build(self.project, encoder=encoder)
            self.assertEqual(count + 1, encoder.call_count)

    def test_exact_duplicate_alias_uses_selected_canonical_take(self):
        self.takes["alias"] = self.takes.pop("cv_1~g0")
        self.write(self.data / "takes.json", {"narrator": self.takes})
        self.write(self.data / "dupes.json", {"aliases": {"narrator": {"cv_1~g0": "alias"}}})
        self.assertTrue(self.project.inspect()[0]["complete"])

    def test_mid_build_edit_never_publishes_a_stale_index(self):
        self.project.output.mkdir(parents=True)
        index = self.project.output / "narrator.index"
        index.write_text("previous-index\n")
        def change_during_encode(source, destination):
            self.encode(source, destination)
            self.write(self.data / "text_edits.json", {"cv_1~g0": "Different words."})
        with self.assertRaisesRegex(ValueError, "changed while encoding"):
            addon.build(self.project, encoder=change_during_encode)
        self.assertEqual("previous-index\n", index.read_text())

    def test_refreshed_projection_rejects_older_same_length_main_sequence(self):
        self.write(self.source / "characters.json", {"characters": [{"id": "narrator", "lines": []}]})
        self.bindings["sourceFingerprints"]["characters.json"] = addon.digest(self.source / "characters.json")
        self.write(self.data / "runtime_bindings.json", self.bindings)
        self.project = addon.Project("hk", self.repo)
        report = self.project.inspect()[0]
        self.assertTrue(any("source provenance" in issue["reason"] for issue in report["issues"]))
        with self.assertRaisesRegex(ValueError, "refresh"):
            addon.build(self.project, allow_partial=True, encoder=self.encode)

    @unittest.skipUnless(Path("/mnt/c/Windows/System32/cmd.exe").is_file() and shutil.which("ffmpeg"),
                         "Windows runtime compiler is required")
    def test_built_audio_resolves_in_actual_runtime_and_removal_restores_defaults(self):
        # The Windows compiler must read its fixture from NTFS rather than a WSL UNC path.
        with tempfile.TemporaryDirectory(prefix="srr-optional-pipeline-", dir="/mnt/c/temp") as folder:
            root = Path(folder)
            shutil.copytree(self.repo, root / "repo")
            project = addon.Project("hk", root / "repo")
            tone = root / "fixture.wav"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                            "sine=frequency=330:duration=0.3", str(tone)], check=True)
            for source in project.audio.glob("*.mp3"):
                shutil.copyfile(tone, source)
            addon.build(project)
            shutil.copytree(project.output, project.base / "narrator")
            expected = root / "expected.tsv"
            rows = []
            for line in (project.output / "narrator.index").read_text().splitlines():
                if line.startswith("#"):
                    continue
                fields = line.split("\t")
                for relative in fields[3:]:
                    rows.append([fields[0], relative, addon.digest(project.base / relative)])
            rows.append(["cv_1", "clips/character.ogg", addon.digest(project.base / "clips/character.ogg")])
            expected.write_text("\n".join("\t".join(row) for row in rows) + "\n")
            script = Path(__file__).resolve().parents[1] / "plugin/tests/run_cleanup_tests.sh"
            env = dict(os.environ)
            env["PATH"] = "/mnt/c/Windows/System32:" + env.get("PATH", "")
            if Path("/run/WSL/2_interop").exists():
                env["WSL_INTEROP"] = "/run/WSL/2_interop"
            command = ["bash", str(script), str(project.base), str(expected)]
            result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=70)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            shutil.rmtree(project.base / "narrator")
            expected.write_text("cv_1\tclips/narrator.ogg\t" + addon.digest(project.base / "clips/narrator.ogg") + "\n")
            result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=70)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required for encoder verification")
class OptionalNarratorEncoderTests(unittest.TestCase):
    def test_encoder_produces_decodable_peak_safe_mono_vorbis(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, destination = root / "input.wav", root / "output.ogg"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=0.4", str(source)], check=True)
            addon.encode(source, destination)
            info = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(destination)],
                                  capture_output=True, text=True, check=True)
            stream = json.loads(info.stdout)["streams"][0]
            self.assertEqual("vorbis", stream["codec_name"])
            self.assertEqual(1, stream["channels"])
            self.assertEqual("44100", stream["sample_rate"])


if __name__ == "__main__":
    unittest.main()
