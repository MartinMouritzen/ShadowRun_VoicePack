import importlib.util
import json
import os
import tempfile
import unittest


PATH = os.path.join(os.path.dirname(__file__), "build_dialogue_context.py")
SPEC = importlib.util.spec_from_file_location("build_dialogue_context", PATH)
CONTEXT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CONTEXT)


def vi(value):
    out = bytearray()
    while value > 0x7F:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


def vfield(number, value):
    return vi(number << 3) + vi(value)


def bfield(number, value):
    value = value.encode() if isinstance(value, str) else value
    return vi((number << 3) | 2) + vi(len(value)) + value


def node(uid, index, text, links=()):
    result = bfield(1, bfield(1, uid)) + vfield(2, index) + bfield(4, text)
    for destination, choice in links:
        link = (bfield(1, choice) if choice is not None else b"") + vfield(4, destination)
        result += bfield(5, link)
    return result


class DialogueContextTests(unittest.TestCase):
    def test_next_index_choices_and_silent_control_nodes(self):
        convo = "0123456789abcdef01234567"
        blob = bfield(1, bfield(1, convo))
        blob += bfield(3, node("111111111111111111111111", 0, "Opening.", [(1, None)]))
        blob += bfield(3, node("222222222222222222222222", 1, "", [(2, "Ask why.")]))
        blob += bfield(3, node("333333333333333333333333", 2, "Answer."))

        with tempfile.TemporaryDirectory() as root:
            convos = os.path.join(root, "Pack", "data", "convos")
            data = os.path.join(root, "data")
            os.makedirs(convos)
            os.makedirs(data)
            with open(os.path.join(convos, f"{convo}.convo.bytes"), "wb") as handle:
                handle.write(blob)
            with open(os.path.join(data, "characters.json"), "w", encoding="utf-8") as handle:
                json.dump({"characters": [{"id": "speaker", "name": "Speaker", "lines": [
                    {"c": convo, "n": 0}, {"c": convo, "n": 2}
                ]}]}, handle)

            nodes, context = CONTEXT.build(root, data, ["Pack"])
            opening, answer = f"{convo}_0", f"{convo}_2"
            choice = context[opening]["next"][0]
            self.assertEqual("Ask why.", nodes[choice]["t"])
            self.assertEqual("player", nodes[choice]["who"])
            self.assertEqual([choice], context[answer]["prev"])
            self.assertEqual([answer], context[choice]["next"])
            self.assertNotIn(f"{convo}_1", nodes)


if __name__ == "__main__":
    unittest.main()
