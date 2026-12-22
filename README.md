# AIGC · Cloud research for LAYAR

[Hourly study](https://github.com/frm4creator-design/AIGC/actions/workflows/cloud.yml) · [Latest evidence](https://github.com/frm4creator-design/AIGC/blob/cloud-notes/study.json) · [Studio builds](https://github.com/frm4creator-design/Aidrama/actions/workflows/aigc.yml) · [Review proposals](https://github.com/frm4creator-design/Aidrama/pulls)

AIGC checks public sources, prioritizes problems and tests small changes to [Aidrama](https://github.com/frm4creator-design/Aidrama). Both workflows run on GitHub-hosted Linux runners. They need no Mac session, personal token or paid inference endpoint. A person decides which pull requests to merge.

## Schedule

| Time in Malaysia | Work |
|---|---|
| 23 minutes past each hour | Read the [seven watched files](sources.json), compare content fingerprints and publish changed evidence to the separate `cloud-notes` branch. The first run of each UTC day also runs an open-weight model on selected documentation excerpts. |
| 47 minutes past each hour | Aidrama checks the proposal queue. When eligible, a pinned version of [the AIGC builder](bench.py) uses the study to rank experiments, scores variants and runs the studio suite before opening a PR. |
| Daily at 09:17 | [Discover new public projects](https://github.com/frm4creator-design/AIGC/actions/workflows/study.yml), run lab tests and replay the Malay caption benchmark. Leads remain unreviewed until added to the watchlist. |

Schedules are best effort. Check the latest successful run before relying on freshness. [GitHub may delay jobs or pause schedules after 60 days without repository activity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). Each workflow also has a manual Run workflow button.

## How changes reach review

[Qwen2.5-Coder 1.5B](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF) runs through [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13597) on the research runner. The downloads are pinned by digest. The model proposes a topic and a brief hypothesis. The text can be wrong. When inference fails, keyword counts rank experiments and the report identifies the fallback. The dated record keeps up to 30 earlier daily hypotheses and links each source to a commit. No model weights are trained.

The builder searches a bounded set of transformations for SRT time fields, subtitle cue numbers, missing edit sources and handset review vocabulary. It selects on development examples and separately checks held-out examples. A change needs a measurable improvement, perfect results on the supplied examples and a passing `bash ci/check.sh`. The current catalog allows one proposal per topic. It stops submitting when exhausted. Add new tested families in the lab and refresh the pinned lab commit in Aidrama to expand coverage.

One cloud proposal can be open at a time. There is a seven-day cooldown and the builder skips previously submitted topics, including declined ones. The write job starts on a clean runner, reconstructs the exact tested files and checks their digest and the studio base commit. Model output, scraped code and private assets never become executable inputs. No automatic approval, merge, generation order or episode publication is configured.

The PR links to the checks performed **before** submission. GitHub can [require a separate approval](https://docs.github.com/en/actions/concepts/security/github_token) to rerun normal PR workflows for a bot-created PR. To pause submissions disable the **AIGC studio proposals** workflow in Aidrama. Disable **Cloud research** and **AIGC daily research** in this repository to pause study and discovery.

The [local research procedure](CYCLE.md) is optional for broader experiments and private feedback. Its inbox is not read from GitHub. Keep production material and secrets out of both repositories.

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
