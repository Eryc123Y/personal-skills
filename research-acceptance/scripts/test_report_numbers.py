"""Regression tests for the report generator. Only synthetic fixtures are written."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import report_numbers as rn


class TestNumbers(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.raw = self.root / "raw.json"
        self.out = self.root / "generated"
        self.raw.write_bytes(b'{"a":{"ref":0.5,"method":0.6},"b":{"ref":0,"method":0.25}}')
        self.spec = {
            "sources": {"raw.json": rn.digest(self.raw.read_bytes())},
            "groups": {"clips": ["b", "a"]},
            "fields": {
                "gain": {"source": "raw.json", "unit": "RGB", "group": "clips",
                         "path": ["ref"], "minus": ["method"]},
                "full": {"source": "raw.json", "unit": "RGB", "path": ["b", "method"]},
            },
            "outputs": {"report.md": "Gain {{gain:3}}", "table.csv": "gain\n{{gain:3}}\n",
                        "facts.json": '{"full":{{full}},"gain":{{gain}}}'},
        }

    def build(self):
        return rn.build(json.dumps(self.spec).encode(), self.root)

    def test_paired_sign_zero_and_single_rounding(self):
        data = self.build()
        self.assertEqual(data["report.md"], b"Gain -0.175")
        self.assertEqual(data["table.csv"], b"gain\n-0.175\n")
        self.assertEqual(json.loads(data["facts.json"]), {"full": 0.25, "gain": -0.175})
        self.assertEqual(json.loads(data["numbers.lock.json"])["fields"]["gain"]["n"], 2)
        self.assertEqual(data, self.build())

    def test_synthetic_source_change_propagates_only_to_dependent_fields(self):
        original = self.build()
        self.raw.write_bytes(self.raw.read_bytes().replace(b'"ref":0.5', b'"ref":0.9'))
        self.spec["sources"]["raw.json"] = rn.digest(self.raw.read_bytes())
        changed = self.build()
        self.assertEqual(changed["report.md"], b"Gain 0.025")
        self.assertEqual(changed["table.csv"], b"gain\n0.025\n")
        self.assertEqual(json.loads(changed["facts.json"])["gain"], 0.025)
        before, after = [json.loads(x["numbers.lock.json"])["fields"]
                         for x in (original, changed)]
        self.assertEqual(before["full"], after["full"])
        self.assertEqual(after["gain"]["value"], "0.025")

    def test_changed_source(self):
        self.raw.write_bytes(self.raw.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.build()

    def test_invalid_observations(self):
        for v in ("null", "true", '"0"', "NaN", "Infinity", "0, \"method\":1"):
            with self.subTest(v=v), self.assertRaises(ValueError):
                self.raw.write_text('{"a":{"ref":0,"method":%s},"b":{"ref":0,"method":0}}' % v)
                self.spec["sources"]["raw.json"] = rn.digest(self.raw.read_bytes())
                self.build()

    def test_denominator(self):
        for group in ([], ["a"], ["a", "b", "b"], ["b", "c"]):
            with self.subTest(group=group), self.assertRaises(ValueError):
                self.spec["groups"]["clips"] = group
                self.build()

    def test_template_and_path(self):
        for name, template in (("report.md", "{{gain:3}} 0.9"), ("report.md", "{{gain:3}} 9"),
                               ("report.md", "{{typo}}"), ("../escape.md", "{{gain}}"),
                               ("x.json", '{"g":{{gain}},"g":{{gain}}}')):
            with self.subTest(name=name, template=template), self.assertRaises((ValueError, KeyError)):
                self.spec["outputs"][name] = template
                try:
                    self.build()
                finally:
                    del self.spec["outputs"][name]

    def test_final_edited_cells_labels_and_omissions(self):
        data = self.build()
        self.out.mkdir()
        for name, contents in data.items():
            (self.out / name).write_bytes(contents)
        rn.verify(data, self.out)
        for name in data:
            path = self.out / name
            with self.subTest(name=name), self.assertRaises(ValueError):
                path.write_bytes(data[name].replace(b"-0.175", b"+0.175"))
                rn.verify(data, self.out)
            path.write_bytes(data[name])
        (self.out / "report.md").write_bytes(b"Error -0.175")
        with self.assertRaises(ValueError):
            rn.verify(data, self.out)
        (self.out / "report.md").unlink()
        with self.assertRaises(ValueError):
            rn.verify(data, self.out)

    def test_cli_no_overwrite_and_read_only_check(self):
        path = self.root / "spec.json"
        path.write_text(json.dumps(self.spec))
        for mode, code in (("check", 1), ("build", 0), ("check", 0), ("build", 1)):
            cmd = [sys.executable, "-B", "-O", rn.__file__, mode, path, self.root, self.out]
            proc = subprocess.run(cmd, capture_output=True)
            self.assertEqual(proc.returncode, code, proc.stderr)
            self.assertIn(b"BLOCK" if code else b"PASS", proc.stderr + proc.stdout)


if __name__ == "__main__":
    unittest.main()
