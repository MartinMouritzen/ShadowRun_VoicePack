"""Audit displayed conversation speakers against reviewed voice owners using game wire semantics."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from extract_bark_speakers import fields, subs, sub, text
from speaker_registry import decode_node_source, load_speaker_registry, resolve_speaker_actor


def norm(value):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFKD', value or '').encode('ascii', 'ignore').decode().lower())


def scan(content, data, packs, policy):
    document = json.loads((data / 'characters.json').read_text())
    cast = {c['id']: c for c in document['characters']}
    owners, lines = {}, {}
    for cid, char in [*cast.items(), ('narrator', document.get('narrator', {})), ('unattributed', document.get('unattributed', {}))]:
        for line in char.get('lines', []):
            key = f"{line['c']}_{line['n']}"
            owners.setdefault(key, cid)
            lines.setdefault(key, []).append(line)
    registry = load_speaker_registry(str(content), packs, fields, text)
    counts, result = Counter(), []
    for pack in packs:
        for source in sorted((content / pack / 'data/convos').glob('*.convo.bytes')):
            counts['conversations'] += 1
            blob = source.read_bytes()
            convo, name = text(sub(blob, 1, 1)), text(sub(blob, 2))
            for node in subs(blob, 3):
                counts['nodes'] += 1
                n = next((v for f, w, v in fields(node) if f == 2 and w == 0), 0)
                kind = next((v for f, w, v in fields(node) if f == 6 and w == 0), 1)
                raw = text(sub(node, 4))
                ref, tag, embedded, uid = decode_node_source(node, fields, text)
                if uid: counts['registryValues'] += 1
                if embedded is not None: counts['embeddedRecords'] += 1
                if not raw or not raw.strip() or kind in (4, 6, 7, 8): continue
                counts['characterDialogueNodes'] += 1
                if ref is not None or tag:
                    if uid: counts['registryShadowedBySceneSource'] += 1
                    continue
                if not uid and embedded is None: continue
                counts['activeOverrides'] += 1
                speaker = registry.get(uid) if uid else embedded
                key = f'{convo}_{n}'
                override = policy.get('lineOwners', {}).get(key)
                alias = policy.get('people', {}).get(uid)
                reason = 'The game displays this registry speaker without requiring field 14.'
                if override:
                    if hashlib.sha256(raw.encode()).hexdigest() != override['sourceHash']:
                        raise ValueError('Source text changed beneath reviewed speaker exception: ' + key)
                    expected, reason = override['characterId'], override['reason']
                elif alias:
                    expected, reason = alias['characterId'], alias['reason']
                else:
                    expected = resolve_speaker_actor(speaker, cast, norm)
                status = 'match' if expected and expected == owners.get(key) else 'mismatch' if expected else 'unresolved'
                counts[status] += 1
                record = {'key': key, 'conversation': name, 'node': n, 'text': raw, 'speakerUid': uid,
                          'speaker': speaker, 'from': owners.get(key), 'to': expected, 'status': status,
                          'reason': reason, 'intentionalDisplayAlias': bool(override or alias)}
                result.append(record)
    return {'counts': dict(counts), 'rows': result}, document, lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('content', type=Path)
    parser.add_argument('data', type=Path)
    parser.add_argument('--packs', default='HongKong,hk_coda')
    parser.add_argument('--policy', type=Path, default=Path(__file__).with_name('speaker_registry_review_hk.json'))
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--stamp', action='store_true', help='Show the original game speaker label and evidence in the Voice Lab')
    args = parser.parse_args()
    report, document, lines = scan(args.content, args.data, args.packs.split(','), json.loads(args.policy.read_text()))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    if args.stamp:
        for row in report['rows']:
            for line in lines.get(row['key'], []):
                line['sourceSpeaker'] = {**(row['speaker'] or {}), 'id': row['speakerUid'],
                                         'characterId': row['to'], 'reason': row['reason']}
        path = args.data / 'characters.json'
        tmp = path.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(document, ensure_ascii=False, indent=1) + '\n')
        tmp.replace(path)
    print(json.dumps(report['counts'], indent=2))
    if report['counts'].get('mismatch') or report['counts'].get('unresolved'):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
