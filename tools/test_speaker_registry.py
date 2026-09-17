import os
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))

from speaker_registry import resolve_node_actor, resolve_registry_actor, decode_node_source
from extract_bark_speakers import fields, text


def normalize(text):
    return "".join(c.lower() for c in (text or "") if c.isalnum())


class SpeakerRegistryTests(unittest.TestCase):
    def setUp(self):
        self.actors = {
            "gobbet-actor": {"name": "Gobbet", "portrait": "npc_orkFemale_Gobbet"},
            "is0bel-actor": {"name": "Is0bel", "portrait": "npc_dwarfFemale_Is0bel"},
            "explicit-actor": {"name": "Explicit", "portrait": None},
        }
        self.registry = {
            "young-ork": {"name": "Young Ork", "portrait": "npc_orkFemale_Gobbet"},
            "is0bel": {"name": "Is0bel", "portrait": "npc_dwarfFemale_Is0bel"},
            "terminal": {"name": "Terminal", "portrait": None},
        }

    def test_portrait_resolves_alias_to_existing_actor(self):
        self.assertEqual(
            "gobbet-actor",
            resolve_registry_actor("young-ork", self.registry, self.actors, normalize),
        )

    def test_explicit_reference_wins_over_field_15(self):
        actor, provenance = resolve_node_actor(
            "explicit-actor", None, None, "is0bel", self.actors, lambda tag: None,
            self.registry, normalize)
        self.assertEqual(("explicit-actor", "source-ref"), (actor, provenance))

    def test_explicit_tag_wins_over_field_15(self):
        actor, provenance = resolve_node_actor(
            None, "crew", None, "is0bel", self.actors, lambda tag: "gobbet-actor",
            self.registry, normalize)
        self.assertEqual(("gobbet-actor", "source-tag"), (actor, provenance))

    def test_actorless_node_uses_field_15(self):
        actor, provenance = resolve_node_actor(
            None, None, None, "is0bel", self.actors, lambda tag: None,
            self.registry, normalize)
        self.assertEqual(("is0bel-actor", "speaker-registry"), (actor, provenance))

    def test_field_15_is_active_without_field_14(self):
        self.assertEqual(
            ("gobbet-actor", "speaker-registry"),
            resolve_node_actor(None, None, None, "young-ork", self.actors, lambda tag: None,
                               self.registry, normalize))

    def test_embedded_speaker_is_a_record_not_an_enable_flag(self):
        self.assertEqual(("is0bel-actor", "embedded-speaker"),
            resolve_node_actor(None, None, self.registry["is0bel"], None, self.actors,
                               lambda tag: None, self.registry, normalize))

    def test_registry_id_takes_priority_over_embedded_record(self):
        self.assertEqual(("gobbet-actor", "speaker-registry"),
            resolve_node_actor(None, None, self.registry["is0bel"], "young-ork", self.actors,
                               lambda tag: None, self.registry, normalize))

    def test_unresolved_scene_source_does_not_enable_registry_fallback(self):
        self.assertEqual((None, "unresolved-source-ref"),
            resolve_node_actor("missing", None, None, "young-ork", self.actors,
                               lambda tag: None, self.registry, normalize))

    def test_unmatched_device_record_falls_through(self):
        self.assertEqual(
            (None, "speaker-registry"),
            resolve_node_actor(None, None, None, "terminal", self.actors, lambda tag: None,
                               self.registry, normalize),
        )

    def test_duplicate_instances_of_one_identity_are_allowed(self):
        actors = dict(self.actors)
        actors["gobbet-second-instance"] = {
            "name": "Gobbet", "portrait": "npc_orkFemale_Gobbet"
        }
        self.assertIn(
            resolve_registry_actor("young-ork", self.registry, actors, normalize),
            {"gobbet-actor", "gobbet-second-instance"},
        )

    def test_ambiguous_portrait_between_distinct_identities_is_rejected(self):
        actors = dict(self.actors)
        actors["gobbet-double"] = {"name": "Gobbet Double", "portrait": "npc_orkFemale_Gobbet"}
        self.assertIsNone(resolve_registry_actor("young-ork", self.registry, actors, normalize))

    def test_actual_docks_wire_records_select_gobbet_and_respect_adjacent_actors(self):
        fixture = json.loads((Path(__file__).parent / 'fixtures/hk_docks_speaker_sources.json').read_text())
        registry = {r['registryId']: r['registry'] for r in fixture.values()}
        actors = {**self.actors,
                  fixture['30']['sceneActorRef']: self.actors['is0bel-actor'],
                  'troll': {'name': 'Husky Troll', 'portrait': registry[fixture['32']['registryId']]['portrait']}}
        for number, expected in [('30', fixture['30']['sceneActorRef']), ('31', 'gobbet-actor'), ('32', 'troll')]:
            with self.subTest(node=number):
                source = decode_node_source(bytes.fromhex(fixture[number]['sourceFieldsHex']), fields, text)
                found, _ = resolve_node_actor(*source, actors, lambda tag: None, registry, normalize)
                self.assertEqual(expected, found)

    def test_wire_field_14_decodes_embedded_record(self):
        # field 14 -> ConversationSpeaker {field 2: 'Is0bel'}, with no registry ID.
        source = decode_node_source(b'\x72\x08\x12\x06Is0bel', fields, text)
        self.assertEqual('Is0bel', source[2]['name'])
        self.assertEqual(('is0bel-actor', 'embedded-speaker'),
                         resolve_node_actor(*source, self.actors, lambda tag: None, self.registry, normalize))

    def test_empty_scene_reference_still_shadows_registry_id(self):
        source = decode_node_source(b'\x62\x00\x7a\x09young-ork', fields, text)
        self.assertEqual('', source[0])
        self.assertEqual((None, 'unresolved-source-ref'),
                         resolve_node_actor(*source, self.actors, lambda tag: None, self.registry, normalize))


if __name__ == "__main__":
    unittest.main()
