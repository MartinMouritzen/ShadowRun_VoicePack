"""Publish source-proven HK model recoveries and an exhaustive Voice Lab audit.

Run character_model_sources.py and the two model renderers first. This command
only updates visual research metadata; it never selects/generates/deploys portraits.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone

from character_model_sources import DATA, OUT, ROOT, appearance_key, load, norm, save

REVIEWED_ACTORS = {
    'name_cherryignacio': ('55a579bf306364f4120049b1', 'CherryIgnacio owns her conversation; her display name is a scene variable.'),
    'name_middeckcroaker': ('554411113234317419003d38', 'MidDeck_Local1 directly owns the Croaker conversation; its display name is a scene variable.'),
    'name_middeckgrinner': ('554925bf32343114060039a6', 'MidDeck_Local3 directly owns the Grinner conversation; its display name is a scene variable.'),
    'name_middeckguard': ('55356aa4323431f011004296', 'MidDeck_Local5 directly owns the guard conversation; its display name is a scene variable.'),
    'name_middecksickwoman': ('553583c23234316c090041c2', 'MidDeck_Local2 directly owns the sick woman conversation; the visible body is a female troll.'),
    'name_drunkheoismuggler': ('55c29f103063646c0a003cb2', 'The second member of the paired Transient3_Smuggler1/2 actors is labelled Transient. The dialogue identifies him as the first smuggler’s drunken companion; this association uses the paired scene labels and their adjacent placement.'),
    'name_armsdealer': ('54e260de3063641415004403', 'The Whistleblower weapon vendor conversation belongs to this female troll, with scene appearance s7h3c1t8 and the SamuraiBunnyMaskless outfit.'),
}
REMOTE = {
    'name_josephinetsang': 'Appears in narrated recordings/broadcasts. No Josephine actor, portrait-code body, or dedicated character prefab exists in the installed scene/map/schema inventory.',
    'name_mrdrake': 'Speaks through screens and a commlink. The speaker registry supplies an identity, not a scene body; no matching actor or dedicated prefab exists in the installed source.',
    'name_sunnycheung': 'Newscaster on narrated broadcasts. The dock scene’s Newscaster is an invisible speaker anchor, not a visible body.',
    'name_mengkaiseow': 'Only depicted in a narrated video message. No physical actor or dedicated prefab was found in either campaign’s scenes/maps or the prefab schema.',
    'name_chowsangtsui': 'Interview subject inside a narrated news video; no physical actor or dedicated prefab in the installed source.',
    'name_johnathanchou': 'Interview subject inside a narrated news video; no physical actor or dedicated prefab in the installed source.',
    'name_mitsuhamacorporate': 'Telephone operator heard through the call; no physical actor or dedicated prefab in the installed source.',
    'name_keungha': 'Voice transmitted by Reliable Matthew’s hover drone. The drone is the device carrying his voice, not Keung Ha’s body.',
    'name_yanglawyer': 'Seen only through Spider Shen’s narrated video call. The conversation owner is Shen; assigning Shen’s actor to his lawyer would be incorrect.',
    'name_officeronmegaphone': 'The explicitly referenced actor is Seattle:Objects/InvisibleActor. No individual officer body is assigned to this megaphone speaker.',
    'bark:Whistleblower radio control': 'Radio replies are attached to communication pylons, with no individual controller body.',
}

GROUP_PROPS = {
    'bark:Grendel resident by the fire barrel': ('a2_grendel_s1', '55270597306364f817002c76', '5522ca55306364340f0016a3', 'CrowdBarrelFire', 1.21),
    'bark:Grendel resident in the large crowd': ('a2_grendel_s1', '552705ee306364f817002c7d', '55c9202e306364c420004b3b', 'CrowdUmbrellaLarge', 2.98),
    'bark:Grendel resident in the second small crowd': ('a2_grendel_s1', '552705bf306364f817002c79', '551dba78306364101f0055ae', 'CrowdUmbrellaMed', 1.00),
    'bark:Grendel resident in the first small crowd': ('a2_grendel_s1', '552705db306364f817002c7b', '5522c9c4306364340f0016a2', 'CrowdUmbrellaMed', .85),
    'bark:Shangri-La waiting woman': ('a2_shangrila_s1', '55c93f733234315019006e65', '55c90e51393165a0100075d0', 'CivilianSittingChair3', 1.19),
}
STYLE_ONLY = ('Painted style reference only. Do not copy this other character’s face, '
              'hair, beard or clothing; use the recovered model and its identity qualifications.')


def main():
    actors = load(OUT / 'actors.json')
    by_id = defaultdict(list)
    for actor in actors:
        by_id[actor['id']].append(actor)
    old_models = load(OUT / 'before/character_models.json')
    briefs = load(DATA / 'portrait_briefs.json')
    original = load(ROOT / 'games/shadowrun/docs/portrait-review-hk/models/index.json')
    modular = load(OUT / 'models/index.json')
    renders = {**original, **modular}
    crowd_models = load(OUT / 'crowd-models.json')
    for r in crowd_models:
        renders[r['renderKey']] = r
    schema = [line.split('~')[0] for line in (OUT / 'charprefabschema.txt').read_text().splitlines()]
    chars = {c['id']: c for c in load(DATA / 'characters.json')['characters']}
    for c in load(OUT / 'lab-cast-before.json'):
        chars.setdefault(c['id'], c)
    profiles = load(DATA / 'portrait_review.json')['profiles']
    source_nodes = load(ROOT / 'games/shadowrun/docs/portrait-review-hk/node-actor-sources.json')
    bark_nodes = load(ROOT / 'games/shadowrun/docs/portrait-review-hk/bark-actor-sources.json')
    notes, recovered_briefs = {}, []

    def rendered(actor, provenance, note):
        raw = actor['model'] or ''
        if not raw or raw.lower().endswith('/invisibleactor'):
            return None
        key = appearance_key(actor) if raw.lower().startswith(('seattle:core/', 'core/')) else raw
        r = renders.get(key, {})
        if not r.get('file') and not key.startswith('appearance:'):
            # The runtime looks up unqualified names in charprefabschema and
            # loads a typed prefab by basename. Never search by human-name similarity.
            matches = [s for s in schema if s.rsplit('/', 1)[-1].lower() == raw.rsplit('/', 1)[-1].lower()]
            if len(matches) == 1:
                key = matches[0]
                r = renders.get(key, {})
        if not r.get('file') or not (ROOT / r['file']).is_file():
            return None
        result = {'model': raw, 'renderKey': key, 'file': r['file'],
                  'referenceFile': r.get('referenceFile', r['file']),
                  'provenance': provenance, 'notes': note,
                  'actors': [actor], 'appearance': actor.get('appearance'),
                  'parts': r.get('parts'), 'resolvedModel': r.get('model', raw)}
        return result

    def dedupe(rows):
        output = {}
        for row in rows:
            if not row:
                continue
            key = row.get('renderKey') or row['file']
            if key not in output:
                output[key] = row
            else:
                seen = {(a['id'], a.get('file')) for a in output[key].get('actors', [])}
                output[key].setdefault('actors', []).extend(a for a in row.get('actors', [])
                    if (a['id'], a.get('file')) not in seen)
        return list(output.values())

    def refresh_modular(row):
        if not (row.get('renderKey') or '').startswith('appearance:'):
            return row
        replacements = []
        for old_actor in row.get('actors', []):
            for a in by_id.get(old_actor['id'], []):
                if a['file'] != old_actor.get('file'):
                    continue
                r = rendered(a, row['provenance'], row.get('notes', ''))
                if r:
                    replacements.append(r)
        updated = dedupe(replacements)
        if len(updated) != 1:
            raise ValueError('Appearance refresh is missing or ambiguous: ' + row['renderKey'])
        return dict(row, **updated[0])

    for bid, brief in briefs.items():
        cid = brief.get('characterId', bid.split('@')[0])
        replacements = {}
        for m in brief.get('sourceModels', []):
            old_ref = m.get('referenceFile', m.get('file'))
            m.update(refresh_modular(m))
            r = renders.get(m.get('renderKey'), {})
            if r.get('file'):
                replacements[old_ref] = r.get('referenceFile', r['file'])
                m.update(file=r['file'], referenceFile=r.get('referenceFile', r['file']))
        for ref in brief.get('refs', []):
            if ref['path'] in replacements:
                ref['path'] = replacements[ref['path']]
        if brief.get('modelRecovery'):
            model_refs = {m.get('referenceFile', m.get('file')) for m in brief.get('sourceModels', [])}
            for i, ref in enumerate(brief.get('refs', [])):
                if ref['path'] not in model_refs and ref['reason'] != STYLE_ONLY:
                    brief['prompt'] = brief['prompt'].replace(f'@img{i+1}: {ref["reason"]}', f'@img{i+1}: {STYLE_ONLY}')
                    ref['reason'] = STYLE_ONLY
        if any(m.get('file') and (ROOT / m['file']).is_file() for m in brief.get('sourceModels', [])):
            continue
        ids = list(brief.get('actorIds', []))
        ids += [a['id'] for m in brief.get('sourceModels', []) for a in m.get('actors', [])]
        note = 'Recovered the scene actor’s original mesh and textures. Modular bodies include their own skin, hair, beard/horns and equipped outfit; the shared base body alone does not identify a person.'
        provenance = 'reviewed-scene-actor'
        if bid in REVIEWED_ACTORS:
            aid, note = REVIEWED_ACTORS[bid]
            ids = [aid]
            provenance = 'actor-interaction-conversation' if bid != 'name_drunkheoismuggler' else 'reviewed-scene-companion'
        if not ids and bid not in REMOTE:
            for key in brief.get('nodeKeys', []) or []:
                n = source_nodes.get(key.split('@')[0], {})
                if n.get('actorId'):
                    ids.append(n['actorId'])
        rows = dedupe([rendered(a, provenance, note) for aid in set(ids) for a in by_id.get(aid, [])])
        if bid == 'name_wallacekoo':
            # The three staged trap mages all use one prefab. The dialogue and
            # registry identify Koo as male, despite the reused female SDU mesh.
            ids = ['563e7a57643661b00e001307', '563e7a5e643661b00e001308', '5654de2b643661f40a003822']
            note = ('Encounter-group reference: all three SDU Trap Mage actors in the Station Run trap use the same HumanFemaleSDU prefab. '
                    'The narration identifies Koo as the male mage in the centre of this group; it does not bind his speaker ID to an individual actor. '
                    'Use this as the group’s hood/armour reference, not proof of his individual face or gender.')
            rows = dedupe([rendered(a, 'encounter-group-reference', note) for aid in ids for a in by_id[aid]])
        if bid in ('name_oldshipinhabitant', 'name_youngshipinhabitant'):
            child = 'Dummy' if bid == 'name_oldshipinhabitant' else 'HumanMaleHomelessJacket'
            key = 'effect:CrowdBarrelFire/' + child
            r = renders[key]
            note = ('The TrashTalk conversation belongs to map interaction 5530558b323431c41a003ff8. '
                    'Its adjacent fire barrel (55305499323431c41a003ff4), 1.41 map units away, instantiates CrowdBarrelFire. '
                    'That effect contains two men and a woman. The ' +
                    ('hooded, grey-bearded' if child == 'Dummy' else 'short-haired, clean-shaven') +
                    ' male mesh is the age-consistent reference for this speaker. This individual assignment is inferred from the narrated age and the visible group, not an actor-ID binding.')
            rows = [dict(r, provenance='scene-effect-and-narrated-age', notes=note, actors=[],
                         propId='55305499323431c41a003ff4', scene='a2_gobbettrust_s1')]
        if bid in GROUP_PROPS:
            scene, anchor, prop, group, distance = GROUP_PROPS[bid]
            individual = group == 'CivilianSittingChair3'
            note = (f'The bark targets map anchor {anchor} in {scene}; the associated effect prop {prop} is {distance:.2f} map units away and instantiates {group}. ' +
                    ('The nearest seated civilian is a female elf. This association is inferred from the LonelyLady anchor and spatial placement, not an actor-ID binding.' if individual else
                     'The source identifies the crowd, but does not identify which member speaks. All people in this effect are available as group references; none is asserted to be the individual speaker.'))
            rows = [dict(r, provenance='scene-prop-proximity' if individual else 'scene-crowd-reference',
                         notes=note, actors=[], propId=prop, anchorId=anchor, scene=scene)
                    for r in crowd_models if r['group'] == group]
        if not rows:
            if bid in REMOTE:
                brief['modelReview'] = {'status': 'no-physical-model', 'notes': REMOTE[bid]}
                notes[cid] = REMOTE[bid]
            continue
        brief['sourceModels'] = rows
        brief['modelReview'] = {'status': 'reference-recovered', 'notes': note,
                                'requiresPortraitReview': bool(brief.get('eligible'))}
        if bid == 'name_smuggler':
            note = ('Verified against the user’s in-game screenshot: shaved sides and tied-back dark hair, clean-shaven face, dark rigger jumpsuit, shoulder straps and gloves. '
                    'Scene appearance s4h6c4 with NPC_HK_Tech_RiggerJumpsuit. The prose describes a thick beard and colourful clothing, which conflict with the visible game model. '
                    'The existing portrait followed the prose; its likeness needs correction against this model.')
            brief['modelReview']['notes'] = note
            for row in rows:
                row['notes'] = note
        # Make the recovered model available AND selected for the next Lab retake.
        # Keep all previous prompt/reference history in the audit snapshot and
        # generation journals, and preserve user-selected portrait files.
        if brief.get('eligible'):
            previous = brief.get('modelRecovery', {})
            brief['modelRecovery'] = {'status': 'awaiting-portrait-review', 'previousPrompt': previous.get('previousPrompt', brief.get('prompt')),
                                      'previousRefs': previous.get('previousRefs', brief.get('refs', []))}
            refs = [{'path': r.get('referenceFile', r['file']), 'reason': 'Recovered original game model. Match its visible appearance; see source notes for any group or identity uncertainty.'} for r in rows]
            refs += [dict(r, reason=STYLE_ONLY) for r in brief.get('refs', [])
                     if r['path'] not in {x['path'] for x in refs}][:2]
            brief['refs'] = refs
            brief['prompt'] = (f'Paint one close head-and-shoulders portrait of {brief.get("label", brief["name"])} for Shadowrun: Hong Kong. '
                               'Use the recovered model reference(s) for visible face, hair, clothing and equipment. '
                               f'Source qualification: {note}\n'
                               'Keep the character’s established identity, expression and narrative role. Where earlier painted portraits conflict with a confirmed individual model, correct the painted likeness. '
                               'A group reference establishes costume only; preserve the narrated individual identity when its face is not identified.\n' +
                               '\n'.join(f'@img{i+1}: {r["reason"]}' for i, r in enumerate(refs)) +
                               '\nMatch the game’s painted portrait technique. One person, full head and shoulders, no T-pose, extra people, text, borders or watermark.')
        recovered_briefs.append(bid)
        notes[cid] = brief['modelReview']['notes']

    # Recompute newly recovered profiles from current sources, since inherited
    # gear can split one formerly shared base-body reference into several looks.
    result = {cid: rows for cid, rows in load(DATA / 'character_models.json').items()
              if cid in old_models}
    scoped = defaultdict(list)
    for bid, brief in briefs.items():
        cid = brief.get('characterId', bid.split('@')[0])
        for m in brief.get('sourceModels', []):
            if m.get('file') and (ROOT / m['file']).is_file():
                scoped[cid].append(dict(m, briefId=bid, label=brief.get('label', brief['name']),
                                        notes=brief.get('modelReview', {}).get('notes', m.get('notes', ''))))
    result.update(scoped)
    for cid, c in chars.items():
        if cid in result or cid in REMOTE:
            continue
        review = profiles.get(cid, {})
        if review.get('status') in ('written-source', 'not-a-person') or cid == 'narrator':
            continue
        names = {norm(c['name'])}
        names.update(norm(l.get('sourceSpeaker', {}).get('name')) for l in c.get('lines', []))
        names -= {'', 'newactor', 'player0', 'player1', 'player2', 'player3', 'narrator', 'talker'}
        matching = [a for a in actors if a['model'] and
                    (norm(a['name']) in names or c.get('portrait') and norm(a.get('portrait')) == norm(c['portrait']))]
        # Exact source names/portraits still need the correct encounter when one is recorded.
        scene_matches = [a for a in matching if any(l.get('cn', '').lower().startswith(a['scene']) for l in c.get('lines', []))]
        if scene_matches:
            matching = scene_matches
        if c.get('barks'):
            ids = {aid for key, _ in c['barks'] for source in bark_nodes.get(key.split('@')[0], [])
                   if not source.get('characterId') or source['characterId'] == cid
                   for aid in source.get('actorIds', [])}
            matching.extend(a for aid in ids for a in by_id.get(aid, []) if a['model'])
        if cid == 'name_chorusofservitors':
            matching = [a for a in actors if a['scene'] == 'a3_showdown_s2'
                        and 'Servitor' in (a.get('label') or '') and a['name'] != 'DO NOT USE']
        rows = dedupe([rendered(a, 'source-name-or-portrait',
                     'Linked by the source actor name or original portrait, scoped to the character’s conversations when available. '
                     'These are original installed meshes/textures, including the actor’s own modular appearance.') for a in matching])
        if rows:
            result[cid] = [dict(r, label=c['name']) for r in rows]
            if cid == 'name_chorusofservitors':
                for r in result[cid]:
                    r.update(provenance='encounter-group-reference', notes='The narration explicitly identifies the servitor creatures as a chorus. The queen’s chamber places ranged and melee servitor actors using these two original creature models; no single humanoid face represents the chorus.')
    save(DATA / 'portrait_briefs.json', briefs)
    save(DATA / 'character_models.json', result)
    save(OUT / 'render-index.json', renders)
    report = []
    for cid, c in chars.items():
        rows = result.get(cid, [])
        review = profiles.get(cid, {})
        reason = notes.get(cid) or REMOTE.get(cid) or (rows[0].get('notes') if rows else '') or review.get('reason', '')
        if rows:
            status = 'already-available' if cid in old_models else 'recovered'
        elif cid in REMOTE:
            status = 'no-physical-model'
        elif review.get('status') == 'written-source' or c.get('screenSpeaker'):
            status = 'written-source'
        elif cid == 'narrator' or not c.get('lines') and not c.get('barks'):
            status = 'no-individual-speaker'
        elif cid == 'bark:Unknown':
            status = 'runtime-speaker'
            reason = 'This bucket contains runtime/placeholder targets, not one person. Player-slot and Triggering Actor barks do not define a fixed body; source attribution is tracked separately.'
        elif review.get('status') in ('device', 'not-a-person', 'non-humanoid'):
            status = review['status']
        else:
            status = 'needs-investigation'
        report.append({'characterId': cid, 'name': c['name'], 'status': status,
                       'wasMissing': cid not in old_models, 'reason': reason,
                       'models': rows, 'hasNativePortrait': bool(c.get('portraitFile'))})
    before_briefs = load(OUT / 'before/portrait_briefs.json')
    recovered_briefs = [bid for bid, b in briefs.items() if any(m.get('file') for m in b.get('sourceModels', []))
                        and not any(m.get('file') for m in before_briefs.get(bid, {}).get('sourceModels', []))]
    audit = {'checkedAtUTC': datetime.now(timezone.utc).isoformat(),
             'scope': 'All character records plus all currently visible Voice Lab profiles in both HK campaigns.',
             'actorsScanned': len(actors), 'counts': dict(Counter(r['status'] for r in report)),
             'recoveredBriefs': recovered_briefs, 'profiles': report}
    save(DATA / 'character_model_audit.json', audit)
    save(OUT / 'audit.json', audit)
    print(audit['counts'])
    print('Recovered briefs:', len(recovered_briefs))
    for r in report:
        if r['status'] == 'needs-investigation':
            print('UNRESOLVED', r['characterId'], r['name'])


if __name__ == '__main__':
    main()
