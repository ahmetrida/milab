# Meridian Release Readiness

I, Ahmet Rida, provide the Windows installer and test ZIP for evaluation. I have not published a stable Windows release. The native desktop app and the browser launcher have different setup paths. A result for one cannot establish that the other works.

## Native Desktop

| Check | Evidence |
| --- | --- |
| My Windows walkthrough | I tested an earlier ZIP on Windows 11 with local Ollama. All nine answers qualified at the longer output limit. None qualified at one token. The app withheld differences and kept the cancelled run and saved comparison after reopening. |
| Automated checks | [Desktop Checks](https://github.com/ahmetrida/milab/actions/workflows/desktop.yml) run on Windows, Linux and macOS. The [installer validation in PR #19](https://github.com/ahmetrida/milab/pull/19) exercised installation, removal, retained history and reinstallation on a hosted Windows machine. |
| Before distribution | Verify the exact [installer](../WINDOWS-INSTALLER.md) and [portable ZIP](../WINDOWS-TEST.md), their conditions, inventories, checksums and source links. Check keyboard access, zoom, Narrator and restart on a physical PC. A signed source commit does not sign a Windows binary. |

Keep per-build evidence private until it has been checked for identifying details. Use [Platform Support](../SUPPORT.md) for limits and contact information.

## Browser Launcher

Use the [launcher checklist](WINDOWS-CHECKLIST.md) and a private copy of the [results form](WINDOWS-RESULTS.md) for the browser launcher only.

## Earlier CLI and browser checks

- The earlier launcher build passed 49 local tests. Hosted CI ran fixture tests on Windows, Linux and macOS. The Windows job ran the native launcher self-test and installed the extracted app.
- Real Ollama 0.40.25 ran on a Linux CPU with loopback as its only network interface. Chromium completed Exact Check V1 and saved three unloaded trials, three warm-ups and three scored repeats. The keyboard skip link and 320 px dark layout passed. No external browser requests were observed.
- The CLI reopened a legacy run and a new run from SQLite. JSON kept schema version 1. CSV retained the existing column order and nanosecond values. Standalone HTML contained run conditions and a restrictive content policy. Default exports omitted host details and answer text.
- Offline CLI comparison used two real models and three measured repeats per prompt. Matching first-answer timings paired. Changing the requested context suppressed elapsed-time deltas. Output token counts and stop reasons still constrain elapsed-time comparisons.
- The Windows ZIP passed file inventory, integrity and native x64 executable checks. The extracted app installed in a fresh Linux Python environment with its templates, scripts and fonts intact. Hosted Windows installation and the physical first-run walkthrough are separate checks.
- The tested Python dependencies passed `pip check`. The advisory scan found no known vulnerabilities in those versions. Export fixtures cover private model identities, unknown fields, CSV formula neutralisation, and escaped HTML.
- Chromium checked eight views in both themes at a 640 CSS-pixel viewport, equivalent in width to a 1,280-pixel window at 200% zoom. Keyboard focus, skip links, and keyboard access to the comparison table passed. Windows zoom and Narrator checks remain open.

## Remaining Browser Launcher Checks

- Complete the [Windows launcher checklist](WINDOWS-CHECKLIST.md) with two first-time testers using clean profiles. Check terminal-free setup, live GPU placement, download and benchmark cancellation, recovery, offline history and report exports.
- Complete Windows keyboard, 200% zoom, contrast and Narrator checks in both themes. Save anonymised results and address any blocking defects.
- Capture repeated Windows measurements under stable conditions. Report trial counts, placement evidence, variance and unavailable observations. Keep exact device details and raw diagnostics private.

## Known Limits

First output measures arrival of a stream frame. A frame may contain reasoning text or several tokens. The unloaded trial clears Ollama residency for the selected model while leaving OS file caches in place. Allocation snapshots taken after the run cannot establish continuous device placement. Model Finder estimates memory fit. Exact Check V1 scores its fixed prompts only.

The browser workspace runs one model per experiment and compares saved runs. Run each variant separately. Real macOS inference remains unverified. Windows development launchers are unsigned. Dependency installation and the first model download require internet access. Stop the previous workspace from its launcher before switching builds. A new launcher can reuse the service already running on port 8765. See [Security and Privacy](../SECURITY.md) for the local trust boundary and export rules.
