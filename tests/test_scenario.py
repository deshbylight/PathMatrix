"""Verify the bundled cases and the v1 trusted scenario format."""

import json
from pathlib import Path
import tempfile
import unittest

from pathmatrix.scenario import load


ROOT = Path(__file__).resolve().parents[1]
SIMPLE = """\
version = 1
values = ["report", "my report"]
[[scenarios]]
name = "writer"
program = "example"
suffix = ".txt"
check = "nonempty"
args = ["{output}"]
"""


class ExampleTests(unittest.TestCase):
    def test_ffmpeg_recreates_original_arguments(self):
        baseline = ROOT / "docs" / "cases" / "ffmpeg-path-tests.json"
        data = json.loads(baseline.read_text(encoding="utf-8-sig"))
        raw = data["inputs"]
        scenarios = load(ROOT / "examples" / "ffmpeg.toml")
        self.assertEqual([s.name for s in scenarios], ["libvmaf", "psnr"])
        self.assertEqual([s.check for s in scenarios], ["vmaf", "psnr"])
        for scenario, graph in zip(scenarios, raw["filtergraphs"], strict=True):
            expected = tuple(
                arg.replace("<source>", raw["source"])
                .replace("<filtergraph>", graph)
                .replace("<filename>", "{output}")
                for arg in raw["argv"]
            )
            self.assertEqual((scenario.program, *scenario.args), expected)
            rows = [r for r in data["main_runs"] if r["filter"] == scenario.name]
            self.assertEqual(scenario.values, tuple(dict.fromkeys(r["value"] for r in rows)))
            for row in rows:
                stem = row["value"] if row["changed"] == "output_filename" else "report"
                self.assertEqual(stem + scenario.suffix, row["expected_file"])
            self.assertFalse(scenario.fixture)

    def test_tar_synthetic_input(self):
        scenario, = load(ROOT / "examples" / "tar.toml")
        self.assertEqual(scenario.check, "tar")
        self.assertTrue(scenario.fixture)
        self.assertEqual(scenario.args, ("-c", "-f", "{output}", "sample.txt"))
        self.assertEqual(len(scenario.values), 7)
        self.assertEqual(scenario.values[-1], "Ā")


class ConfigTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "private-token.toml"

    def parse(self, text):
        self.path.write_text(text, encoding="utf-8")
        return load(self.path)

    def test_simple_utf8_bom_and_flag(self):
        item, = self.parse("\ufeff" + SIMPLE.replace("{output}", "--out={output}"))
        self.assertEqual(item.args, ("--out={output}",))
        self.assertEqual(item.timeout, 15)
        self.assertEqual(item.values, ("report", "my report"))
        self.assertFalse(item.fixture)

    def test_reject_unsafe_names(self):
        for stem in [
            "", ".", "..", "a.", "a ", "CON.txt", "aux", "NUL .tar", "LPT²",
            "COM1", "CONOUT$", "D:report", "/", r"..\secret", "a'b", "a,b",
            "a[0]", "a;b", "a\nb", "a\0b", "-o", "report",
        ]:
            with self.subTest(stem=stem), self.assertRaises(ValueError):
                self.parse(SIMPLE.replace('"my report"', json.dumps(stem, ensure_ascii=False)))

    def test_reject_invalid_placeholders(self):
        for args in [
            [], [1], ["{input}"], ["{output}", "{output}"], ["--out={output}.log"],
            ["/tmp/{output}"], [r"..\{output}"], ["C:{output}"], ["{{output}}"],
            ["--log=../{output}"], ["f=log_path='../{output}'"],
            ["x=stats_file='{output}'/other"], ["{output}", "{unknown}"],
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.parse(SIMPLE.replace('["{output}"]', json.dumps(args)))

    def test_reject_schema_errors(self):
        for config in [
            "", SIMPLE.replace("version = 1", "version = true"),
            SIMPLE.replace("version = 1", "version = 2"),
            SIMPLE.replace("report", "alternative"), SIMPLE.replace("nonempty", "unknown"),
            SIMPLE.replace('"nonempty"', '["vmaf"]'), SIMPLE.replace(".txt", ".txt/../file"),
            SIMPLE.replace(".txt", "txt"), SIMPLE.replace("example", "example.cmd"),
            SIMPLE + "extra = 1\n", "extra = true\n" + SIMPLE,
            SIMPLE + "fixture = 1\n", "timeout = 0\n" + SIMPLE,
            "timeout = true\n" + SIMPLE, "timeout = 301\n" + SIMPLE,
            SIMPLE + SIMPLE[SIMPLE.index("[[scenarios]]"):],
            SIMPLE.replace("my report", "Sample") + "fixture = true\n",
        ]:
            with self.subTest(config=config), self.assertRaises(ValueError):
                self.parse(config)

    def test_errors_do_not_echo_path_or_input(self):
        for content in [None, b"\xff", b"private-token = \n", b"a" * 131073]:
            if content is not None:
                self.path.write_bytes(content)
            with self.assertRaises(ValueError) as caught:
                load(self.path)
            self.assertNotIn("private-token", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
