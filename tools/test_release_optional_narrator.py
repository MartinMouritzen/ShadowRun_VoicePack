"""Published-main compatibility, exact character reuse and isolated release packaging."""
import hashlib
import json
from pathlib import Path
import unittest
import zipfile
import test_optional_narrator_pack as fixtures
import release_optional_narrator as release


class PublishedNarratorTests(unittest.TestCase):
    write = staticmethod(fixtures.OptionalNarratorPackTests.write)
    encode = staticmethod(fixtures.OptionalNarratorPackTests.encode)
    save_main = fixtures.OptionalNarratorPackTests.save_main

    def setUp(self):
        fixtures.OptionalNarratorPackTests.setUp(self)
        self.reference = self.repo / 'published'
        self.reference.mkdir()
        self.bindings['sourceSlots'] = {
            'cv_1': [{'bucket': 'narrator', 'key': 'cv_1~g0'}, {'bucket': 'npc', 'key': 'cv_1'}],
            'bark_story': [{'bucket': 'narrator', 'key': k} for k in self.bindings['lines']['bark_story']],
            'cv_2#human': [{'bucket': 'narrator', 'key': 'cv_2#human'}],
            'cv_2#elf': [{'bucket': 'narrator', 'key': 'cv_2#elf'}],
        }
        self.save_bindings()
        self.save_reference()
        plugin = self.repo / 'games/shadowrun/plugin/SRRVoices/bin/SRRVoices.dll'
        plugin.parent.mkdir(parents=True)
        plugin.write_bytes(b'test-plugin')

    def save_bindings(self):
        self.write(self.data / 'runtime_bindings.json', self.bindings)
        self.project.bindings = self.bindings

    def save_reference(self, lines=None):
        lines = self.main if lines is None else lines
        self.write(self.reference / 'voicepack.json', {'game': 'srr-hk', 'lines': lines})
        (self.reference / 'voicepack.index').write_text('\n'.join(k+'\t'+'\t'.join(v) for k,v in lines.items())+'\n')
        self.write(self.reference / 'archive-members.json', [
            {'name': release.PREFIX+'voicepack/'+c, 'size': 12} for c in {c for seq in lines.values() for c in seq}])

    def test_release_preserves_character_recasts_and_packages_plugin(self):
        main = dict(self.main, cv_1=['clips/narrator.ogg', 'clips/published-character.ogg'])
        self.save_reference(main)
        before = (self.reference / 'voicepack.index').read_bytes()
        out = self.repo / 'release.zip'
        report = release.build(self.project, self.reference, out, self.encode)
        self.assertTrue(report['complete'])
        self.assertEqual(before, (self.reference / 'voicepack.index').read_bytes())
        with zipfile.ZipFile(out) as z:
            self.assertIsNone(z.testzip())
            self.assertIn(release.PREFIX+'SRRVoices.dll', z.namelist())
            self.assertNotIn(release.PREFIX+'voicepack/voicepack.index', z.namelist())
            index = z.read(release.PREFIX+'voicepack/narrator/narrator.index').decode()
            self.assertIn('cv_1\t0\tclips/narrator.ogg\t', index)
            self.assertNotIn('published-character', index)

    def test_missing_whole_narration_is_guarded_by_exact_main_hash(self):
        main = {k:v for k,v in self.main.items() if k != 'cv_2#elf'}
        self.save_reference(main)
        report = release.build(self.project, self.reference, encoder=self.encode)
        self.assertEqual(1, report['addedRuntimeLines'])
        index = (self.project.output.parent/'release/narrator.index').read_text()
        self.assertIn('cv_2#elf\t+\t'+release.addon.digest(self.reference/'voicepack.index')+'\t', index)

    def test_reject_changed_narrator_slot_or_absent_archive_audio(self):
        self.save_reference(dict(self.main, cv_1=['clips/different-speaker.ogg','clips/character.ogg']))
        with self.assertRaisesRegex(ValueError, 'ownership'):
            release.plan(self.project, self.reference)
        self.save_reference()
        self.write(self.reference/'archive-members.json', [])
        with self.assertRaisesRegex(ValueError, 'missing a referenced clip'):
            release.plan(self.project, self.reference)

    def variant_fixture(self, words='You are human.'):
        self.write(self.source/'characters.json', {'characters':[{'id':'npc','lines':[{'c':'cv','n':1,'t':'{{GM}}She looks up.{{/GM}} You are human.'}]}]})
        self.write(self.source/'line_segments.json', {'cv_1':[{'who':'gm','t':'She looks up.'},{'who':'char','t':'You are human.'}]})
        self.write(self.source/'variants.json', {'segments':{'cv_1':{'v':{'human':words}}}})
        self.bindings['sourceFingerprints']['characters.json'] = release.addon.digest(self.source/'characters.json')
        self.bindings['lines']['cv_1#human'] = self.bindings['lines'].pop('cv_1')
        self.bindings['sourceSlots']['cv_1#human'] = self.bindings['sourceSlots'].pop('cv_1')
        self.bindings['sourceSlots']['cv_1#human'][1]['key'] = 'cv_1#human'
        source = 'npc/takes/legacy.mp3'
        path = self.repo/'games/shadowrun/app/audio/hk'/source
        path.parent.mkdir(parents=True);path.write_bytes(b'original speech')
        self.write(self.source/'takes.json', {'npc':{'cv_1':{'selected':source,'takes':[{'file':source,'voiceId':'original'}]}}})
        self.main['cv_1'][1] = 'clips/'+hashlib.sha1(source.encode()).hexdigest()[:16]+'.ogg'
        config = self.repo/'games/srr-hk/game.json';config.parent.mkdir()
        self.write(config, {'lineKeyPad':0,'textFormat':'gm-tags'})
        self.save_bindings();self.save_main();self.save_reference()

    def test_explicit_variant_reuses_only_verified_identical_character_words(self):
        self.variant_fixture()
        report, _, plans = release.plan(self.project, self.reference)
        self.assertEqual(1, len(report['verifiedCharacterReuses']))
        self.assertEqual('+', next(p for p in plans if p['key']=='cv_1#human')['mode'])
        self.write(self.source/'variants.json', {'segments':{'cv_1':{'v':{'human':'You are an elf.'}}}})
        with self.assertRaisesRegex(ValueError, 'words do not match'):
            release.plan(self.project, self.reference)

    def test_wrong_selected_character_file_is_rejected(self):
        self.variant_fixture()
        self.write(self.source/'takes.json', {})
        with self.assertRaisesRegex(ValueError, 'Cannot verify'):
            release.plan(self.project, self.reference)

    def fallback_fixture(self, generic='You are human.'):
        self.write(self.source/'characters.json', {'characters':[{'id':'narrator','lines':[{'c':'cv','n':2,'t':generic}]}]})
        self.bindings['sourceFingerprints']['characters.json'] = release.addon.digest(self.source/'characters.json')
        self.main['cv_2'] = ['clips/generic.ogg']
        self.save_bindings();self.save_main();self.save_reference()

    def test_published_generic_fallback_gets_the_new_narrator(self):
        words = release.words(release.addon.PlanIndex(str(self.data), self.project.config).snapshot().texts('narrator')['cv_2#elf'])
        self.fallback_fixture(words)
        report = release.build(self.project, self.reference, encoder=self.encode)
        self.assertEqual(1, report['genericFallbackLines'])
        rows = [r.split('\t') for r in (self.project.output.parent/'release/narrator.index').read_text().splitlines()]
        clip = {r[0]: r[-1] for r in rows}
        self.assertEqual(clip['cv_2#elf'], clip['cv_2'])
        self.assertNotEqual(clip['cv_2#human'], clip['cv_2'])

    def test_generic_fallback_with_other_words_is_never_guessed(self):
        self.fallback_fixture('You are something else.')
        with self.assertRaisesRegex(ValueError, 'needs its own narrator take'):
            release.plan(self.project, self.reference)


class SpeakerRouteTests(unittest.TestCase):
    def routes(self, text, ids=('m', 'f'), declared=None):
        document = {'segments': {'cv_1~g0': {'v': {i: 'x' for i in ids}}}, 'routes': declared or {}}
        return release.speaker_routes.with_speaker_routes(document, [{'lines': [{'c': 'cv', 'n': 1, 't': text}]}])

    def test_only_words_about_the_speaker_are_routed(self):
        self.assertEqual({'cv_1': {'f': {'$(s.he)': 'she'}, 'm': {'$(s.he)': 'he'}}},
                         self.routes('{{GM}}$+(s.hisher) eyes widen.{{/GM}} Hello $(l.name).'))
        self.assertEqual({}, self.routes('Hello, $(l.freund).'))
        self.assertEqual({'cv_1': {'x': {'a': 'b'}}}, self.routes('$(s.he) nods.', declared={'cv_1': {'x': {'a': 'b'}}}))

    def test_line_about_both_people_must_be_declared(self):
        with self.assertRaisesRegex(ValueError, 'share one line'):
            self.routes('$(s.he) looks at you, $(l.freund).')


# Avoid running the imported suite again. Only these release-specific checks run here.
if __name__ == '__main__':
    suite = unittest.TestSuite(case(name) for case in (PublishedNarratorTests, SpeakerRouteTests)
                               for name in case.__dict__ if name.startswith('test_'))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(not result.wasSuccessful())
