# AIGC · Short drama production lab

[Study](https://github.com/frm4creator-design/AIGC/actions/workflows/cloud.yml) · [Evidence](https://github.com/frm4creator-design/AIGC/blob/cloud-notes/study.json) · [Rehearsals](https://github.com/frm4creator-design/AIGC/actions/workflows/replay.yml) · [Studio builds](https://github.com/frm4creator-design/Aidrama/actions/workflows/aigc.yml) · [Review queue](https://github.com/frm4creator-design/Aidrama/pulls)

AIGC studies public projects, tests small changes to [Aidrama](https://github.com/frm4creator-design/Aidrama) and opens pull requests for human review. GitHub-hosted Linux runners handle the work even when the Mac is off. The lab needs no paid inference service or personal token.

## Public creator research

The existing daily job checks the [TikTok AI chart](https://ignix.social/trends/tiktok/ai), [Instagram Reels AI chart](https://ignix.social/trends/instagram/ai) and [AI & tech Shorts chart](https://kreogrid.ai/shorts-trends/ai-tech). They are third-party samples with separate rankings. They can surface creators outside the fixed watchlist. See [study.json](https://raw.githubusercontent.com/frm4creator-design/AIGC/cloud-notes/study.json) under `creator.shortForm.platforms`.

- A chart must have a recognizable update time within four days. The reader accepts only platform-specific video links and view counts. Posts older than 30 days are omitted. Shorts ages and counts are rounded estimates. A source failure leaves a visible coverage gap.
- Each chart returns at most two candidates from different creators. Prefer links absent in the previous six recorded days, recent posts (seven days), then measured growth and source rank. `gainedPerHour` compares distinct chart snapshots 1–72 hours apart. `chartPerHour` comes from KreoGrid. `position` is the provider's rank. Never compare ranks across services.
- `cueCreators` counts distinct creator names with a matching **title** cue on the same chart. Even three matches only suggest a test. Nothing here measures retention, verifies visual pacing or establishes local virality. The job keeps counts, categories and links, discarding raw post wording and media.
- A YouTube RSS probe checks availability. If it fails, the collector reads the public Videos tabs of the nine watched channels with channel identity checks. `creator.youtube` shows the source that worked. Public upload counts and ages are approximate. The Shorts tabs of three creative channels supply undated examples in `references`, outside the rankings.
- The original lists of recent uploads, two PeerTube searches via Sepia Search and Hacker News discussions remain separate. `lifetimePerHour` is a lifetime average with a one-hour floor. `vsPeerMedian` compares at least three other sampled uploads on the same channel using the same metric. Discussion points are separate from views.
- Reuse a populated report on a same-day rerun. All requests use fixed public sources and bounded responses. No tracking links are fetched, and the collector uses no personal token, paid APIs, inference calls, video files or social login.
- `creator.aidramaCuts` is included only after Aidrama's `review_cut.check_edits` accepts three sample timelines and rejects a broken cut in each. This tests continuity only. Private scripts and approvals remain separate.

## One Short per day

[Video study](https://github.com/frm4creator-design/AIGC/actions/workflows/video.yml) prioritizes public Shorts from kaye.creatives and mshaffuan on alternating days. The collector verifies each channel ID. Within a channel it prefers storytelling and production topics, then views. If there is no unused creator Short it falls back to the chart. Undated creator examples have no chart rank. A YouTube version may have a different soundtrack and edit from a post elsewhere. After the daily research report is saved, the workflow checks freshness, skips known clips and commits a reservation to [watch.json](https://raw.githubusercontent.com/frm4creator-design/AIGC/cloud-notes/watch.json) before making at most one request per local date. No retries or fallback models. The 12 most recent lessons use approximate timecodes and a fixed vocabulary. They describe creative choices, never measured retention or the reason a clip performed well.

The optional repository secret `AIGC_GEMINI_FREE_KEY` must come from a dedicated Gemini API project without billing. Never use a paid project. Remove the secret before any billing change. The key alone cannot report a project's billing state. No key means no requests. Only a public YouTube URL and fixed analysis instructions are sent. No social login, private drafts, transcripts, video files, arbitrary model output or account data are published. Timed observations are public. The separate, one-time reference uses vidIQ. This workflow never spends vidIQ credits.

Only `video_audio` or `video_only` records a successful new review. Video token evidence is required, and absent audio tokens suppress all sound observations. Other statuses indicate a gap and retain previous lessons. In particular, a reserved URL is not evidence of playback. TikTok and Instagram charts are research leads only.

## Six stages and 16 starting experiments

| Department | What the builder can propose | What still needs people |
|---|---|---|
| Scriptwriting | Trace setups to payoffs in viewing order and export timed actor reads with preceding cues. | Story logic beyond explicit clues, dialogue quality and emotional impact. |
| Directing | Carry blocking and eyelines into shot instructions, estimate time outside lip sync and improve phone scene checks. | Acting, pacing and intention. |
| Storyboarding | Produce numbered panel descriptions with references and flag a reversal in a subject’s screen direction. | Framing, spatial clarity and intentional axis changes. |
| AI video generation | Prepare a first-frame composition for each job and match individual video beats to the ordered image list. | Authorize references, renders and spending. Inspect generated motion and identity. |
| Editing | Calculate source in/out times, identify trim margins, check missing sources, SRT clocks and cue numbers. | Approve the cut and subtitle meaning. |
| Sound design | Export dialogue, effects and ambience cues, then combine overlapping music dips around dialogue. | Listen to the mix, set gain and clear rights. |

These are prospective changes. A rehearsal tests a disposable build. Only reviewed and merged changes reach the studio. The [experiment catalog](craft.py) and [builder](bench.py) contain the allowed edits and their tests.

## Automatic experiment discovery

[Discovery](discovery.py) reads the current producer and example plan on a disposable checkout. It can invent new experiments without editing the 16 starting entries or updating the Aidrama pin for each idea.

- A missing-value check on a text field suggests an experiment. Does whitespace alone slip through, while a real name or line still works? The builder tries two fixes against the actual diagnostic. New matching fields enter the search automatically.
- A job, speaker or reference can carry different details across shots. The lab looks for pairs of concepts in short passages from public projects. A watched document or two independent repository owners must support a pair. It tests whether a report can trace changes across cutaways, ignore blanks and avoid joining unrelated shots. The proposed output is a review aid. The director decides whether the change was intentional.
- Each Malaysia date permits two new trials. The [live research record](https://github.com/frm4creator-design/AIGC/blob/cloud-notes/study.json) tracks passed, failed and unchanged results under `discovery.records`. Unchanged producer and sample inputs keep their results. Changed inputs invalidate old qualifications. No runner installs search results or executes public snippets. Only the experiment ID crosses into the builder, which re-derives valid edits from local source and tests them again.
- The submission queue alternates between original and discovered experiments when both have work. Merged and declined reviews influence the order of new proposals. Each topic can be proposed once. When the search has no new evidence or untested hypotheses, it waits for changes. A new type of edit outside these two discovery methods still needs an engineering change.

## Cloud schedule

| Malaysia time | Work |
|---|---|
| Daily at 07:00 | Read up to two new public READMEs, run bounded discovery and check [14 watched files](sources.json) and record revisions, content hashes, evidence coverage and the six department plans on `cloud-notes`. |
| Daily at 10:47 | Aidrama checks for an eligible proposal using an immutable lab commit and a recent study. |
| Monday at 11:37 | [Rehearse](rehearse.py) the initial catalog, up to two recent discoveries and a combined four-shot episode on temporary copies of current Aidrama main, including when a review is open. |
| Daily at 07:00 | [Discover public projects](https://github.com/frm4creator-design/AIGC/actions/workflows/study.yml), run lab tests and check Malay captions. New leads require review before entering the watchlist. |

The scheduled research run saves the trend report first, then checks one public Short and runs the licensed clip analysis in order so their writes cannot overlap. Report dates use Malaysia time. Sample timestamps stay in UTC. Schedules are best effort. [GitHub may delay scheduled runs or pause them after 60 days of repository inactivity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). Each workflow also supports manual runs.

## What the system learns

Daily research rotates passages and ranks topics by evidence. On Mondays, [Qwen2.5-Coder 1.5B](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF) runs on the research runner via [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13597). Both downloads are checked against fixed digests. The model selects an evidence-backed topic and suggests one edge case per department. The report identifies term-count rankings on other days or if inference fails. A department with no matching evidence sits out. The overall lead rotates, and the prior day’s focus is skipped where another supported topic exists. The log retains up to 30 previous daily leads. The process updates its evidence and priorities without training model weights.

Proposals compete on synthetic development examples. The selected variant must beat the baseline and pass the fixed development and held-out checks, additional reproducible examples and `bash ci/check.sh`. Source fingerprints seed proposal examples. A GitHub run ID seeds rehearsal examples. Model suggestions never run as code. The combined rehearsal tests the studio’s own desk export and measures three music dips with a 30-second FFmpeg tone. It makes no provider calls. Scores describe specific software behaviors only.

Only one automated PR can be open. The builder waits seven days between submissions, skips previously submitted topics and pauses if nothing else qualifies. Research continues while a PR is open. Only a qualified proposal triggers the full studio suite in Aidrama. The isolated write job reconstructs the tested files and checks the digest and base commit. It never approves, merges, orders generation or publishes episodes.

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
