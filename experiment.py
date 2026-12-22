"""Rebuild one specific FFmpeg fix on two disposable copies of a reviewed Aidrama commit."""
import argparse
import difflib
import io
import os
import re
import subprocess as sp
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

PIN = "0e19af0d70e9b3abdb3805b6915d5361542f193f"
STUDIO = "短剧自动剪辑/MY-Studio"
TARGETS = {"director/frame_audit.py": 1, STUDIO + "/screening.py": 2}
OLD = "'-vsync','0'"
NEW = "'-fps_mode','passthrough'"


def checkout(repo, dest):
    # Extract tracked files only. Never copy the checkout's local shows or run its working tree.
    data = sp.check_output(["git", "-C", str(repo), "archive", "--format=tar", PIN], timeout=30)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(dest, filter="data")


def propose(base):
    chunks = []
    for name, count in TARGETS.items():
        content = (base / name).read_text(encoding="utf-8")
        if content.count(OLD) != count:
            raise ValueError(f"Unexpected baseline in {name}")
        after = content.replace(OLD, NEW)
        chunks.extend(difflib.unified_diff(content.splitlines(True), after.splitlines(True),
                                           "a/" + name, "b/" + name))
    return "".join(chunks).encode("utf-8")


def run(folder, *cmd):
    env = os.environ.copy()
    # ci/check.sh invokes python3 by name, including when this file uses an absolute interpreter.
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    return sp.run(cmd, cwd=folder, stdout=sp.PIPE, stderr=sp.STDOUT,
                  text=True, env=env, timeout=240, check=False)


def main(repo, out):
    if sys.version_info < (3, 12):
        raise SystemExit("Use Python 3.12+ for safe archive extraction.")
    print(sp.check_output(["ffmpeg", "-version"], text=True).splitlines()[0], flush=True)
    with TemporaryDirectory(prefix="aigc-") as directory:
        base = Path(directory) / "original"
        trial = Path(directory) / "candidate"
        checkout(repo, base)
        checkout(repo, trial)
        patch = propose(base)
        for args in (["--check"], []):
            sp.run(["git", "apply", *args, "-"], cwd=trial, input=patch, check=True)
        original = run(base, sys.executable, "-B", "-m", "unittest", "discover", "-s", "director")
        demo = run(base / STUDIO, sys.executable, "-B", "demo_assets.py")
        if demo.returncode:
            raise SystemExit("Baseline setup failed. Check the FFmpeg installation.")
        studio = run(base / STUDIO, sys.executable, "-B", "-m", "unittest", "discover")
        candidate = run(trial, "bash", "ci/check.sh")
        for title, p in [("Original director", original), ("Original studio", studio),
                         ("Candidate CI", candidate)]:
            print(title)
            print("\n".join(line for line in p.stdout.splitlines()
                            if line.startswith(("Ran ", "FAILED", "ERROR:", "FAIL:", "OK"))))
        if candidate.returncode or re.findall(r"Ran (\d+) tests", candidate.stdout) != ["26", "33"]:
            print(candidate.stdout[-1500:], file=sys.stderr)
            raise SystemExit("Candidate failed or test coverage changed. No patch written.")
        if not (original.returncode or studio.returncode):
            print("Both versions passed here. No measured fix on this machine. No patch written.")
            return
        if ("Unrecognized option 'vsync'" not in original.stdout
            or "test_local_scan" not in original.stdout):
            raise SystemExit("Unexpected baseline failure. Investigate before proposing a change.")
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("xb") as f:
            f.write(patch)
        print("Review candidate saved to", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="Local Git clone containing the pinned Aidrama commit")
    parser.add_argument("--out", type=Path, default=Path("out/ffmpeg.patch"),
                        help="New patch file. An existing file will never be overwritten.")
    opts = parser.parse_args()
    main(opts.repo, opts.out)
