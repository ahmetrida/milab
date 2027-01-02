# Windows launcher results

I, Ahmet Rida, need only anonymised outcomes to investigate a problem. Keep this worksheet private and send a short summary without identifiers.

Use one private copy per build for the [Windows launcher checklist](WINDOWS-CHECKLIST.md). Record only what you observed. Leave untested rows blank. A blank row provides no evidence of a pass.

| Build and session | Value |
| --- | --- |
| ZIP filename | |
| ZIP SHA-256 and verification outcome | |
| Source commit or workflow run link | |
| Test date and anonymous tester codes | |
| Windows version | |
| Ollama version | |

Enter **Pass** when the expected outcome was observed, **Fail** for an observed problem or **Blocked** when a prerequisite prevented the check. For a failure, note the expected result, what happened and whether a retry worked.

| ID | Check | Result | Short observation |
| --- | --- | --- | --- |
| A1 | First tester completes graphical setup and identifies a result | | |
| A2 | Second tester completes the same walkthrough independently | | |
| A3 | Reviewed download and Quick Check complete | | |
| B1 | Trial counts, settings and timing units agree | | |
| B2 | GPU use is confirmed during inference | | |
| B3 | Unloaded trials, warm-ups and measured trials are separate | | |
| C1 | Offline launch, runs and saved history survive restart | | |
| C2 | Pair counts are explained and a changed context blocks deltas | | |
| C3 | Offline JSON, CSV and HTML agree and omit private details | | |
| D1 | Stopped download status survives reload | | |
| D2 | Cancelled benchmark keeps saved trials and allows a new run | | |
| D3 | Guided Setup recovers after Ollama restarts | | |
| D4 | Isolated interruption preserves committed trials | | |
| E1 | Keyboard navigation and focus work throughout | | |
| E2 | Both themes are usable at 200% zoom | | |
| E3 | Narrator reads controls, status and table headers | | |

For B2, describe placement as **GPU**, **Mixed**, **CPU only** or **Unconfirmed**. Record detailed measurements and driver information privately. Share only anonymised outcomes. Omit names, device IDs, private model tags, account details, paths, screenshots, logs and raw exports.
