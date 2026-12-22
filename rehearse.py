"""Build on fresh copies, then test the proposals together in one synthetic production."""
import argparse
import array
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile

import bench
import craft
import discovery
import datetime as dt


def copy_studio(src, dest):
    return shutil.copytree(src, dest, symlinks=True,
                           ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv", "node_modules"))


def run_suite(studio, pattern):
    sp.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "director",
            "-p", pattern], cwd=studio, check=True, timeout=75)


def mix_test(review):
    # Apply the proposed timing to a reference tone. -12 dB is a test fixture, not a mix target.
    windows = [(float(a), float(b)) for a, b in re.findall(r"BGM ↓ ([0-9.]+)–([0-9.]+)s", review)]
    if windows != [(0.9, 3.75), (8.4, 10.75), (15.9, 18.25)]:
        raise RuntimeError(f"Unexpected spotting windows {windows}")
    enable = "+".join(f"between(t,{a},{b})" for a, b in windows)
    raw = sp.check_output(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                           "sine=frequency=440:sample_rate=24000:duration=30",
                           "-af", f"volume=-12dB:enable='{enable}'", "-f", "s16le", "-"], timeout=35)
    samples = array.array("h", raw)
    if sys.byteorder == "big":
        samples.byteswap()

    def rms(second):
        block = samples[second*24000:(second+1)*24000]
        return math.sqrt(sum(x*x for x in block) / len(block))

    reference = rms(25)
    levels = [20 * math.log10(rms(t) / reference) for t in (2, 9, 17)]
    if not all(-12.2 <= db <= -11.8 for db in levels) or abs(rms(6) / reference - 1) > 0.01:
        raise RuntimeError("Music level or recovery did not match the test envelope")
    return sum(levels) / len(levels)


def episode(studio):
    # Use the same packer as the studio desk. No upload, order, render or access to private work.
    demo = """
import json
import desk
from pathlib import Path
p = json.loads(Path('example.json').read_bytes())
a, b, c, d = p['shots']
a.update(plant='handle', openingPose='hands apart', blocking='beside counter', eyeline='down',
         framing='two shot', foley='handle click', ambience='rain', lineIn=1, lineOut=3.5,
         axisSubject='customer', screenDirection='left')
b.update(voice='设备', line='SECRET', sync=0, lineIn=1, lineOut=3.0, framing='close up',
         axisSubject='customer', screenDirection='right')
c.update(paysOff='handle', lineIn=1, lineOut=3.0, sync=2)
result = desk.pack(p)
print(json.dumps([result['report']['canSpend'], result['review'], result['prompts']]))
"""
    can_spend, report, prompts = json.loads(sp.check_output(
        [sys.executable, "-B", "-c", demo], cwd=studio / "director", timeout=30))
    if can_spend is not False or "SECRET" in json.dumps(prompts):
        raise RuntimeError("Spend or voice separation control failed")
    expected = {
        "Scriptwriting": ["回收 handle · S01 → S03", "客人乙 [设备] · 接"],
        "Directing": ["S01 · 非对嘴 5.00s", "Blocking: beside counter. Eyeline: down."],
        "Storyboarding": ["P02 · 7.50–15.00 · 指认 · close up", "复核轴线 customer · S01 → S02"],
        "AI video generation": ["Initial pose: hands apart.", "Match reference image 1.", "7.75s"],
        "Editing": ["15.00–22.50 → C 0.00–7.70", "C · 余 0.30s"],
        "Sound design": ["FX · handle click", "AMB · rain", "DX/设备", "BGM ↓ 0.90–3.75s"],
    }
    for stage, phrases in expected.items():
        for phrase in phrases:
            if phrase not in report + prompts[0]["video"] + prompts[0]["still"]:
                raise RuntimeError(f"{stage} missing {phrase}")
    if prompts[0]["images"] != ["r0"] or "close up" in prompts[0]["still"]:
        raise RuntimeError("Opening image leaked a later composition")
    db = mix_test(report)
    bench.emit("### Combined episode · Payung Siapa\n\n"
               "Checked the four-shot studio fixture through the desk export, three prompt jobs, "
               "the conform sheet and audio cues. An offscreen line stayed out of the video prompts. "
               f"FFmpeg measured {db:.2f} dB on a synthetic bed in the three requested windows "
               "and restored the level between cues. No AI video was rendered.")


def rehearse(studio, seed, full, discoveries=False):
    bench.emit(f"# Six-stage rehearsal\n\nSynthetic seed {seed}. All edits stay in temporary copies.")
    bench.emit("| Department | Experiment | Baseline | Candidate | Extra cases |\n"
               "|---|---|---:|---:|---:|")
    with tempfile.TemporaryDirectory() as tmp:
        combined = copy_studio(studio, Path(tmp) / "combined")
        built, total, extra, passed = set(), 0, 0, 0
        for stage, topics in craft.STAGES.items():
            for topic in topics:
                with tempfile.TemporaryDirectory(dir=tmp) as scratch:
                    trial = copy_studio(studio, Path(scratch) / "studio")
                    item = bench.select(trial, topic, seed)
                    if item is None:
                        bench.emit(f"| {stage} | {topic} | already present or no improvement | — | — |")
                        continue
                    run_suite(trial, f"test_cloud_{topic}.py")
                    probes = len(craft.probes(topic, seed))
                    bench.emit(f"| {stage} | {bench.TASKS[topic]} | {item['passed']}/{item['total']} "
                               f"| {item['total']}/{item['total']} | {probes} |")
                    # Recreate the winning edit on top of earlier candidates, preserving their changes.
                    bench.apply(combined, bench.generate(combined, topic, item["index"]))
                    built.add(topic)
                    total += item["total"]
                    passed += item["passed"]
                    extra += probes
        bench.emit(f"\n**{len(built)} new candidates** · {passed}/{total} baseline · "
                   f"{total}/{total} after · {extra} additional cases passed individually.")
        if discoveries:
            data = bench.latest()
            bench.priorities(data, dt.datetime.now(dt.timezone.utc))
            pool = discovery.qualified(studio, data)
            if not pool:
                bench.emit("No qualified discoveries for this studio revision yet.")
            for key in list(pool)[-discovery.BUDGET:]:
                idea = pool[key]
                with tempfile.TemporaryDirectory(dir=tmp) as scratch:
                    trial = copy_studio(studio, Path(scratch) / "studio")
                    item = bench.select(trial, key, seed, idea)
                    if not item:
                        raise RuntimeError(f"Failed to reproduce {key}")
                    bench.apply(combined, idea.generate(combined, item["index"]))
                    bench.emit(f"- Discovered · {idea.title} · {item['passed']}/{item['total']} before, "
                               f"{item['total']}/{item['total']} after and {len(idea.cases(seed))} extra.")
        run_suite(combined, "test_cloud_*.py")
        absent = [t for t in craft.TITLES if not (combined / bench.paths(t)[1]).is_file()]
        if absent:
            raise RuntimeError("Inspect changed or missing experiments: " + ", ".join(absent))
        episode(combined)
        if full:
            sp.run(["bash", "ci/check.sh"], cwd=combined, check=True, timeout=420)
            bench.emit("The complete Aidrama suite passed on the combined disposable build.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("studio", type=Path)
    cli.add_argument("--seed", type=int, default=int(os.getenv("GITHUB_RUN_ID", "1")))
    cli.add_argument("--full", action="store_true")
    cli.add_argument("--discoveries", action="store_true")
    args = cli.parse_args()
    rehearse(args.studio.resolve(), args.seed, args.full, args.discoveries)
