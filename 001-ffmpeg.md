# 001 · Restore frame checks on the Mac

**Decision — ready for code review, 22 December 2026.** No production change applied.

[Aidrama 0e19af0](https://github.com/frm4creator-design/Aidrama/tree/0e19af0d70e9b3abdb3805b6915d5361542f193f) had a [successful hosted run](https://github.com/frm4creator-design/Aidrama/actions/runs/50008354185). On this Mac, FFmpeg 9.1 rejected `-vsync`. The first failing test could no longer decode a two-second synthetic clip. Reproducing the problem on the actual workstation revealed a compatibility gap.

The [FFmpeg manual](https://ffmpeg.org/ffmpeg.html#Advanced-options) describes per-stream `-fps_mode passthrough`. [Reviewed source](https://github.com/FFmpeg/FFmpeg/blob/e33b59575e3da3b128f48198b67694e168a951d1/doc/ffmpeg.texi). The trial replaces `-vsync 0` for one raw frame scan in `director/frame_audit.py` and two decode passes in `短剧自动剪辑/MY-Studio/screening.py`. No test, acceptance threshold or approval logic changed.

| Suite | Original | Candidate |
|---|---:|---:|
| Director | 24/26 | 26/26 |
| MY-Studio | 32/33 | 33/33 |
| Total | 56/59 | 59/59 |

Baseline suites ran separately because the original check script stops on the first failed suite. Failures were `test_local_scan`, `test_repeated_frames_block_screening` and `test_offline_archive`. The candidate passed the full `bash ci/check.sh` including the dry runs. The synthetic checks cover 48 decoded frames and 23 repeated frame pairs in a one-second frozen clip. The generated patch passed `git apply --check` on the clean pinned checkout.

**Scope.** Python 3.12.16, NumPy 2.3.5, Pillow 13.0.0 and FFmpeg 9.1 on this Mac. Earlier FFmpeg versions lacking `-fps_mode` need separate handling. Recheck on the hosted runner before merging. No real production footage, browser tests or paid workflows were used. The optional OpenMontage scripts `om24.py` and `check_om.py` still use legacy flags. The former requests constant frame rate and would need a different conversion.

**Next decision.** Decide which FFmpeg versions the studio supports. Add a regular check on the workstation or a second CI environment. Revert the single proposed patch if a supported decoder regresses.
