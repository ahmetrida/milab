# Architecture

## Current Flow

I, Ahmet Rida, use a shared runner so the desktop, browser and command line apply the same measurement rules. The CLI validates a preset or custom workload and checks resource limits. The shared runner resolves the model and Ollama version, streams each trial, and persists outcomes. One experiment runs at a time per history database. The native app calls the packaged worker through private pipes. The browser workspace uses a local loopback service. See [Desktop Development](DESKTOP.md) for the Windows profiles and first-use review.

| Module | Responsibility |
| --- | --- |
| `cli` | Command options, workload choice, history actions, export policy, and actionable failures. |
| `preflight` | Bounded prompt reads, destination checks, disk reserve, and available RAM detection. |
| `ollama` | Fixed loopback operations, bounded streaming, first output timing, and validation of runtime data. |
| `core` | Model provenance, experiment budgets, trial state and durable orchestration. |
| `presets`, `evidence` and `metrics` | Immutable prompt sets, answer eligibility, summaries and backend throughput. |
| `history` | Versioned SQLite records, active job lease, cancellation requests, recovery and deletion. |
| `reports`, `comparison_reports` | Project redacted evidence into JSON, CSV and standalone HTML. |
| `comparison` | Per-prompt matched observations and descriptive deltas with explicit blockers. |

## Measurement and Compatibility

A monotonic client clock measures from the start of each request to receipt of each frame, before parsing. The `visible-text-v1` observer times the first frame, the first non-whitespace output (including thinking), and the first non-whitespace answer independently. These timestamps include transport. They cannot identify individual token boundaries. Backend rates divide positive token counts by positive phase durations. Generation speed requires at least two generated tokens. A one-token completion can have a tiny positive generation duration without any interval between tokens. Meridian retains the original counters and omits the speed when reading old trials or recording new ones. Cache reuse can affect those counters. Run elapsed time covers setup through the last runtime checks, including per-trial storage.

The `trial-evidence-v2` reader keeps execution, answer state and grade eligibility separate. Only a measured, completed, normally stopped response with visible text and a verified Exact Check or Strict Check key can be correct or incorrect. A length stop can coincide with no visible answer. Accuracy is correct divided by eligible. Coverage is eligible divided by planned. The report separately shows correct across planned. Zero eligible gives inconclusive accuracy. Quick Check and custom workloads have no scorer. Missing visibility in older records stays unknown unless the original result establishes it. Reading a record does not rewrite SQLite.

The median and range use successful measured trials. IQR appears with at least five successful measured samples. Warm-ups and failed trials remain visible. The runner stops on the first failed trial or cancellation. Timeout and cancellation can leave the daemon doing work briefly. Unloaded-model trials are optional and summarised separately. Meridian asks Ollama to unload, verifies that the model is absent, then starts the timed request. The operating system file cache is uncontrolled. The optional after-trial snapshot reports context and allocation when Ollama provides them. It does not establish placement for every trial. A digest mismatch at the final check invalidates the aggregate. Matching start and end digests do not prove immutability between checks.

Single-run JSON reports use schema version 1. [Desktop comparison exports](DESKTOP.md#preview-and-save-a-report) use a separate schema and the same paired measurements as the interactive comparison. Readers should treat missing optional fields as unavailable. CSV keeps the original columns in order and appends newer fields.

## Jobs and History

SQLite stores run metadata and each completed or failed trial in short transactions. A heartbeat renews the active lease while requests run. On history activity, a lease older than 45 seconds is marked Interrupted. Existing trials remain visible. The one-job guard applies to users of the same database. Separate databases and apps can still contend for Ollama. After a timeout the client stops waiting. The daemon may still be working.

Expired owners cannot renew, append trials or publish a late result. The final metadata and status commit in the same transaction. A failed trial write leaves only the previously committed evidence. The desktop distinguishes silence from expiry and can prepare a new reviewed run from a verified built-in test. See [Recover saved trials](DESKTOP.md#recover-saved-trials).

History omits raw prompts and generated text. Output opt-in applies to the immediate JSON export.

## Comparison and Discovery

New custom runs keep two private fingerprints in local history. The existing `prompt_sha256` records the source bytes accepted by the runner. The desktop supplies compact JSON after review. The second fingerprint, `custom_prompt_identity`, uses `ordered-utf8-v1` and SHA-256 over the decoded list encoded as compact UTF-8 JSON. This lets two new runs match across indentation and JSON escaping. Text, whitespace inside a prompt, Unicode code points, order and duplicates must still agree. A custom copy of a built-in test does not inherit its scoring key.

If either custom record predates this change, alignment still requires matching source fingerprints. An unknown or malformed identity blocks alignment. No records are rewritten. Both fingerprints can reveal whether a guessed workload was used, so keep the database private. Redacted reports omit both custom fingerprints.

The CLI can compare two saved runs with `history compare FIRST_ID SECOND_ID`. It aligns workloads by fingerprint and successful trials by prompt and repeat. Paired medians and descriptive deltas use the same usable repeat indices. The `paired-observed-v3` method reports the median of candidate minus reference differences for each prompt and metric with at least three eligible pairs. It excludes incompatible rows individually, preserving usable observations and the reason for each exclusion. Generation speed medians and pairs both require a recorded count of at least two generated tokens. Saved desktop comparisons retain their method, including [earlier v2 calculations](DESKTOP.md#single-token-responses-and-earlier-comparisons). Missing hardware, runtime, effective context or VRAM allocation evidence prevents numeric differences. Different load policies, random seeds or incompatible generation settings also withhold differences. Elapsed comparisons require normal stops, visible answers and matching positive output counts. Stream timings need compatible visibility rules. Use `--observe-runtime` on both runs to request a matching post-run snapshot. See [Benchmark Variability](validation/BENCHMARK-VARIABILITY.md) for limits. The [browser workspace](WORKSPACE.md) uses the shared design system. Finder uses local hardware probes and a [bundled catalogue](MODEL-CATALOGUE.md). Download jobs store progress separately from benchmark history. [Graphical Setup](GRAPHICAL-SETUP.md) covers launcher setup, startup, and recovery.
