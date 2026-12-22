# AIGC · LAYAR research lab

AIGC studies public techniques and tests one improvement at a time for [Aidrama](https://github.com/frm4creator-design/Aidrama). A human reviews studio changes before they land.

[Daily reports](https://github.com/frm4creator-design/AIGC/actions/workflows/study.yml) · [Studio pull requests](https://github.com/frm4creator-design/Aidrama/pulls) · [Research procedure](CYCLE.md) · [Source list](sources.json)

## What happens automatically

| When, Malaysia time | Work | Where to look |
|---|---|---|
| Daily at 09:17 | Run lab tests, replay the subtitle benchmark, check seven upstream files and search for up to three relevant projects. | Open the latest Actions run and read its summary. |
| Daily at 10:00 | Study a useful change or an open problem. Compare the latest studio revision with prior decisions and check for new, anonymized feedback. | Local Codex task and dated lab notes. |
| First available research run each week | Build a single candidate in isolation. Compare the original with the candidate, test it and propose a studio pull request if the evidence supports it. | Aidrama pull requests or the local review queue. |
| First available run each month | Summarize evidence, failed ideas, improvements accepted and regressions. Prioritize the next experiment. | Monthly lab memo. |

GitHub hosts the read-only daily job. The separate desktop task needs the owner's Mac and app to be running, uses the owner's Codex allowance and can need approval for access. It keeps proposals locally if it cannot publish them. Cloning the repository alone does not install the desktop task. No API key, media purchases or production assets are required for the scanner.

## Experiment history

| Finding | Comparison | Decision |
|---|---|---|
| [FFmpeg compatibility](001-ffmpeg.md) | On FFmpeg 9.1 the original passed 56/59 tests and the proposed change passed 59/59. | Submit for code review. |
| [Malay captions](002-captions.md) | Accepted wording cut false alarms from four to one on ten fictional examples. One reversed transaction escaped detection. | Keep the checker experimental. |

[First research scan](first-scan.md) · [Approved examples and evaluation cases](captions.json)

## Run locally

```sh
python3 -B -m unittest -v
python3 -B caption_trial.py
python3 -B study.py --live --discover
```

These commands use Python 3.9+ and the standard library. Omit both flags for offline reading. Incomplete live checks return a nonzero exit code. Search topics rotate daily. Leads are unreviewed. Check the source, license and applicability before proposing a change. New material is never installed by the scanner.

With Git, Bash, Python 3.12+, NumPy, Pillow, FFmpeg and FFprobe, `python3.12 -B experiment.py ../Aidrama` replays the first compatibility experiment against the pinned baseline. It only writes a patch when the known failure reproduces and the candidate passes both suites. This is a historical benchmark. Future changes must also pass the current studio checks.

## Teaching the lab

Provide a fictional example of what was wrong, the expected result and a counterexample that should still pass. For production reviews, put only deliberately anonymized observations into the local feedback inbox described in [CYCLE.md](CYCLE.md). The scanner cannot infer audience retention or language quality from code tests. Keep scripts, recordings, personal data, credentials and production budgets outside these public repositories.
