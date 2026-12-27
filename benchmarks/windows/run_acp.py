"""Run a controlled ANSI-decoding experiment on Windows. No system settings are changed."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CLI = HERE.parents[1] / "pm.py"
MANIFEST = """<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
<assemblyIdentity name="PathMatrix.Probe" version="1.0.0.0" type="win32" />
<application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings>
<activeCodePage xmlns="http://schemas.microsoft.com/SMI/2019/WindowsSettings">{setting}</activeCodePage>
</windowsSettings></application></assembly>
"""
SPEC = """version = 1
values = ["report", "my report", "café", "отчёт"]
[[scenarios]]
name = "acp-probe"
program = {program}
args = ["{{output}}"]
suffix = ".txt"
check = "sample"
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="a NEW directory")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Windows is required")
    csc = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    if not csc.is_file():
        parser.error("64-bit .NET Framework compiler not found")
    dest = args.destination.resolve()
    dest.mkdir()
    for setting in ("default", "en-US", "UTF-8"):
        with tempfile.TemporaryDirectory(prefix="pm-acp-") as work:
            folder = Path(work)
            exe = folder / "writer.exe"
            manifest = folder / "probe.manifest"
            cmd = [str(csc), "/nologo", "/platform:x64", "/out:writer.exe"]
            if setting != "default":
                manifest.write_text(MANIFEST.format(setting=setting), encoding="utf-8")
                cmd.append("/win32manifest:probe.manifest")
            subprocess.run([*cmd, str(HERE / "Writer.cs")], cwd=work, check=True, timeout=30)
            measured = int(subprocess.check_output([exe, "--acp"], cwd=work, timeout=10))
            spec = folder / "probe.toml"
            spec.write_text(SPEC.format(program=json.dumps(str(exe), ensure_ascii=False)), encoding="utf-8")
            report = folder / "results.json"
            result = subprocess.run([sys.executable, "-I", "-B", CLI, "run", spec, "--repeat", "2",
                                     "--report", report], cwd=work, stdout=subprocess.PIPE, timeout=120)
            if result.returncode not in (0, 1):
                print(result.stdout.decode("ascii", "replace"), file=sys.stderr)
                raise SystemExit("Cannot establish a working control for " + setting)
            data = json.loads(report.read_bytes())
            data["environment"]["probe_ansi_code_page"] = measured
            with (dest / (setting + ".json")).open("x", encoding="utf-8", newline="\n") as out:
                json.dump(data, out, ensure_ascii=False, indent=2)
                out.write("\n")
            print(setting, "measured GetACP", measured, data["summary"])


if __name__ == "__main__":
    main()
