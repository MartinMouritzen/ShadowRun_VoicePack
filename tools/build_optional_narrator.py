#!/usr/bin/env python3
"""Build the isolated Tyranny narrator add-on without changing the main voice pack.

Examples (from the repository root):
  python3 games/shadowrun/tools/build_optional_narrator.py hk --report
  python3 games/shadowrun/tools/build_optional_narrator.py hk
  python3 games/shadowrun/tools/build_optional_narrator.py hk --dist /path/narrator.zip

Audio encoding is serial, CPU-budgeted and resumable. An interrupted build retains its
content-addressed encodes; the runtime index is published only after the build finishes.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO / "lab"))
from take_reuse import text_hash
from voicecraft_bulk import PlanIndex

VOICE_ID = "local_qfg1-000-narrator"
MIN_PLUGIN_VERSION = "1.10.0"
# Same delivery settings as build_voicepack.py, CHAIN_REV 2.
ENCODER = "srr-rev2-target-14-ceiling-1.5-limit6-vorbis8-44100-mono"
BASE_CLIP = re.compile(r"clips/[A-Za-z0-9_-]+\.ogg\Z")


def load(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {} if default is None else default


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def local_file(root, relative):
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise ValueError("Invalid relative audio path")
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(root.resolve()):
        raise ValueError("Audio path escapes its project")
    return path


def cleanup_delivery(audio, take):
    processing = take.get("processing")
    if not processing:
        return None
    from voice_cleanup import verify_bundle
    master = local_file(audio, take["file"])
    report_path = local_file(audio, processing["reportFile"])
    delivery = local_file(audio, processing["deliveryFile"])
    if digest(report_path) != processing["reportSha256"]:
        raise ValueError("Cleanup report changed; render a fresh variant")
    report = verify_bundle(master.parent, local_file(audio, processing["sourceTakeFile"]))
    if (report_path != master.parent / "report.json" or master.name != "processed.wav"
            or delivery != master.parent / "delivery.ogg" or report["strength"] != processing["strength"]):
        raise ValueError("Selected cleanup take does not match its verified delivery")
    return delivery


def index_lines(path):
    rows = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw or raw.startswith("#"):
            continue
        key, *clips = raw.split("\t")
        if not clips or key in rows or any(not BASE_CLIP.fullmatch(c) for c in clips):
            raise ValueError("Malformed or duplicate main pack index row: " + key)
        rows[key] = clips
    return rows


class Project:
    def __init__(self, game, repo=REPO):
        if game not in ("hk", "dragonfall", "dms"):
            raise ValueError("Expected hk, dragonfall or dms")
        self.game, self.repo = game, Path(repo)
        self.shadowrun = self.repo / "games/shadowrun"
        self.profile_id = f"srr-{game}-tyranny-narrator"
        self.profile = self.repo / "games" / self.profile_id
        self.config = load(self.profile / "game.json")
        if not self.config:
            raise ValueError("Prepare the optional narrator profile first")
        self.data = (self.profile / self.config.get("dataDir", "data")).resolve()
        self.audio = (self.profile / self.config.get("audioDir", "audio")).resolve()
        self.source = self.shadowrun / "app/data" / game
        self.base = self.shadowrun / "voicepack" / game
        self.output = self.shadowrun / "optional_narrator" / game / "narrator"
        self.bindings = load(self.data / "runtime_bindings.json")

    def inspect(self):
        """Return coverage and qualified selected takes, without writing or encoding."""
        bindings = self.bindings
        issues = []
        if (bindings.get("version") != 1 or bindings.get("game") != f"srr-{self.game}"
                or bindings.get("profile") != self.profile_id):
            raise ValueError("Optional narrator bindings identify another game or version")
        voice = (bindings.get("voice") or {}).get("voiceId")
        if voice != VOICE_ID:
            raise ValueError("Optional narrator bindings do not use the Tyranny narrator")
        fingerprints = bindings.get("sourceFingerprints")
        if not fingerprints:
            raise ValueError("Optional narrator bindings have no source fingerprints")
        for name, expected in fingerprints.items():
            path = local_file(self.source, name)
            current = digest(path) if path.is_file() else None
            if current != expected:
                issues.append({"source": name, "reason": "Source changed; refresh the narrator profile"})

        snapshot = PlanIndex(str(self.data), self.config).snapshot()
        texts = snapshot.texts("narrator")
        lines = bindings.get("lines") or {}
        required = set()
        whole = set(bindings.get("wholeLines") or [])
        for runtime, slots in lines.items():
            if (not runtime or any(c in runtime for c in "\t\r\n|") or
                    not isinstance(slots, list) or not slots):
                raise ValueError("Malformed optional narrator runtime binding")
            if runtime in whole and any(key is None for key in slots):
                raise ValueError("Whole-line override contains a character segment: " + runtime)
            for key in slots:
                if key is None:
                    continue
                if not isinstance(key, str) or not texts.get(key):
                    issues.append({"key": key, "reason": "Binding has no current narrator text"})
                required.add(key)
        if not required:
            issues.append({"reason": "No eligible narration was extracted"})
        # A profile line accidentally omitted from the runtime mapping must never count as done.
        for key in texts.keys() - required:
            flags = snapshot.info("narrator", key) or {}
            if not any(flags.get(x) for x in ("locked", "nonvoiceable", "testOnly")):
                issues.append({"key": key, "reason": "Narrator text has no runtime binding"})

        aliases = (load(self.data / "dupes.json").get("aliases") or {}).get("narrator") or {}
        takes = load(self.data / "takes.json").get("narrator") or {}
        selected, missing = {}, []
        for key in sorted(required):
            text = texts.get(key)
            if not text:
                continue
            base, sep, variant = key.partition("#")
            alias = aliases.get(key) or (aliases.get(base) + sep + variant if aliases.get(base) else None)
            reason = "No selected take"
            for candidate in dict.fromkeys([key, alias]):
                if not candidate:
                    continue
                entry = takes.get(candidate) or {}
                chosen = entry.get("selected")
                take = next((t for t in entry.get("takes") or [] if t.get("file") == chosen), None)
                if not take:
                    continue
                if take.get("voiceId") != voice:
                    reason = "Selected take uses another voice"
                    continue
                if take.get("textHash") != text_hash(text):
                    reason = "Selected take does not match the current words or direction"
                    continue
                try:
                    path = local_file(self.audio, chosen)
                    if not path.is_file() or not path.stat().st_size:
                        raise ValueError("Selected audio file is missing or empty")
                    prepared = cleanup_delivery(self.audio, take)
                except (OSError, ValueError, KeyError) as exc:
                    reason = str(exc)
                    continue
                selected[key] = {"take": take, "path": path, "prepared": prepared,
                                 "text": text, "sourceKey": candidate}
                break
            if key not in selected:
                missing.append({"key": key, "reason": reason})

        base_manifest = load(self.base / "voicepack.json")
        base_lines = base_manifest.get("lines") or {}
        if base_manifest.get("game") != f"srr-{self.game}":
            issues.append({"reason": "Main voice pack is absent or belongs to another game"})
        if base_manifest.get("sourceFingerprints") != fingerprints:
            issues.append({"reason": "Main pack source provenance differs; rebuild the main voice pack first"})
        try:
            if index_lines(self.base / "voicepack.index") != base_lines:
                issues.append({"reason": "Main pack JSON and runtime index disagree"})
        except (OSError, ValueError) as exc:
            issues.append({"reason": str(exc)})
        usable = {}
        for runtime, slots in lines.items():
            clips = base_lines.get(runtime)
            reason = None
            if not clips:
                reason = "Main pack has no complete runtime sequence"
            elif runtime not in whole and len(clips) != len(slots):
                reason = "Main pack segment layout changed"
            elif any(not isinstance(c, str) or not BASE_CLIP.fullmatch(c) for c in clips):
                reason = "Main pack has an invalid clip path"
            elif any(not (self.base / c).is_file() or not (self.base / c).stat().st_size for c in clips):
                reason = "Main pack audio is missing or empty"
            if reason:
                issues.append({"runtimeKey": runtime, "reason": reason})
            else:
                usable[runtime] = clips
        report = {"game": f"srr-{self.game}", "profile": self.profile_id,
                  "voiceId": voice, "requiredSegments": len(required),
                  "selectedSegments": len(selected), "runtimeLines": len(lines),
                  "readyRuntimeLines": sum(all(k is None or k in selected for k in slots)
                                           for runtime, slots in lines.items() if runtime in usable),
                  "missingSegments": missing, "issues": issues,
                  "complete": bool(required) and not missing and not issues,
                  "minimumPluginVersion": MIN_PLUGIN_VERSION}
        return report, selected, usable


def ffmpeg(args):
    return subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-threads", "1",
                           "-filter_threads", "1", *map(str, args)], capture_output=True, text=True,
                          timeout=110)


def encode(source, destination):
    """Main-pack delivery chain, with a failed measurement/encode stopping the build."""
    measurement = ffmpeg(["-i", source, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                          "-f", "null", "-"])
    if measurement.returncode:
        raise ValueError("Cannot decode selected narrator take: " + str(source))
    try:
        stats = json.loads(measurement.stderr[measurement.stderr.rindex("{"):])
        loudness, peak = float(stats["input_i"]), float(stats["input_tp"])
    except (ValueError, KeyError) as exc:
        raise ValueError("Cannot measure selected narrator take: " + str(source)) from exc
    if not math.isfinite(peak) or peak <= -70:
        raise ValueError("Selected narrator take is silent or unmeasurable: " + str(source))
    # EBU integrated loudness has no reading for speech shorter than its 400 ms window.
    # Preserve its level while still checking the encoded peak, as the main pack does.
    gain = min(-14 - loudness, -1.5 - peak + 6) if math.isfinite(loudness) and loudness > -70 else 0
    ceiling = -1.5
    partial = destination.with_suffix(".partial.ogg")
    try:
        for _ in range(4):
            result = ffmpeg(["-y", "-loglevel", "error", "-i", source, "-af",
                             f"volume={gain:.2f}dB,alimiter=limit={10 ** (ceiling / 20):.4f}:attack=5:release=100:level=disabled",
                             "-ac", "1", "-c:a", "libvorbis", "-q:a", "8", "-ar", "44100", partial])
            if result.returncode:
                raise ValueError("Narrator audio encoding failed: " + result.stderr[-600:])
            measured = ffmpeg(["-i", partial, "-af",
                               "astats=measure_overall=Peak_level:measure_perchannel=none", "-f", "null", "-"])
            match = re.search(r"Peak level dB:\s*(-?\d+(?:\.\d+)?)", measured.stderr)
            if measured.returncode or not match:
                raise ValueError("Cannot verify encoded narrator audio")
            decoded_peak = float(match.group(1))
            if decoded_peak <= -.1:
                partial.replace(destination)
                return
            ceiling -= decoded_peak + .3
        raise ValueError("Encoded narrator audio exceeds the peak ceiling")
    finally:
        partial.unlink(missing_ok=True)


def write_atomic(path, value):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(value, encoding="utf-8", newline="\n")
    temporary.replace(path)


def release_coverage(project):
    from audit_coverage import build_report
    report = build_report(project.source, project.base, project.game)
    if not report.get("fullyVoiced") or not report.get("requiredRuntimeLines"):
        raise ValueError("Release requires complete main-game coverage; run audit_coverage.py first")


def build_snapshot(project, selected):
    """Detect edits during serial encoding before publishing a new runtime index."""
    paths = [project.profile / "game.json", project.base / "voicepack.json", project.base / "voicepack.index"]
    paths.extend(project.data / name for name in (
        "runtime_bindings.json", "characters.json", "line_segments.json", "variants.json", "text_edits.json",
        "directed.json", "directed_prefix.json", "spoken_overrides.json", "takes.json", "dupes.json"))
    paths.extend(local_file(project.source, name) for name in project.bindings["sourceFingerprints"])
    for item in selected.values():
        paths.append(item["path"])
        if item.get("prepared"):
            paths.append(item["prepared"])
    return {str(path): digest(path) if path.is_file() else None for path in paths}


def build(project, allow_partial=False, distribution=None, encoder=encode):
    if distribution and allow_partial:
        raise ValueError("A partial local test cannot be packaged for release")
    report, selected, base_lines = project.inspect()
    if not report["complete"] and not allow_partial:
        raise ValueError(f"Narrator pack incomplete: {report['selectedSegments']}/{report['requiredSegments']} selected; "
                         f"{len(report['issues'])} source/runtime issue(s). Use --report for details.")
    # A partial build may lack recordings/main lines, but must never use stale extraction.
    if any("runtimeKey" not in issue for issue in report["issues"]):
        raise ValueError("Profile or main manifest needs refresh; use --report for details")
    if distribution:
        release_coverage(project)
    snapshot = build_snapshot(project, selected)
    output = project.output
    clips_dir = output / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    whole = set(project.bindings.get("wholeLines") or [])
    rows, deliveries = [], {}

    def delivery(key):
        item = selected[key]
        source = item.get("prepared") or item["path"]
        recipe = "verified-cleanup-delivery" if item.get("prepared") else ENCODER
        signature = hashlib.sha256((recipe + "\0" + digest(source)).encode()).hexdigest()[:24]
        path = clips_dir / (signature + ".ogg")
        receipt = path.with_suffix(".json")
        cached = load(receipt)
        if not path.is_file() or not path.stat().st_size or cached.get("sha256") != digest(path):
            if item.get("prepared"):
                import shutil
                partial = path.with_suffix(".partial.ogg")
                shutil.copyfile(source, partial)
                partial.replace(path)
            else:
                encoder(source, path)
            if not path.is_file() or not path.stat().st_size:
                raise ValueError("Encoder did not produce audio")
            write_atomic(receipt, json.dumps({"encoder": recipe, "sha256": digest(path)}) + "\n")
        rel = "narrator/clips/" + path.name
        deliveries[rel] = path
        return rel

    for runtime, slots in sorted(project.bindings["lines"].items()):
        if runtime not in base_lines or any(k is not None and k not in selected for k in slots):
            continue  # Keep the original sequence whole during local partial tests.
        clips = base_lines[runtime]
        if runtime in whole:
            rows.append([runtime, "*", "|".join(clips), *[delivery(k) for k in slots]])
        else:
            for index, key in enumerate(slots):
                if key is not None:
                    rows.append([runtime, str(index), clips[index], delivery(key)])
    if not rows:
        raise ValueError("No complete narrator sequences are ready to build")
    if not allow_partial and len({row[0] for row in rows}) != len(project.bindings["lines"]):
        raise ValueError("Narrator runtime coverage is incomplete")
    if distribution:
        release_coverage(project)
    if build_snapshot(project, selected) != snapshot:
        raise ValueError("Narrator or main pack inputs changed while encoding; rerun the build")
    index = ("# SRR optional narrator v1\n#game\tsrr-" + project.game + "\n" +
             "\n".join("\t".join(row) for row in rows) + "\n")
    write_atomic(output / "narrator.index", index)
    report.update(builtRuntimeLines=len({row[0] for row in rows}), builtClips=len(deliveries))
    write_atomic(output / "build-report.json", json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    if distribution:
        package(project, Path(distribution), deliveries)
    return report


def package(project, path, deliveries):
    titles = {"hk": "Shadowrun: Hong Kong", "dragonfall": "Shadowrun: Dragonfall", "dms": "Shadowrun Returns"}
    instructions = (f"Tyranny Narrator for {titles[project.game]}\n\n"
                    f"Requires the {titles[project.game]} main voice pack with SRRVoices {MIN_PLUGIN_VERSION} or later.\n"
                    "This optional download replaces the narrator with the voice used by the Tyranny voice pack.\n"
                    "Character voices and tutorial narration remain as supplied by the main voice pack.\n\n"
                    "Installation:\n1. Install the matching main voice pack first.\n"
                    "2. Close the game. Extract the BepInEx folder into the game folder containing its executable.\n"
                    "3. Start the game.\n\n"
                    "To restore the default narrator, close the game and delete only:\n"
                    "BepInEx/plugins/SRRVoices/voicepack/narrator\n\n"
                    "Use a version of this add-on built for your main pack. Updated main recordings fall back\n"
                    "to the default narrator until the corresponding add-on update is installed.\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    prefix = "BepInEx/plugins/SRRVoices/voicepack/"
    with tempfile.NamedTemporaryFile(prefix=path.name + ".", suffix=".tmp", dir=path.parent, delete=False) as stream:
        staging = Path(stream.name)
    try:
        with zipfile.ZipFile(staging, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("README-Tyranny-Narrator.txt", instructions)
            archive.write(project.shadowrun / "LICENSE", "LICENSE-SRRVoices.txt")
            archive.write(project.output / "narrator.index", prefix + "narrator/narrator.index")
            for relative, source in sorted(deliveries.items()):
                archive.write(source, prefix + relative)
        with zipfile.ZipFile(staging) as archive:
            bad = archive.testzip()
            if bad:
                raise ValueError("Incomplete narrator archive member: " + bad)
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", choices=("hk", "dragonfall", "dms"))
    parser.add_argument("--report", action="store_true", help="Print coverage JSON without encoding")
    parser.add_argument("--allow-partial", action="store_true", help="Build complete available sequences for local tests")
    parser.add_argument("--dist", type=Path, help="Create a release ZIP, requires complete narration and main-game coverage")
    args = parser.parse_args()
    project = Project(args.game)
    if args.report:
        print(json.dumps(project.inspect()[0], ensure_ascii=False, indent=2))
        return
    from audio_budget import cli
    def work():
        report = build(project, args.allow_partial, args.dist)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    cli(work)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        raise SystemExit("REFUSING: " + str(exc))
