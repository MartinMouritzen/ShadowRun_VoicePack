#!/usr/bin/env python3
"""Build an explicitly requested narrator add-on against a published main pack.

The main manifest/index and archive inventory are read-only inputs. Character audio
and every existing runtime key are preserved. New explicit variants may reuse a
character recording only after checking its selected file and exact words. Additions
require the SHA256 of the published index. No generic fallback is created, but where
the published pack still has one beside its variants, its narrator slots are replaced
too, so an unresolved variant cannot bring the default narrator back. Removing
narrator/ restores the original main pack, including its existing coverage limitations.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile
import zipfile
import build_optional_narrator as addon
import spoken
import dupes
import speaker_routes

PLUGIN_VERSION = '1.10.2'
PREFIX = 'BepInEx/plugins/SRRVoices/'


def words(text):
    return re.sub(r'\s+', ' ', re.sub(r'\[[^\]]*\]', '', text or '')).strip().casefold()


def legacy_texts(project):
    data = project.source
    chars = addon.load(data / 'characters.json')
    segs = addon.load(data / 'line_segments.json')
    overrides = addon.load(data / 'spoken_overrides.json')
    edits = addon.load(data / 'text_edits.json')
    directed = addon.load(data / 'directed.json')
    texts = {}
    for char in dupes.cast_of(chars):
        cid = char['id']
        for line in char.get('lines') or []:
            key = f"{line['c']}_{line['n']}"
            for bucket, slot, raw in spoken.segments_for(cid, key, line, segs, 'gm-tags', overrides, runtime_fallback=True):
                texts[bucket, slot] = spoken.effective_text(slot, raw, edits, directed)
    return texts


def generic_fallbacks(project, base, original, selected):
    """Rows for published plain keys whose bindings only name explicit variants."""
    lines, whole = project.bindings['lines'], set(project.bindings['wholeLines'])
    families = {}
    for key in lines:
        plain, sep, _ = key.partition('#')
        if sep and plain in base and plain not in lines:
            families.setdefault(plain, []).append(key)
    rows = []
    for plain, variants in sorted(families.items()):
        slots = []
        for i in range(len(base[plain])):
            if any(len(lines[v]) != len(base[plain]) for v in variants):
                raise ValueError('Generic fallback has a different speaker layout: ' + plain)
            keys = sorted({lines[v][i] for v in variants if lines[v][i] is not None})
            if not keys:
                slots.append(None)
                continue
            if any(lines[v][i] is None for v in variants):
                raise ValueError('Generic fallback slot changes speaker: ' + plain)
            # The published generic recording says these words. Only an identical take may replace it.
            spoken_words = words(original.get(('narrator', keys[0].partition('#')[0])))
            match = next((k for k in keys if words(selected[k]['text']) == spoken_words), None)
            if not spoken_words or not match:
                raise ValueError('Generic fallback needs its own narrator take: ' + plain)
            slots.append(match)
        rows.append({'key': plain, 'mode': '*' if all(v in whole for v in variants) else 'segments',
                     'base': base[plain], 'slots': slots})
    return rows


def plan(project, reference):
    reference = Path(reference)
    report, selected, _ = project.inspect()
    if report['missingSegments'] or any('runtimeKey' not in i for i in report['issues']):
        raise ValueError('Narrator recordings or source provenance are incomplete: ' + json.dumps(report['issues'][:3]))
    manifest = addon.load(reference / 'voicepack.json')
    base = addon.index_lines(reference / 'voicepack.index')
    if manifest.get('game') != f'srr-{project.game}' or manifest.get('lines') != base:
        raise ValueError('Published main manifest and index disagree')
    members = addon.load(reference / 'archive-members.json', [])
    member_sizes = {r['name']: r['size'] for r in members}
    for sequence in base.values():
        if any(not member_sizes.get(PREFIX + 'voicepack/' + clip) for clip in sequence):
            raise ValueError('Published main archive is missing a referenced clip')
    original = legacy_texts(project)
    takes = addon.load(project.source / 'takes.json')
    aliases = addon.load(project.source / 'dupes.json').get('aliases') or {}
    current = addon.load(project.base / 'voicepack.json')['lines']
    source_config = addon.load(project.repo / 'games' / f'srr-{project.game}' / 'game.json')
    texts = addon.PlanIndex(str(project.source), source_config).snapshot()
    whole = set(project.bindings['wholeLines'])
    index_hash = addon.digest(reference / 'voicepack.index')
    plans, reuse = [], []
    for key, slots in sorted(project.bindings['lines'].items()):
        slots = list(slots)
        sources = project.bindings['sourceSlots'][key]
        sequence = base.get(key)
        if sequence:
            # An old extracted line can have a punctuation-only tail, such as
            # Goldfish's unmatched '['. It has no recording or runtime audio slot.
            while len(slots) > len(sequence) and slots[-1] is None:
                source = sources[len(slots) - 1]
                raw = original.get((source['bucket'], source['key']))
                if raw is None or re.search(r'\w', raw):
                    break
                slots.pop()
            if key not in whole and len(slots) != len(sequence):
                raise ValueError('Published main has a different speaker layout: ' + key)
            for i, slot in enumerate(slots):
                if slot is not None and key not in whole and key in current and sequence[i] != current[key][i]:
                    raise ValueError('Published narrator slot changed ownership: ' + key)
            plans.append({'key': key, 'mode': '*' if key in whole else 'segments', 'base': sequence, 'slots': slots})
            continue
        if key in whole:
            plans.append({'key': key, 'mode': '+', 'base': [], 'slots': slots})
            continue
        source_key, sep, variant = key.partition('#')
        legacy = base.get(source_key)
        if not sep or not legacy or len(legacy) != len(slots):
            raise ValueError('Missing character sequence in published main: ' + key)
        for i, slot in enumerate(slots):
            if slot is not None:
                continue
            source = sources[i]
            bucket, take_key = source['bucket'], source['key']
            plain = take_key.partition('#')[0]
            expected = texts.texts(bucket).get(take_key)
            old_words = original.get((bucket, plain))
            if not expected or words(expected) != words(old_words):
                raise ValueError('Existing character words do not match explicit variant: ' + take_key)
            candidates = [plain, (aliases.get(bucket) or {}).get(plain)]
            matched = None
            for candidate in candidates:
                if candidate != plain and words(original.get((bucket, candidate))) != words(expected):
                    continue
                entry = (takes.get(bucket) or {}).get(candidate) or {}
                chosen = entry.get('selected')
                registered = next((t for t in entry.get('takes') or [] if t.get('file') == chosen), None)
                if not chosen or not registered:
                    continue
                clip = 'clips/' + hashlib.sha1(chosen.encode()).hexdigest()[:16] + '.ogg'
                source_audio = project.shadowrun / 'app/audio' / project.game / chosen
                if clip == legacy[i] and source_audio.is_file() and source_audio.stat().st_size:
                    matched = {'runtimeKey': key, 'slot': i, 'sourceKey': candidate,
                               'words': expected, 'clip': clip, 'voiceId': registered.get('voiceId')}
                    break
            if not matched:
                raise ValueError('Cannot verify existing character recording: ' + key + ':' + str(i))
            reuse.append(matched)
        plans.append({'key': key, 'mode': '+', 'base': legacy, 'slots': slots})
    fallbacks = generic_fallbacks(project, base, original, selected)
    plans = sorted(plans + fallbacks, key=lambda row: row['key'])
    routes = speaker_routes.with_speaker_routes(addon.load(project.source / 'variants.json'),
                                                dupes.cast_of(addon.load(project.source / 'characters.json')))
    planned = {row['key'] for row in plans}
    routes = {key: value for key, value in routes.items() if all(f'{key}#{v}' in planned for v in value)}
    report.update(complete=True, readyRuntimeLines=len(plans), issues=[],
                  genericFallbackLines=len(fallbacks), speakerRoutes=routes,
                  minimumPluginVersion=PLUGIN_VERSION, mainIndexSha256=index_hash,
                  addedRuntimeLines=sum(p['mode'] == '+' for p in plans),
                  verifiedCharacterReuses=reuse)
    return report, selected, plans


def delivery(project, item, encoder=addon.encode):
    source = item.get('prepared') or item['path']
    recipe = 'verified-cleanup-delivery' if item.get('prepared') else addon.ENCODER
    signature = hashlib.sha256((recipe + '\0' + addon.digest(source)).encode()).hexdigest()[:24]
    path = project.output / 'clips' / (signature + '.ogg')
    path.parent.mkdir(parents=True, exist_ok=True)
    receipt = path.with_suffix('.json')
    if not path.is_file() or not path.stat().st_size or addon.load(receipt).get('sha256') != addon.digest(path):
        if item.get('prepared'):
            import shutil
            shutil.copyfile(source, path)
        else:
            encoder(source, path)
        addon.write_atomic(receipt, json.dumps({'encoder': recipe, 'sha256': addon.digest(path)}) + '\n')
    return 'narrator/clips/' + path.name, path


def build(project, reference, distribution=None, encoder=addon.encode):
    reference = Path(reference)
    report, selected, plans = plan(project, reference)
    def snapshot():
        result = addon.build_snapshot(project, selected)
        for name in ('takes.json', 'dupes.json'):
            path = project.source / name
            result[str(path)] = addon.digest(path) if path.is_file() else None
        return result
    before = snapshot()
    reference_hashes = {n: addon.digest(reference / n) for n in ('voicepack.json', 'voicepack.index', 'archive-members.json')}
    rows, deliveries, resolved = [], {}, {}
    current = addon.load(project.base / 'voicepack.json')['lines']
    for key, item in sorted(selected.items()):
        relative, path = delivery(project, item, encoder)
        deliveries[relative] = path
        resolved[key] = relative
    for row in plans:
        key, mode, slots, base = (row[n] for n in ('key', 'mode', 'slots', 'base'))
        if mode == 'segments':
            rows.extend([key, str(i), base[i], resolved[slot]] for i, slot in enumerate(slots) if slot is not None)
        else:
            clips = [resolved[slot] if slot is not None else base[i] for i, slot in enumerate(slots)]
            guard = report['mainIndexSha256'] if mode == '+' else '|'.join(base)
            rows.append([key, mode, guard, *clips])
            # A locally selected newer take of the same narrator-only source can
            # coexist with the published main pack. Both guards are exact.
            if mode == '*' and key in current and current[key] != base:
                rows.append([key, mode, '|'.join(current[key]), *clips])
    if snapshot() != before or any(addon.digest(reference / n) != h for n, h in reference_hashes.items()):
        raise ValueError('Release inputs changed during encoding')
    lines = [*speaker_routes.index_rows(report['speakerRoutes']), *('\t'.join(r) for r in rows)]
    index = '# SRR optional narrator v2\n#game\tsrr-' + project.game + '\n' + '\n'.join(lines) + '\n'
    output = project.output.parent / 'release'
    output.mkdir(parents=True, exist_ok=True)
    addon.write_atomic(output / 'narrator.index', index)
    report.update(builtRuntimeLines=len(plans), builtClips=len(deliveries))
    addon.write_atomic(output / 'build-report.json', json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    if distribution:
        package(project, Path(distribution), output / 'narrator.index', deliveries)
    return report


def package(project, output, index, deliveries):
    titles = {'hk': 'Shadowrun: Hong Kong', 'dragonfall': "Shadowrun: Dragonfall Director's Cut", 'dms': 'Shadowrun Returns'}
    versions = {'hk': '1.0.2', 'dragonfall': '1.0.2', 'dms': '1.8'}
    plugin = project.shadowrun / 'plugin/SRRVoices/bin/SRRVoices.dll'
    if not plugin.is_file():
        raise ValueError('Build the narrator-compatible plugin first')
    readme = (f"Tyranny Narrator for {titles[project.game]}\n\n"
              f"Requires the main voice pack, version {versions[project.game]}.\n"
              'Replaces narration with the voice used in the Tyranny voice pack. Character voices remain unchanged.\n\n'
              'Install the main voice pack first. Close the game, then extract this ZIP into the game folder,\n'
              'merging BepInEx and replacing SRRVoices.dll when prompted. The compatible plugin is included.\n'
              'For Vortex, use the matching Shadowrun support extension and let this add-on load after the main pack.\n\n'
              'To restore the default narrator, close the game and remove only:\n'
              'BepInEx/plugins/SRRVoices/voicepack/narrator\n'
              'The updated plugin can stay installed.\n')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, suffix='.tmp', delete=False) as f:
        stage = Path(f.name)
    try:
        with zipfile.ZipFile(stage, 'w', compression=zipfile.ZIP_STORED) as z:
            z.writestr('README-Tyranny-Narrator.txt', readme)
            z.write(project.shadowrun / 'LICENSE', 'LICENSE-SRRVoices.txt')
            z.write(plugin, PREFIX + 'SRRVoices.dll')
            z.write(index, PREFIX + 'voicepack/narrator/narrator.index')
            for relative, path in sorted(deliveries.items()):
                z.write(path, PREFIX + 'voicepack/' + relative)
        with zipfile.ZipFile(stage) as z:
            if z.testzip() is not None:
                raise ValueError('Archive validation failed')
        stage.replace(output)
    finally:
        stage.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('game', choices=['hk', 'dragonfall', 'dms'])
    ap.add_argument('--reference', type=Path, required=True)
    ap.add_argument('--dist', type=Path)
    ap.add_argument('--report', action='store_true')
    a = ap.parse_args()
    project = addon.Project(a.game)
    if a.report:
        print(json.dumps(plan(project, a.reference)[0], indent=2))
    else:
        import audio_budget
        audio_budget.cli(lambda: print(json.dumps(build(project, a.reference, a.dist), indent=2)))


if __name__ == '__main__':
    main()
