# Security And Privacy

I, Ahmet Rida, maintain [Meridian Inference Lab](https://github.com/ahmetrida/milab). I do not receive your desktop history through the app. Meridian includes no advertising or usage analytics. Your local model service, operating system, browser and sites you use have separate settings and policies.

## Before Opening A Windows Package

Both test packages are unsigned. Compare the filename, source revision and full SHA-256 with the matching successful build. A signed Git commit authenticates a source record. A checksum identifies bytes. Neither provides a Windows publisher signature. Keep SmartScreen and antivirus on. Stop on any warning, mismatch or unexpected administrator prompt.

The [installer](WINDOWS-INSTALLER.md) presents the component conditions in setup. The [test ZIP](WINDOWS-TEST.md) asks before opening its isolated history. It stores only the terms checksum for this choice. Closing the review leaves history closed. A new revision requires another review. The file cannot prove who made the decision.

Connecting to Ollama is separate. Both boxes start clear for a new revision. Preferences remember the accepted connection revision after a successful connection. Resetting preferences clears that decision and keeps the separate Windows record.

## Where Data Goes

| Action | Data and destination |
| --- | --- |
| Open saved results | Meridian reads the local profile. No Ollama connection is required. |
| Connect or refresh | The app reads local model information from `127.0.0.1:11434`. |
| Run a test | Prompts go to the local Ollama service. Check the service’s cloud and logging settings before sending private information. |
| Confirm a model download | Meridian checks the selected manifest at `registry.ollama.ai`. Ollama fetches model files. The registry can see your IP address and requested model. |
| Open an external link | Your browser contacts the destination. The site can receive your IP address and request. |
| Send a report or email | I receive the details you choose to send. GitHub Issues are public. Use the private channel below for vulnerabilities. |

## Trust Boundaries

The CLI uses fixed HTTP routes on IPv4 loopback. It ignores environment proxies, rejects redirects and rejects cloud tags and entries with remote metadata. It cannot attest to the daemon's cloud settings or outbound traffic. Configure the daemon for local-only mode before relying on offline inference. Keep it on loopback. [Ollama Cloud Settings](https://docs.ollama.com/faq#how-do-i-disable-ollama-cloud-features)

Prompts and responses are untrusted. They never trigger commands, plugins, downloads, or filesystem operations. Prompt injection may change the generated answer. HTML escapes dynamic data and restricts content to inline styles and local markup. CSV quotes formula-like strings with a leading apostrophe. Responses and error bodies are excluded from error messages.

## Resource and File Limits

- Prompt input must be a regular file. Reads stop at 1 MiB plus one detection byte. A workload accepts up to 100 nonempty prompts of up to 16,000 characters, 20 measured repeats per prompt, and a 2,048 token output cap per request.
- Metadata and complete generation streams are capped at 8 MiB each. Each stream frame is capped at 256 KiB. Explicitly retained output text is capped at 8 MiB per experiment. The runner rejects malformed or incomplete responses.
- The request deadline defaults to 300 seconds and accepts 1–600. The experiment deadline defaults to 1,800 seconds and accepts 1–7,200. When either budget expires, the CLI stops waiting. Ollama may still be completing work. Failed and interrupted runs preserve recorded trials in SQLite. Use the run status to distinguish partial records.
- Preflight rejects available host RAM below 256 MiB where a reliable probe exists. Export preflight reserves disk space for trial data and optional output. Available resources can change once a run starts. Passing preflight does not guarantee that the model will fit.
- Reports are written to a temporary file in the destination folder, then published when complete. Existing files require `--overwrite`. Reject output symlinks and paths that identify the input. On POSIX the no-overwrite publication uses filesystem hard-link support. If the destination filesystem lacks it, use a supported local volume. Destination folders must be trusted.

## Retention, Deletion, And Export

The desktop saves preferences, optional model choices and lesson progress in the webview. Local history can include identifiers, model names, timestamps, hardware details, settings, prompt fingerprints, outcomes and optional resource snapshots. A guessed prompt can match its fingerprint. Run names and comparison details stay beside history. Saved results have no automatic expiry.

Uninstalling the Windows app preserves profiles and exports. Deleting a record cannot securely erase the disk or other copies. Keep backups private. The [Windows installation guide](WINDOWS-INSTALLER.md) lists the ordinary and isolated data locations.

SQLite history stores run conditions and trial metrics in the operating system app data folder by default. Use `--history-db` to choose another private location. Input files remain where selected. Raw prompts are processed in memory. Scores and timing remain in history, while generated answers do not.

The [desktop report preview](DESKTOP.md#preview-and-save-a-report) and save commands accept only local record selections and supported formats. Both commands use the same worker projection. A sandboxed inline frame displays the script-free HTML preview. Its document has no authority to invoke native commands. The native host checks the preview digest before offering a destination and preserves existing files. This check detects a different export between preview and save. It cannot authenticate the original experiments.

Desktop reports omit local record IDs and titles. A single-run report can identify a reviewed public model and built-in workload. Comparison exports use neutral slot names and omit all model names and fingerprints. Settings, measured outcomes and differences in conditions can still reveal information. Review the preview before sharing and avoid sensitive filenames.

CLI and browser JSON retain the run ID for compatibility. CLI and browser exports omit detailed host information, exact timestamps, and custom prompt fingerprints. A model name and digest appear together only when they match a reviewed public catalogue entry. Built-in preset hashes remain available for reproducibility. Comparison output uses the recorded conditions for decisions and removes private details from its printed result. `history show` and the browser’s local Run Detail can show private diagnostics. Keep those views on the test machine.

`--include-output` adds answer text to an explicitly private JSON export. Review any data before sharing. Deleting a saved run removes its local records and linked desktop comparisons after review. Deleting a comparison keeps its source runs. Backups, exports, Ollama logs, and operating system caches have separate lifecycles.

## Reporting

[Report a vulnerability to me privately](https://github.com/ahmetrida/milab/security/advisories/new). If GitHub’s private form is unavailable, email [contact@ahmetrida.com](mailto:contact@ahmetrida.com) to request a secure channel. Keep technical details out of that email. For ordinary help, use [support@ahmetrida.com](mailto:support@ahmetrida.com).

Send only the affected version, a redacted description and the least information needed to reproduce the issue. Leave out credentials, prompts, model IDs, full logs and profile folders. For a privacy question about something you sent me, contact me without resending the data.
