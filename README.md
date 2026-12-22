# AIGC · Short drama production lab

[Study](https://github.com/frm4creator-design/AIGC/actions/workflows/cloud.yml) · [Evidence](https://github.com/frm4creator-design/AIGC/blob/cloud-notes/study.json) · [Rehearsals](https://github.com/frm4creator-design/AIGC/actions/workflows/replay.yml) · [Studio builds](https://github.com/frm4creator-design/Aidrama/actions/workflows/aigc.yml) · [Review queue](https://github.com/frm4creator-design/Aidrama/pulls)

AIGC studies public projects, tests small changes to [Aidrama](https://github.com/frm4creator-design/Aidrama) and opens pull requests for human review. GitHub-hosted Linux runners handle the work even when the Mac is off. The lab needs no paid inference service or personal token.

## Six stages and 16 experiments

| Department | What the builder can propose | What still needs people |
|---|---|---|
| Scriptwriting | Trace setups to payoffs in viewing order and export timed actor reads with preceding cues. | Story logic beyond explicit clues, dialogue quality and emotional impact. |
| Directing | Carry blocking and eyelines into shot instructions, estimate time outside lip sync and improve phone scene checks. | Acting, pacing and intention. |
| Storyboarding | Produce numbered panel descriptions with references and flag a reversal in a subject’s screen direction. | Framing, spatial clarity and intentional axis changes. |
| AI video generation | Prepare a first-frame composition for each job and match individual video beats to the ordered image list. | Authorize references, renders and spending. Inspect generated motion and identity. |
| Editing | Calculate source in/out times, identify trim margins, check missing sources, SRT clocks and cue numbers. | Approve the cut and subtitle meaning. |
| Sound design | Export dialogue, effects and ambience cues, then combine overlapping music dips around dialogue. | Listen to the mix, set gain and clear rights. |

These are prospective changes. A rehearsal tests a disposable build. Only reviewed and merged changes reach the studio. The [experiment catalog](craft.py) and [builder](bench.py) contain the allowed edits and their tests.

## Cloud schedule

| Malaysia time | Work |
|---|---|
| Hourly at :23 | Check [14 watched files](sources.json) and record revisions, content hashes, evidence coverage and the six department plans on `cloud-notes`. |
| Hourly at :47 | Aidrama checks for an eligible proposal using an immutable lab commit and a recent study. |
| 02:37, 08:37, 14:37, 20:37 | [Rehearse](rehearse.py) individual changes and a combined four-shot episode on temporary copies of current Aidrama main, including when a review is open. |
| Daily at 09:17 | [Discover public projects](https://github.com/frm4creator-design/AIGC/actions/workflows/study.yml), run lab tests and check Malay captions. New leads require review before entering the watchlist. |

Schedules are best effort. [GitHub may delay scheduled runs or pause them after 60 days of repository inactivity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). Each workflow also supports manual runs.

## What the system learns

The first study of each UTC day samples different passages and gives priority to changed documents. [Qwen2.5-Coder 1.5B](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF) runs on the research runner via [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13597). Both downloads are checked against fixed digests. The model selects an evidence-backed topic and suggests one edge case per department. A term-count fallback is identified in the report. A department with no matching evidence sits out. The overall lead rotates, and the prior day’s focus is skipped where another supported topic exists. The log retains up to 30 previous daily leads. The process updates its evidence and priorities without training model weights.

Proposals compete on synthetic development examples. The selected variant must beat the baseline and pass the fixed development and held-out checks, additional reproducible examples and `bash ci/check.sh`. Source fingerprints seed proposal examples. A GitHub run ID seeds rehearsal examples. Model suggestions never run as code. The combined rehearsal tests the studio’s own desk export and measures three music dips with a 30-second FFmpeg tone. It makes no provider calls. Scores describe specific software behaviors only.

Only one automated PR can be open. The builder waits seven days between submissions, skips previously submitted topics and stops submitting when the catalog is exhausted. Studies and rehearsals continue. Expanding the allowed edits requires reviewed recipes and a refreshed lab pin in Aidrama. The isolated write job reconstructs the tested files and checks the digest and base commit. It never approves, merges, orders generation or publishes episodes.

The PR links to the tests performed **before** submission. GitHub can [require a separate approval](https://docs.github.com/en/actions/concepts/security/github_token) to rerun ordinary PR workflows. Disable **AIGC studio proposals** in Aidrama to pause submissions. Disable the three AIGC workflows to pause study and rehearsal.

## Using the proposed shot fields

Existing plans work without extra fields. To try the following features in a candidate build, use a fictional plan and export the producer report or view the job prompts.

- Pair a shot’s `plant` string with a later `paysOff` string. Payoffs are checked before new setups on the same shot.
- Use `blocking` and `eyeline` for staging. Set `openingPose` and `framing` on the first shot of a job to guide its still. The ordered asset list determines reference numbers.
- Track movement using `axisSubject` and `screenDirection` (`left` or `right`). Set `resetAxis` to true when geography is re-established.
- Add `foley` and `ambience` descriptions. Optional `lineIn` and `lineOut` are seconds from shot start. Missing or invalid bounds fall back to the whole shot. Audition the suggested 0.10-second lead and 0.25-second release before mixing.

Keep private scripts, recordings, audience data and credentials outside both public repositories. The [local procedure](CYCLE.md) remains available for private feedback.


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

With Bash, Python 3.12+, NumPy, Pillow, FFmpeg and FFprobe, run `python3 -B rehearse.py ../Aidrama --full --seed 42` to replay the combined build on a temporary copy. The current studio main may need the open FFmpeg compatibility fix on FFmpeg 9.

With Git, Bash, Python 3.12+, NumPy, Pillow, FFmpeg and FFprobe, `python3.12 -B experiment.py ../Aidrama` replays the first compatibility experiment against the pinned baseline. It only writes a patch when the known failure reproduces and the candidate passes both suites. This is a historical benchmark. Future changes must also pass the current studio checks.

## Teaching the lab

Provide a fictional example of what was wrong, the expected result and a counterexample that should still pass. For production reviews, put only deliberately anonymized observations into the local feedback inbox described in [CYCLE.md](CYCLE.md). The scanner cannot infer audience retention or language quality from code tests. Keep scripts, recordings, personal data, credentials and production budgets outside these public repositories.
