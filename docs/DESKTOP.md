# Meridian Desktop Development

I, Ahmet Rida, use the same Python benchmark engine in the desktop app, command line and browser workspace. The desktop combines a Svelte 5 interface with a Tauri 2 host. Its packaged worker communicates over private pipes. The Windows compatibility launcher opens the browser workspace and has a separate build.

## Before you start

Use a clean checkout and a test OS account when working with disposable data. A normal desktop launch uses the existing local profile. Keep older builds closed. Build on the target operating system with Node.js 24, npm, stable Rust and the [Tauri platform prerequisites](https://v2.tauri.app/start/prerequisites/). Windows needs MSVC build tools, the Windows SDK and WebView2. macOS needs the Xcode command line tools. On Ubuntu 24.04, install the WebKitGTK 4.1, GTK 3 and librsvg development packages.

Install build dependencies from the repository root. You can create a virtual environment on Windows without changing PowerShell's execution policy.

```powershell
py -3.14 -m venv .venv
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python --version
```

Windows packaging uses **CPython 3.14.11 x64** with OpenSSL 3.5.10 LTS and SQLite 3.50.4. Check the patch number before building. The Windows 3.12.10 installer ships an older OpenSSL branch that no longer has standard support. End users of the packaged desktop do not need a separate Python installation.

On macOS or Linux, use `python3.12 -m venv .venv` followed by `source .venv/bin/activate`.

## Build the worker

Use the fresh, activated virtual environment in the repository root.

```sh
python -m pip install --only-binary=:all: --require-hashes -r apps/desktop/worker/requirements.txt
python -m pip install --no-build-isolation --no-deps -e .
python apps/desktop/worker/build_worker.py
python apps/desktop/worker/smoke.py
```

The default smoke check opens and then removes a fresh test profile, reads all workloads and the offline discovery list and verifies that history is empty. It does not start or contact Ollama. PyInstaller produces the private, platform-specific folder under `apps/desktop/src-tauri/resources/worker`. Never commit or distribute that directory on its own. Rebuild after changing Python code or the bundled data. The build script only replaces a generated directory bearing its own marker.

To test real inference, start your separate local Ollama installation with a known local text model. This optional check sends built-in test prompts and keeps its own disposable history. It does not pull, delete or unload models. It can use substantial CPU or GPU time.

```sh
python apps/desktop/worker/smoke.py --model smollm2:135m --bank
```

The run checks Exact Check V1, three redacted exports, cancellation of a longer job, reopening the profile and a blocked comparison with a different workload. The optional `--bank` pass makes 240 short requests to exercise all 120 prompts, with a two-token ceiling. It checks execution and storage only. It cannot establish response quality, a realistic output budget or device suitability.

Add `--limits` to the real-model command to repeat Exact Check with a one-token budget. The check compares per-trial stop reasons with the measured answer counts, verifies the exclusion of unfinished answers and reopens both runs offline. The model decides whether any answers finish within the limit.

On an isolated CI host **without Ollama**, `python apps/desktop/tests/packaged_recovery.py --isolated-host` binds a synthetic service exclusively on the worker’s loopback port. It exercises cancellation, thinking-only output and abrupt worker exit against the packaged binary. It waits through the full recovery timeout and uses only a disposable profile. If the port is occupied, leave the existing service alone and use a separate host.

## Build and run the desktop

After packaging the worker, run these commands from the repository root. The same sequence works in PowerShell and a POSIX shell. Stop if a command fails.

The host build checks the worker staged beside the executable against the packaged worker. An incremental build can retain files removed in a newer worker. If the check reports a mismatch, use a fresh, empty Cargo target directory for the rebuild and subsequent run. Leave the existing output available for inspection. Do not mix files from different builds or change the expected fingerprint.

```sh
cd apps/desktop
npm ci --ignore-scripts --no-audit --no-fund
npm run format:check
npm run check
npm test
npm run build
cd src-tauri
cargo test --locked
cargo run --locked
```

Expect one native window on Overview. A second launch should focus it. Closing the window stops the owned worker and leaves a separately installed Ollama running. If the worker integrity check fails, rebuild the worker and host together from trusted sources. If assets are missing, run `npm run build` in `apps/desktop` again before building the host. A Cargo debug executable depends on its adjacent resources. Copying it alone will break the app.

Run renderer tests from `apps/desktop` after the build.

```sh
npx playwright install chromium
npm run test:ui
```

These tests use a fresh local profile and the packaged engine. They replace the native command transport and file picker. Some cases also simulate changing model lists or storage failures. Set `$env:MERIDIAN_TEST_MODEL = "smollm2:135m"` in PowerShell before running them to exercise real inference if that model is installed. Omit the variable to skip live inference. The Linux desktop CI job also runs the compiled Tauri window with WebKitGTK under a private virtual display. It checks the worker, empty SQLite history, setup controls, navigation, second launch and offline report previews in a disposable profile. Windows and macOS compile the host and run native tests. Physical hardware, installers and assistive technology still need separate checks.

## When another application changes the installed models

While connected and idle, Meridian checks the local Ollama list when you enter **Model Library** or **Benchmark Lab** and when you return to either screen from another window. You can also choose **Refresh**. A check reads model and device information without downloading a model or starting a generation. It leaves an open review alone. The engine verifies the approved model again before starting.

The timestamp marks the last successful check. Counts refer to tags, so a rename may appear as one removal and one addition. If the selected model disappears, changes digest or becomes unusable, choose a model again. Your prompts and settings stay in place. If a pinned model cannot be verified on connection, select a model yourself or use **Settings → Local AI → Clear preference**. A failed connection means the list is unknown. Reconnect before relying on it.

Ollama 0.40.26 can list a literal tag ending in `:local` yet resolve it to the same name ending in `:latest` when asked for model details. Meridian explains this ambiguity in the library and prevents a run with that tag. Select a different, explicit installed tag whose identity you can verify.

Automatic selection considers identified, installed variants with a **Recommended** fit. A task benchmark also requires a match in the task list. Among matches the smaller variant comes first. This is a starting point for testing. A verified preference takes precedence, with a warning if task or fit evidence is missing. When memory appears insufficient, choose manually after checking the device. Changing tasks keeps manual selections and models copied from earlier results.

## Checking device readings and fit

On **Overview**, open **Your device** to inspect the timestamp, the last physical memory readings, model drive estimate and individual NVIDIA devices. **Refresh readings** works offline. While connected it checks the local model list too. A missing NVIDIA tool, a timeout and incomplete readings have different explanations. Free memory greater than a device's total is discarded. A missing reading cannot establish that the device is absent.

Hardware fit is advisory. For five minutes after a reading, the short-context screen uses the listed weight size, a provisional 384 MiB allowance and a separate reserve of 512 MiB on one NVIDIA device or 768 MiB in system RAM. The two pools are evaluated separately. A limited Linux memory group can make the estimate uncertain. Its usage includes cache and the service can run under a different limit. A context above the 4,096-token default gets a separate warning at review.

Old or invalid timestamps suppress automatic suggestions and show **Unverified**. A worker clock up to one second ahead is treated as current to allow for rounding. A clock correction cannot extend the five-minute timer. Expiry itself makes no runtime request. Choose **Check fit** in the Lab or open a model's fit label in the Library to refresh. A new reading cannot prove which device Ollama will use or guarantee that a workload fits.

## Reading the memory evidence from a benchmark

Open a saved result in **Benchmark Results** and expand **Memory readings for this run**. This view works offline and uses only the saved record. **Before testing** shows available system RAM from the startup check for that run. **After the trials** shows the loaded model size and VRAM allocation reported by Ollama when **Record a runtime snapshot** was enabled. Meridian records the time each check returned. Older results can have values without those times.

The after-trial check uses the existing local `/api/ps` request. It requires a single matching tag and digest. The local view also checks the saved source and identity at both ends of the run. A reported zero is distinct from an absent value. Conflicting sizes, such as a VRAM allocation larger than the total size, are withheld. Stopping a benchmark can prevent this check. A missing snapshot leaves saved trials intact.

The two checks answer different questions. Available RAM describes the whole host. The reported model size can include VRAM, so adding them double-counts memory. A single snapshot cannot establish peak usage, per-trial placement, GPU utilisation or power. Observation times and amounts stay out of HTML, CSV and JSON reports. The existing public context and VRAM allocation flag remain available for comparison when supported.

## Checking an interrupted model download

Open the last transfer in **Model Library** and refresh the installed list. The transfer record describes what Meridian observed. The current model check compares the installed digest with the current catalogue. If they match, there is no need to download again. If the tag has a different identity, inspect the source before use. The original transfer record stays unchanged.

**Stop waiting** closes the owning session's request. Ollama can keep layers or continue work for another client. The local model list cannot show every in-progress transfer. If no installed copy is listed, check the other client before deciding whether to retry. Reopening the app or refreshing never starts a download.

A confirmed download checks the registry manifest and then the installed list again. A matching installation skips the pull. A conflicting identity, unreadable list or insufficient free space blocks it. The progress bar shows layer bytes reported by Ollama, which may include cached layers. Only a matching installed digest confirms installation.

## When history storage is low

The desktop checks free space on the history drive at review and again before reserving a run. The estimate allows 1 MiB for metadata plus 2 KiB per planned trial, including warm-ups and cold starts. This check cannot reserve space or detect every quota. A refused start keeps the Lab draft. Restore space or folder access and review again.

If a later write fails, Meridian stops the benchmark and counts only committed trials. If even the final status cannot be saved, the window shows **Benchmark stopped · status not saved** and pauses polling. Restore storage and choose **Check progress**. This retries the interruption record for that run only. It never repeats a generation request or replaces a terminal result from another session.

If the worker already closed, the temporary notice is lost. After restoring storage, reopen history and allow the normal 45-second recovery period. If the drive is unreadable, keep the profile intact until access is restored. Do not delete the database or its companion files to make room.

## Recover saved trials

1. Reopen Meridian. If the local worker stopped responding, choose **Reopen local history**. This starts offline. Review any operation that was in flight before trying it again.
2. Choose **View progress** for active work. A session can stop only its own requests. After eight seconds without a signal, Meridian shows **Waiting for an update**. If 45 seconds pass without a signal, it marks the operation interrupted at the next check. Ollama may still be working. Refresh the Model Library before retrying a transfer.
3. Use **Review saved trials** on Overview or open the run in **Benchmark Results**. The saved total includes warm-ups, cold starts and measured attempts. A run can stop during a warm-up or between requests without cancelling a measured request. For an interrupted run Meridian cannot tell whether an unrecorded request reached the model.
4. To make a separate draft, expand **Prepare another run** and choose **Use settings in Lab**. Meridian checks the built-in workload version and prompts. A larger output limit is optional when an answer was cut off and the context permits it. Cold start stays off unless you opt in again. Custom prompt text must come from your current draft or original file.
5. Reconnect when ready. Check the model and settings, then review before starting. A changed model requires a new selection. The earlier evidence remains available, including when different settings prevent a timing comparison.

Closing the window asks before stopping owned work or discarding an unsaved custom draft. Choose **Keep working** to return. Closing does not shut down Ollama. Drafts live in the open window and cannot survive an application crash.

## Windows validation packages

[Windows test steps](WINDOWS-TEST.md) cover the separate unsigned development ZIP. The desktop workflow builds it only for same-repository pull requests with a head branch beginning `build/windows-validation`. The additional Windows host enables the `windows-validation` Cargo feature. Tauri uses a separate application identifier for WebView2 and single-instance handling. The worker receives a fixed test subdirectory of local app data. Missing or redirected test directories cannot fall back to ordinary history.

The test ZIP requires a separate review of the Windows component conditions before the native host accepts any worker, report or external link request. Declining closes the app. A successful decision writes the SHA-256 of the reviewed `01-terms.txt` under `%LOCALAPPDATA%\MeridianValidation`. Only this revision can reopen the test profile without another prompt. The file is local state. It cannot authenticate a person or prove legal consent.

The ordinary installer presents the conditions during setup. Neither package grants permission to contact Ollama at this step. Both connection checkboxes start clear for revision 3. Only a successful connection records that revision. See [Security And Privacy](SECURITY.md) for what is stored.

The Windows runner declines the first-use review, checks that the test profile stayed closed and then accepts on a fresh launch. It checks the stored revision, opens the extracted app, checks the worker, reopens a saved comparison and verifies recovery. It then rebuilds the ordinary host without the validation feature and compiles a [per-user installer](WINDOWS-INSTALLER.md) with a checksum-pinned copy of NSIS. It verifies installation, refusal to overwrite, startup, uninstall, preserved history and reinstallation on that disposable runner. Physical Windows acceptance, public distribution and signing remain separate decisions.

The workflow retains the installer candidate, the test ZIP and an executable-free review archive for 14 days. `ARTIFACTS.sha256` covers both binaries. `SHA256SUMS.txt` covers each payload before installation. NSIS generates a separate uninstaller. An Actions artifact is a test output, not a published release.

## Choose a grading method

| Workload | What is evaluated | Default requests |
| --- | --- | --- |
| Exact Check V1 | Three original questions, case folded with spaces around commas normalised | 3 warm-ups and 9 measured |
| Strict Check V1 | Ten integer answers and eight text transformations or extractions. Leading and trailing whitespace is trimmed. Case, punctuation and internal spacing must match. | 18 warm-ups and 54 measured |
| Complete benchmark | All 120 original prompts. No correctness score. | 120 warm-ups and 360 measured |
| Task benchmark, Quick Check V1 or custom | Execution and timings. No correctness score. | See the plan before starting |

Strict Check is a separate selection from the original bank. The 18 positions are P085–089, P091, P093–096, P109–111 and P115–119. The other three draft keys were set aside. P090 repeats the answer as the final price, P092 includes the solution as a constant in the question, and P120 returns the same initials in either order. Extraction requests intentionally contain the source text. Difficulty levels describe the tasks as written and have no population calibration. The questions are public. Neither a correct match nor repeated answers establish reasoning ability or absence of training overlap.

The engine checks the preset, ordered text and fingerprint before using a key. The two scoring methods have distinct identifiers. Copying a prompt creates an ungraded custom test. Each grade requires a completed measured request, visible answer, verified normal stop and recorded grade. Accuracy divides correct by eligible. Coverage divides eligible by planned. No eligible answers means inconclusive. Compare coverage alongside time, especially when changing the output cap.

### Read the timing and memory evidence

**Where the time went** separates warm-ups, unloaded trials and measured requests. Durations from Ollama and elapsed times from the client can overlap. The denominator for each timing is the number of saved attempts in that group. The middle-half spread requires five elapsed timings.

With **Record a runtime snapshot** enabled, the desktop samples system CPU counters around measured calls and available RAM immediately afterwards on Windows and Linux. CPU use is the median of usable per-call busy fractions, with each interval given equal weight. Windows uses the counters returned by GetSystemTimes, which can cover a processor group on larger systems. Linux excludes idle and I/O wait and avoids counting guest time twice. Counters can include other apps and a different memory domain from Ollama. Unsupported and zero-length intervals are omitted. RAM readings can miss short peaks. These observations stay in the profile and are omitted from shared reports.

The hardware fit screen keeps host and graphics budgets separate. The weight format is checked at review and again before generation. **Variant and memory history** selects up to three nearby contexts from the 100 most recent completed runs. Each must have the same model tag, digest, format and runtime version with a dated, consistent allocation snapshot. It never extrapolates memory use at a different context. A previously observed allocation cannot guarantee a new run will fit.

## Preview and save a report

1. Open a finished run in **Benchmark Results** and choose **Export**. For comparisons, choose two to five runs and click **Compare selected**, or reopen a saved comparison. Then choose **Export comparison**. Both routes work with Ollama stopped.
2. Select **HTML**, **JSON** or **CSV**. Review the document or its complete text. Use **View source** to inspect the HTML markup. The local name stays in history. Reports may still reveal settings, timings and test outcomes.
3. Choose **Save** for the selected format. Pick a new local filename in a trusted folder. Cancelling leaves the preview open. If the evidence has changed, choose **Refresh preview** and review it again. The desktop never overwrites an existing file.
4. To print or save a PDF, open the saved HTML in a browser. Expand the sections you want to include and turn off browser headers and footers to keep file paths out of the printout. This uses the browser's print service. There is no native PDF writer.

The first run is the reference. Each later run is compared only with that reference. The report includes all measured metrics, regardless of which one is selected on screen. Negative time differences indicate a shorter wait for the candidate. A missing difference is explained in the report. It does not imply a tie.

History and comparison slots show each recorded output limit. A missing or conflicting limit is unavailable. When generation settings differ, the desktop lists the changed controls beside the reference. For example, a one-token answer can end sooner because it was cut short. The app keeps the measured times but withholds the paired difference. Expand **Exclusions** to see why individual repeats were excluded. In Exact Check, **No eligible answers** means there was nothing to grade for that prompt. A score of **0 / 3** means three answers were graded and none matched.

Comparison JSON uses `meridian-comparison-v1` with ordered runs, per-reference pairs, method and redaction versions. It uses zero-based prompt indices. HTML and comparison CSV display one-based prompt numbers. CSV includes units and one row per prompt and metric, or a summary row when a pair has no aligned measurements. Single-run CSV keeps the original zero-based index and has one row per trial. None of these reports is a restorable history backup.

Choosing export during a linked deletion cancels the pending confirmation. A subsequent deletion requires a new review. Missing sources and unsupported methods remain unavailable for export.

### Single-token responses and earlier comparisons

The runtime can report a tiny positive generation time for a single token. A single token has no interval between tokens. Meridian keeps the count and duration but leaves **Generation speed** blank in CSV, null in JSON and unavailable in the app and HTML. This depends on the number actually generated, even when the requested limit is higher. The stop reason and answer evidence still determine scoring. Prompt speed, elapsed time and time to first answer are independent measurements.

Current comparisons use `paired-observed-v3`. Both observed medians and paired generation speeds require at least two generated tokens per trial. Open a saved `paired-observed-v2` comparison to see its earlier calculations and a warning about one-token speeds. Exports keep the displayed method. Choose **Compare with current method** to recalculate offline in the same order. **Save comparison** creates a separate entry. The old selection, its name and all source trials stay intact.

## Session contract

The native host owns the process. The worker accepts one UTF-8 object per line over its inherited standard input and emits one reply per request on standard output. No HTTP server is started. The version is `1`. Input frames including the newline have a 2 MiB limit. Output frames have a 16 MiB limit. IDs are strictly increasing positive integers within the exact JavaScript range. Invalid envelopes, duplicate keys, version mismatches, replay and framing errors end the session. A failed business operation returns an error without ending the session.

- Each request includes `v`, `id`, `op` and an exact `args` object. Replies contain `v`, `id` and exactly one populated field between `result` and `error`.
- `hello`, `history`, `detail`, `compare`, `export` and `export_comparison` work disconnected. `connect` requires both acknowledgements. `refresh` rereads hardware and, when connected, local metadata. `disconnect` leaves the external runtime running.
- Only the native `preview_report` and `save_report` commands can construct worker exports. They take a run ID or an ordered comparison selection with its method, plus a format. Saving supplies the preview digest as well. Rust recomputes SHA-256 over the worker's freshly generated UTF-8 bytes before opening the native picker. A mismatch stops the save. The renderer cannot supply file contents or a destination path.
- `comparisons` and `open_comparison` read ordered selections offline. `save_comparison` and `rename` require valid, current sources or revisions. `review_delete` identifies the record and all affected comparisons. A confirmation expires after five minutes, is single-use, and is rejected if the reviewed links or names changed. `discard_delete` cancels it.
- `estimate` counts requested trials without contacting a runtime. `review` validates a complete plan. `start` consumes its single-use review ID within five minutes. `discard` releases an unused plan. Custom prompts remain in process memory. The engine verifies the selected digest again before generation. The fixed provider accepts only the approved loopback routes. Requests are still subject to changes made outside Meridian, including changes to Ollama while a job is running.
- `activity` reads committed progress. It distinguishes all saved trials from measured completions, normal answers, thinking-only output and truncation. Some counts overlap. `cancel` affects only the owned operation with that ID. `download` requires the exact allowed tag, manifest and explicit confirmation. It contacts the registry before requesting a pull. Ollama may retain layers or continue briefly after cancellation.
- The native `draft` command carries one Boolean for the close warning. The host protects pending starts and writes during close and quit. End of input signals shutdown of owned operations. The supervisor never resends a request with an unknown outcome. After losing its child, only a new `hello` may start a worker. It clears pending approvals and the runtime connection.

The input protocol accepts no filesystem paths, URLs, SQL or executable names. The renderer must never be given an unrestricted pipe, file or shell API. The worker does not itself authenticate its parent. Shipping requires verification of the complete app and the packaged worker on each operating system.

## Compatibility and verification

History and downloads keep their existing paths and schema. Both job types acquire the history writer before checking for conflicts. The transfer row commits while that reservation is held. No copied history, migration or retention clock is started. Use only one version at a time. An older executable lacks the new coordination checks.

Run titles and comparison names live in `history.sqlite3.saved.sqlite3` beside the original database. The first named edit creates this private index. Each comparison records its method and two to five run IDs in order. Missing sources and earlier methods are flagged. The desktop never substitutes another run or silently recalculates an older method. Back up the entire closed profile together. No automatic migration or recovery copy is created by this feature.

Linked deletion takes the existing history writer and uses an attached SQLite transaction with rollback journals. Unsafe journal modes block deletion. The current CLI and browser reject linked deletion and direct the user to the desktop review. Older executables lack this guard. Avoid editing the same history with an older build. External reports and backups are independent. If the optional index is damaged, the desktop can still read original measurements. Preserve both files for recovery.

For the full Python suite use a separate environment with `python -m pip install ".[web]"` and run `python -m unittest discover -s tests -v`. Repeat on Windows, macOS and Linux. Verify unknown hardware, missing Ollama, unsupported local variants, abrupt shutdown, working offline after setup and preserved data with a disposable copy of an existing profile. A packaged smoke check is separate from a graphical test, a physical hardware test and approval for distribution.

## Check both user journeys

Use a disposable profile. Keep the first attempt unaided. Record the OS, app revision, Ollama version, model variant, observed outcome and any point where help was needed. Avoid sharing prompts, tags for private models, personal paths or identifiable screenshots.

| Action | Expected outcome |
| --- | --- |
| Open Overview with Ollama stopped. Try both agreements separately and read a linked document. | Connection requires both controls. Returning from a document preserves choices. Learning and saved results remain accessible. |
| Start the local service, connect and choose a task. Inspect the suggested variant or use Model Library. | Source, fit and installation are distinct. Missing readings remain unavailable. A download requires separate confirmation. |
| Choose an installed model and Exact Check. Review the default plan. | Three prompts, three measured repeats and three warm-ups give 12 trials. The cold-start option adds three more. |
| Finish the run and inspect the summary. Repeat with an output limit of one. | Completion and eligibility remain separate. A length stop cannot earn a grade. Zero eligible answers are inconclusive. |
| Compare the two saved runs, then export a redacted report. Cancel the file picker once. | The changed limit blocks unsupported differences. No file is written on cancel. An existing report stays intact. |
| Name the comparison, close and reopen Meridian, then select it. Rename one run and search for the new name. | The original order and reference survive. The title appears in history but stays out of redacted exports. |
| In the disposable profile, review deletion of a linked run and cancel. Delete just the comparison. | The review lists affected comparisons. Cancel preserves both. Removing only the comparison leaves the individual records. |
| Export the comparison, switch formats and cancel the picker. Save and reopen all three formats offline. | The document matches its preview. Check reference order, units, withheld differences and redaction. Returning restores the selected measurement. |
| In the disposable profile, start reviewing deletion of a linked run and export a linked comparison. | Back returns to the run. Nothing was deleted. A new review starts with linked deletion unchecked. |
| Start a longer run, navigate away, return to progress and cancel. Stop and reconnect from the same screen. | Committed trials remain in history. The external runtime stays available. A new run requires a fresh review. |
| Repeat using the keyboard, reduced motion, a narrow window and OS scaling. | Focus is visible, controls are reachable, and no content depends on animation. |

For a technical pass, use an externally installed text model, edit a decimal temperature, inspect the digest and settings, then compare repeated runs of the same variant. Record differences withheld by the method as well as differences shown. Do not interpret one machine's timings as a general model ranking.

## Offline profile checks and update review

In **Settings → Recovery and updates**, **Check local profile** reads preference storage and requests the first pages of history and comparisons independently. The usual expired-session recovery applies when opening history. A readable list cannot establish the integrity of every record. The check sends no model requests, opens no websites and performs no repair. If preferences cannot be saved, changes remain active in the current window. Restore access, choose **Retry saving preferences** and confirm the defaults after reopening.

**Verify Meridian** opens the offline package guide. Opening the releases page is a separate action. Keep a complete copy of the closed profile, including any saved comparison index and database companion files. Webview preferences and model weights use separate storage. No schema migration is part of this change.

## Model download evidence

The four managed variants have offline licence files in `apps/desktop/assets/model-terms.json`. Bind each text to its manifest and licence-layer digest. When updating the catalogue, add the configuration and all listed layer sizes to the download total. Recheck the registry, copy the actual licence text unchanged and rerun the catalogue and renderer tests. A matching manifest cannot establish licence compliance or the validity of linked terms.

The download display estimates time from observed changes in layer bytes over several polls. Reused layers can advance without equivalent traffic. A stall, inconsistent counters or the verification stage removes the estimate. Always check the installed digest before using the model. The setup guides present commands as text only.

## Review the notices for a build

All eight documents are available during connection setup, model download review and **Settings → About Meridian**. Opening a document never grants consent. Use **Done** or Escape to return to the originating control. An external site opens only when you choose its link. Use [GitHub Security](https://github.com/ahmetrida/milab/security) for private reports.

When you change the terms or usage conditions, increment `agreementRevision` in `apps/desktop/src/preferences.ts` and test earlier preferences. From `apps/desktop`, run `node windows/documents.mjs NEW_FOLDER` with a new directory. Review each text and any altered third-party material against its source. Update `windows/document-hashes.txt` only after review. The first hash also identifies the Windows component review. Restore the exact third-party texts if the change was accidental.

The Windows packaging step associates build inputs in `build-inputs.cdx.json` with entries in `THIRD-PARTY-NOTICES.txt`. It uses package notices first. For a missing notice, `apps/desktop/windows/inventory.py` requires a reviewed match for that exact version. On dependency updates, check the archive, publisher, revision and licence before updating any matching text or digest. A build input may be a tool used only during compilation.

- The Rust packages for alloc-stdlib, tauri-plugin and WebView2 use repository notices from pinned upstream revisions. The tauri-plugin notice uses its MIT option.
- The selectors crate uses the full MPL 2.0 text also supplied by cssparser. Its source link points to the corresponding crate version.
- The is-reference and locate-character archives declare MIT and identify their author in package metadata. The notice separates this attribution from the standard permission text.

Before distribution, compare the extracted files with the package manifest, confirm runtime redistribution rights, and review the exact notices, model policies and source availability. Automated checks verify association and integrity. They cannot establish legal approval.

The Windows job generates `documents/` from the desktop imports using `node windows/documents.mjs <new-directory>` in `apps/desktop`. Both Windows builds must match `windows/document-hashes.txt`. After a change, compare the rendered texts with the product, review the applicable conditions, then update the hashes. A change to either accepted text needs a new revision in `src/preferences.ts`. The app keeps the other preferences and asks again before connecting.

`SOURCES.txt` lists the exact MPL source archives and Cargo checksums. `THIRD-PARTY-NOTICES.txt` includes the Python Windows conditions, OpenSSL licence and relevant package notices. The Windows SDK's WebView2 loader has its own licence and notices alongside the Rust bindings. Verify its x64 static library against the exact Microsoft NuGet package in `SOURCES.txt` when updating. The build drops system API sets and the separately installed Visual C++ runtime before fingerprinting the worker. It rejects changes to runtime versions, the DLL list or Windows terms. Update the Windows interpreter pin, checks and notices together. Check the exact compiled assets, source obligations and redistribution rights before release.
