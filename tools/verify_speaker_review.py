"""Read-only verification of the temporary HK review queue through installed runtime clips."""
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'lab'))
import speaker_review

DATA = ROOT / 'games/shadowrun/app/data/hk'
PACK = ROOT / 'games/shadowrun/voicepack/hk'
AUDIO = ROOT / 'games/shadowrun/app/audio/hk'
CONFIG = json.loads((ROOT / 'games/srr-hk/game.json').read_text())
INSTALLED = Path(CONFIG['runtimeInstallDir']) / 'BepInEx/plugins/SRRVoices/voicepack'
OUT = ROOT / 'games/shadowrun/docs/speaker-review-hk-20260907/pack-validation.json'


def main():
    report = speaker_review.build(DATA, CONFIG)
    pack = json.loads((PACK / 'voicepack.json').read_text())['lines']
    rows, issues, blocked = [], [], []
    for row in report['rows']:
        if row.get('blockedReason'):
            blocked.append({'key': row['key'], 'reason': row['blockedReason']})
            continue
        records = []
        for part in row['parts']:
            take = next((t for t in part['takes'] if t['file'] == part['selected']), None)
            if not take or not part['voice']:
                issues.append({'key': part['key'], 'reason': 'Missing selected take or casting'})
                continue
            if take['voiceId'] != part['voice']['voiceId']:
                issues.append({'key': part['key'], 'reason': 'Selected voice differs from current casting'})
            text_hash = hashlib.sha1(re.sub(r'\s+', ' ', part['script']).strip().encode()).hexdigest()[:10]
            if take.get('textHash') != text_hash:
                issues.append({'key': part['key'], 'reason': 'Selected script differs from review script'})
            src = AUDIO / take['file']
            clip = 'clips/' + hashlib.sha1(take['file'].encode()).hexdigest()[:16] + '.ogg'
            if not src.exists() or not (PACK / clip).exists() or not (INSTALLED / clip).exists():
                issues.append({'key': part['key'], 'reason': 'Selected source, built clip or installed clip missing'})
            elif hashlib.sha256((PACK / clip).read_bytes()).digest() != hashlib.sha256((INSTALLED / clip).read_bytes()).digest():
                issues.append({'key': part['key'], 'reason': 'Installed clip differs from built clip'})
            records.append({'key': part['key'], 'sourceKey': part['sourceKey'], 'bucket': part['bucket'],
                            'voiceId': take['voiceId'], 'textHash': text_hash, 'source': take['file'],
                            'variant': part['variant'], 'clip': clip})
        variants = sorted({p['variant'] for p in records if p['variant']})
        for variant in variants or [None]:
            runtime = row['key'] + ('#' + variant if variant else '')
            expected = [p['clip'] for p in records if p['variant'] in (None, variant)]
            if pack.get(runtime) != expected:
                issues.append({'key': runtime, 'reason': 'Runtime sequence differs from reviewed keepers',
                               'expected': expected, 'actual': pack.get(runtime)})
        if variants and row['key'] in pack:
            issues.append({'key': row['key'], 'reason': 'Generic fallback shipped for explicit variants'})
        rows.append({'key': row['key'], 'owner': row['characterId'], 'segments': records})
    manifests = {}
    for name in ['voicepack.index', 'voicepack.json']:
        built = hashlib.sha256((PACK / name).read_bytes()).hexdigest()
        installed = hashlib.sha256((INSTALLED / name).read_bytes()).hexdigest()
        manifests[name] = {'built': built, 'installed': installed}
        if built != installed:
            issues.append({'file': name, 'reason': 'Installed manifest differs from built manifest'})
    result = {'reviewableRows': len(rows), 'segmentsChecked': sum(len(r['segments']) for r in rows),
              'rows': rows, 'blockedSources': blocked, 'manifests': manifests, 'issues': issues}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'rows'}, indent=2))
    return 1 if issues else 0


if __name__ == '__main__':
    raise SystemExit(main())
