# 002 · Can a correct-looking subtitle change the story?

**Decision — hold, 22 December 2026.** Keep human review. Save the two counterexamples.

The first [discovery run](first-scan.md) surfaced [VideoLingo](https://github.com/Huanshere/VideoLingo/blob/7c658ff8ba17542325b0d63bfb99e1e24dc9f798/README.md). Its README discusses difficulties with numbers and mixed-language timing. This inspired a separate text experiment for Malay drama. We read the documentation only. No code, model, or accuracy claim was imported.

## The problem

In a fictional scene, Amal paid Rafi RM1200. A caption saying **Rafi bayar Amal RM1200** reverses the transaction. All three protected terms survive. To isolate formatting, we supplied ten single-cue SRT examples to [Aidrama's cut reviewer](https://github.com/frm4creator-design/Aidrama/blob/0e19af0d70e9b3abdb3805b6915d5361542f193f/director/review_cut.py) with a valid three-second edit and a stub for the media scan. The format and timing checks accepted all ten. They have no reference transcript to compare with.

## Trial

The lab adds an explicit list of facts for each cue. A literal check looks for those phrases. A second version also accepts wording from a separate table of fictional approved examples, such as `tak` for `tidak` in the example context. Both are scored on the same ten authored checks. All labels are synthetic. This measures a narrow rule on a tiny test set.

| Method | Planted errors caught | Unnecessary flags on valid lines |
|---|---:|---:|
| Existing format and time checks alone | 0 of 5 | 0 of 5 |
| Require literal phrases | 4 of 5 | 4 of 5 |
| Also accept reviewed alternatives | 4 of 5 | 1 of 5 |

Run `python3 caption_trial.py` to compare the last two rows. Each run rebuilds the phrase list from `captions.json`. Only the `examples` array teaches alternatives. The `checks` array is reserved for scoring. The example results do not establish accuracy on new episodes, regional dialects, audio or lip sync.

## What to change next

The missed case swaps payer and recipient. The false alarm uses `Jam lapan` for `pukul 8`. In the next trial preserve the roles explicitly. Test an unseen active sentence, a passive sentence, a legitimate rewording and a real reversal. Avoid a rule based only on who is named first. Have a Malay speaker review the labels. Keep edits advisory until valid paraphrases and real reversals can be distinguished reliably.

For real productions, keep cast names, scripts and review notes private. Recreate an equivalent fictional counterexample for the public tests. Never apply an approved paraphrase across contexts without checking the meaning.
