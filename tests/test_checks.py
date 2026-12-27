import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from pathmatrix.checks import SAMPLE, validate


def vmaf_report(numbers):
    return json.dumps({"frames": [{"frameNum": n} for n in numbers]}).encode()


def archive_bytes(name="sample.txt", contents=SAMPLE, *, extra=False, link=False):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as archive:
        member = tarfile.TarInfo(name)
        if link:
            member.type = tarfile.SYMTYPE
            member.linkname = "other.txt"
            archive.addfile(member)
        else:
            member.size = len(contents)
            archive.addfile(member, io.BytesIO(contents))
        if extra:
            archive.addfile(tarfile.TarInfo("extra.txt"))
    return buf.getvalue()


class OutputChecks(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "отчёт 🎬"

    def check(self, name, data, expected=None):
        self.output.write_bytes(data)
        self.assertEqual(validate(self.output, name), expected)

    def test_exact_sample(self):
        self.check("sample", SAMPLE)
        self.check("sample", SAMPLE[:-1] + b"!", "sample_mismatch")
        self.check("nonempty", b"", "empty_output")
        self.assertEqual(validate(self.output, "unknown"), "unknown_check")

    def test_missing_file_does_not_disclose_path(self):
        self.assertEqual(validate(self.output, "vmaf"), "unreadable_output")

    def test_size_limits(self):
        data = b"x" * (1024 * 1024 + 1)
        self.check("nonempty", data)
        for check in ("sample", "vmaf", "psnr", "tar"):
            with self.subTest(check=check):
                self.check(check, data, "output_too_large")

    def test_vmaf_structure(self):
        self.check("vmaf", vmaf_report(range(6)))
        for data in (b"[]", b"{}", b'{"frames":123}', vmaf_report(range(5))):
            self.check("vmaf", data, "invalid_frame_count")
        for second in (0, 1.0, True, None, "1"):
            self.check("vmaf", vmaf_report([0, second, 2, 3, 4, 5]), "invalid_frame_sequence")

    def test_vmaf_parse_errors(self):
        for data in (b"\xff", b"{", b'{"metric":NaN}'):
            self.check("vmaf", data, "invalid_json")

    def test_vmaf_nesting_has_a_version_independent_verdict(self):
        self.check("vmaf", b"[" * 64 + b"]" * 64, "invalid_frame_count")
        for levels in (65, 1500):
            self.check("vmaf", b"[" * levels + b"]" * levels, "json_nesting_limit")
        report = json.loads(vmaf_report(range(6)))
        report["note"] = "[" * 100
        self.check("vmaf", json.dumps(report).encode())

    def test_psnr_rows(self):
        data = b"".join(b"n:%d mse_avg:0.00 psnr_avg:inf\r\n" % n for n in range(1, 7))
        self.check("psnr", data)
        self.check("psnr", data[:-2])
        self.check("psnr", data + b"n:7\n", "invalid_frame_count")
        self.check("psnr", data.replace(b"n:3", b"n:2"), "invalid_psnr_row")
        self.check("psnr", b"n:1\n" * 6, "invalid_psnr_row")

    def test_tar_requires_one_regular_sample(self):
        self.check("tar", archive_bytes())
        self.check("tar", archive_bytes("nested/sample.txt"), "unexpected_tar_member")
        self.check("tar", archive_bytes(link=True), "unexpected_tar_member")
        self.check("tar", archive_bytes(extra=True), "invalid_tar_tail")
        self.check("tar", archive_bytes(contents=SAMPLE[::-1]), "sample_mismatch")
        self.check("tar", archive_bytes(contents=b""), "sample_mismatch")
        self.assertEqual(list(self.output.parent.iterdir()), [self.output])

    def test_corrupt_tar(self):
        self.check("tar", b"bad", "invalid_tar")
        self.check("tar", b"x" * 1024, "invalid_tar")
        self.check("tar", archive_bytes()[:1024], "invalid_tar_tail")


if __name__ == "__main__":
    unittest.main()
