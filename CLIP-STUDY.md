# 429 · Open video and sound study

At 09:47 Malaysia time [the public job](https://github.com/frm4creator-design/AIGC/actions/workflows/pulse.yml) checks for [Wikimedia Commons](https://commons.wikimedia.org/) files linked as sources or alternate versions of TikToks or Instagram Reels. It tries the chart IDs first and then licensed examples. The two teaching references by 咽頭べさ are [Mon to Malay](https://commons.wikimedia.org/?curid=172779670) and [Mon to Urdu](https://commons.wikimedia.org/?curid=172774494), CC0. Other references link back to author and license details on the file page.

[Timing data](https://raw.githubusercontent.com/frm4creator-design/AIGC/cloud-notes/pulse.json) covers the Commons copy. onChart indicates a matching post path on the study date. Cut, sound and mix differences between versions are possible. Chart entries with no accessible copy remain leads. No TikTok or Instagram account, remote AI inference, or vidIQ credits are used. Never submit private media here.

Up to one file per platform per scheduled day, each at most 16 MB. Only the first 60 seconds are decoded. Temporary clips are discarded. The last eight measurements are retained. When the search yields no new match, existing lessons keep their dates.

- FFmpeg samples 8 frames/s at 40 × 40 for changes in colour and brightness. cuts are candidate visual transitions. Flashes or movement can cause false positives. No camera angle, dialogue, story or causal claims follow from the numbers.
- Audio is mono at 16 kHz. quiet holds approximate start/end seconds of low-energy passages of at least 240 ms. accents are rises of at least 10 dB over a recent baseline. nearCuts pairs visual changes with rises within 160 ms. They can coincide by chance.
- The small [YAMNet classifier](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet) runs locally in the job. Approximate intervals in classes hold start seconds, end seconds, broad category and peak model score. Windows overlap. Silence, missing tracks and unclassified sounds differ. No lyrics, raw tracks, faces, original footage or private drafts are stored in the report.
