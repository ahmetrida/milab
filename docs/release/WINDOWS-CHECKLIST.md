# Windows launcher validation for v1.0

I, Ahmet Rida, ask you to keep a separate record for each build. Please report only what you observed. Stop if Windows warns or the test would put existing data at risk.

Use this checklist for the **browser workspace** opened by `Launch LocalInferenceLab.exe`. If you have `Meridian.exe`, use the [desktop test guide](../WINDOWS-TEST.md) instead. The two builds have different setup steps and history locations.

## Before testing

- Save a private copy of the [results form](WINDOWS-RESULTS.md). Use **Pass**, **Fail** or **Blocked** for each check. Record the exact build. An earlier result applies only to the build that produced it.
- Use a physical Windows x64 PC and an ordinary user account. Save other work. Get permission for downloads and for disconnecting external networks. Start online. Reserve an Ollama-supported GPU for B2.
- Use the launcher ZIP from a successful [Tests workflow](https://github.com/ahmetrida/milab/actions/workflows/tests.yml). Check the source commit. Compare the ZIP with a trusted SHA-256 for that same file, when supplied. An outer Actions archive and the ZIP inside it can have different hashes. Stop if the source is uncertain or a hash differs.
- When work is idle, select **Stop Workspace** in any previous launcher. Closing a browser tab can leave an older service on port 8765. Extract the full launcher ZIP into a new folder. Keep that folder for the offline checks.

A coordinator can check the ZIP in ordinary PowerShell before the walkthrough. Open its folder and use the actual filename in the command below.

```powershell
(Get-FileHash -LiteralPath '.\lilab-windows-x64.zip' -Algorithm SHA256).Hash
```

The development launcher is unsigned. If Windows, antivirus or policy blocks a step, stop and record **Blocked**. Keep protections enabled.

## A. First use

**A1 and A2.** Ask two first-time testers to try the [graphical setup](../GRAPHICAL-SETUP.md) independently on fresh standard profiles. Observe each walkthrough without coaching or terminal commands. Record each outcome separately.

1. Open **Launch LocalInferenceLab.exe**. If prompted, install Python 3.11 or newer with Tcl/Tk, reopen the launcher and confirm dependency setup.
2. Expect the browser to open the local workspace at `127.0.0.1:8765`. Open **Guided Setup**. If needed, use **Get Ollama**, start Ollama and choose **Check Again**. Missing readings should appear as unavailable or unknown.
3. In **Model Finder**, choose a purpose. Ask the tester to identify a suggested model, a memory estimate and, after A3, one measured result.

**A3.** With permission, download a small, reviewed model that fits this PC. Wait for **Installed**, select **Run Quick Check**, then **Run Benchmark**. If a suitable model is already installed, use it for later checks. Record the download as **Blocked** if no new transfer was observed.

## B. Measurements and placement

- **B1.** With the Quick Check V1 defaults, expect three prompts, three warm-ups and nine measured trials on a complete run. Inspect **Raw Trials** and **Run Conditions and Limits**. Check the runtime, settings, units and model identity where available. First output must fall between zero and elapsed time when both are present.
- **B2.** Allow time to observe a separate run by increasing **Measured Repeats** to 12 in **Advanced Settings**. During inference, look for Ollama GPU engine activity in Task Manager and check the matching model’s `PROCESSOR` column with `ollama ps`. Record GPU, Mixed, CPU only or Unconfirmed. A pass needs evidence of live GPU use. A detected device or a post-run memory reading alone is insufficient.
- **B3.** Run Exact Check V1 with one measured repeat. Enable **Add one unloaded-model trial per prompt** and **Observe Ollama allocations after the trials**. Expect three unloaded trials, three warm-ups and three measured trials if all finish. Only measured trials count towards grading. The OS file cache remains in place. Record missing observations as unavailable.

## C. Offline use, comparison and exports

- **C1.** While online, prepare two suitable local models and follow [Offline Use](../GRAPHICAL-SETUP.md#offline-use). Stop the idle workspace. On an approved test PC, disconnect external networking while keeping loopback and local Ollama available. Reopen the same launcher. Run Quick Check with each model at matching settings. Stop and reopen the workspace offline. Expect both results in **History** without another dependency install.
- **C2.** In **Compare**, select the two saved runs. Check the per-prompt pair counts and reasons for withheld differences. Deltas need at least three eligible pairs. Stop reasons and output lengths can affect eligibility. Repeat one run with a different supported **Context Length**. Compare it with its original. Expect the changed setting and no paired delta.
- **C3.** Open a saved run and export JSON, CSV and HTML. Open the text files in a text editor and HTML in the offline browser. Match the trial count and the same trial’s `elapsed_ns` against **Client timings in nanoseconds**. Check that default exports omit identifying device details, exact timestamps and answer text. Keep the files private.

## D. Cancellation and recovery

- **D1.** Reconnect when allowed. With permission, begin a different reviewed download. In the initiating session, select **Stop Waiting** during transfer. Expect **Stopped Waiting** after reload. Ollama may retain layers or continue. If the transfer finished first, record **Blocked**. Check installed models before retrying.
- **D2.** Start a longer Quick Check with up to 20 repeats. After a trial is saved, select **Request Cancellation**. Confirm the cancelled run and saved trials in **History** after restarting. Verify that a separate new run can start.
- **D3.** When idle, stop Ollama on the test PC. Check the recovery instructions in **Guided Setup**, restart Ollama and choose **Check Again**.
- **D4.** Use the isolated test database and child process in [Windows CLI Diagnostics](../WINDOWS-VALIDATION.md#cancellation-and-recovery) for an abrupt interruption. After the lease expires, verify **Interrupted** and any saved trials. If you cannot isolate the test safely, mark it **Blocked**. Leave ordinary history and running processes alone.

## E. Accessibility

- **E1.** Use Tab, Shift+Tab, Enter and Space for setup, Finder, Lab, History, Compare and exports. Check the skip link, focus visibility, focus order and keyboard scrolling of wide tables.
- **E2.** Repeat key actions in both themes at 200% browser zoom. Check that labels, controls and errors stay readable. Status must be understandable without colour.
- **E3.** Use Windows+Ctrl+Enter to toggle Narrator. Check control labels, progress, errors, cancellation and column headers. Restore the original accessibility and network settings when finished.

Record results in the [form](WINDOWS-RESULTS.md). Keep private logs, reports, paths and device identifiers off public issues.
