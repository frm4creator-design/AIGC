# AIGC · Live check · 2026-12-22

Compare with the last reviewed revision. Test a change before adopting it.

## Watchlist

### FFmpeg compatibility · [FFmpeg/FFmpeg at e33b5957](https://github.com/FFmpeg/FFmpeg/blob/e33b59575e3da3b128f48198b67694e168a951d1/doc/ffmpeg.texi)

**NOASSERTION** (metadata hint) · No new revision

The per-stream passthrough mode preserves incoming frame timing.

**Experiment** — Test director/frame_audit.py and MY-Studio/screening.py with motion and duplicate frames. Check the optional OpenMontage bridge separately.

### Cut detection · [Breakthrough/PySceneDetect at 0cf0f111](https://github.com/Breakthrough/PySceneDetect/blob/0cf0f111081f9058404db359590bb40f1a1cd79b/scenedetect/detectors/adaptive_detector.py)

**BSD-3-Clause** (metadata hint) · No new revision

Neighbouring frames provide context for distinguishing cuts from camera movement.

**Experiment** — Benchmark director/frame_audit.py against labelled pans, flashes and hard cuts. Count false alarms and misses separately.

### Malay subtitles · [m-bain/whisperX at 8d8e43bf](https://github.com/m-bain/whisperX/blob/8d8e43bf3698dd1df4b011c0f1a8dd1d468ae365/README.md)

**BSD-2-Clause** (metadata hint) · No new revision

Word timing and speaker attribution can be reviewed separately. Language coverage and overlapping speech need testing.

**Experiment** — Compare proposed cues with hand-timed, consented Malay lines. Track median and worst timing error plus changes to names, numbers and negation. Keep the audio local.

### Shot continuity · [zenstory-ai/drama-skills at 14bc7302](https://github.com/zenstory-ai/drama-skills/blob/14bc7302948990ceb1fcde4f7ae6b7c9cee6d9fa/README_EN.md)

**MIT** (metadata hint) · No new revision

Repeat a fixed visual description for a detail that must persist across shots.

**Experiment** — Compare prompts from director/producer.py on a three-shot phone scene with and without a continuity rule. Count wrong hands, wrong phones and false alarms after a visible handoff.

### Edit decisions · [OpenMontageInc/OpenMontage at 4daa0566](https://github.com/OpenMontageInc/OpenMontage/blob/4daa0566053be270ee6109dee0b0c940bcce7301/README.md)

**AGPL-3.0** (metadata hint) · No new revision

A decision log can explain why a mix or edit was chosen.

**Experiment** — For one synthetic phone call, log the reason for a music dip and blind-test word intelligibility against the original mix. Record loudness and intelligibility separately.

### Production costs · [ArcReel/ArcReel at 2dd9c64f](https://github.com/ArcReel/ArcReel/blob/2dd9c64fec35c81083467e9e448cc32aa447b255/README.md)

**AGPL-3.0** (metadata hint) · No new revision

Keep quoted cost and actual usage separate while reusing asset references.

**Experiment** — Reconcile a synthetic retry, a cancelled job and a reused insert in director/producer.py. Require zero double charges. Never order a generation.

### Writing · [jtydhr88/screenwriting-skills at 81110874](https://github.com/jtydhr88/screenwriting-skills/blob/81110874ee98d4415f86efb8310e06b0e778e2d9/README.md)

**MIT** (metadata hint) · No new revision

Check what changes for the character during a scene and show the turn through an action.

**Experiment** — Compare two original cold opens. Ask unbriefed viewers what changed by ten seconds and which clue supports that answer. Track unsupported guesses separately.

## New leads

Search for **subtitle alignment**. Unreviewed leads only.

- [Huanshere/VideoLingo](https://github.com/Huanshere/VideoLingo)
- [corvo007/MioSub](https://github.com/corvo007/MioSub)
- [FRSname/CapForge](https://github.com/FRSname/CapForge)

**0 incomplete checks.** Choose one measurable problem. Keep a record even when you reject an idea.
