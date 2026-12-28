# Meridian desktop development

This branch adds a private worker to the existing Python engine. It retains the CLI, browser workspace, Windows launcher and version 1 SQLite history. Run this from a clean checkout on each target OS. The build tools below are developer dependencies.

## Build the worker

Use a fresh, activated Python 3.12 virtual environment in the repository root.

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

## Session contract

The native host owns the process. The worker accepts one UTF-8 object per line over its inherited standard input and emits one reply per request on standard output. No HTTP server is started. The version is `1`. Input frames including the newline have a 2 MiB limit. Output frames have a 16 MiB limit. IDs are strictly increasing positive integers within the exact JavaScript range. Invalid envelopes, duplicate keys, version mismatches, replay and framing errors end the session. A failed business operation returns an error without ending the session.

- Each request includes `v`, `id`, `op` and an exact `args` object. Replies contain `v`, `id` and exactly one populated field between `result` and `error`.
- `hello`, `history`, `detail`, `compare` and `export` work disconnected. `connect` requires both acknowledgements. `refresh` rereads hardware and, when connected, local metadata. `disconnect` leaves the external runtime running.
- `review` validates a complete plan. `start` consumes its single-use review ID within five minutes. `discard` releases an unused plan. Custom prompts remain in process memory. The engine verifies the selected digest again before generation. The fixed provider accepts only the approved loopback routes. Requests are still subject to changes made outside Meridian, including changes to Ollama while a job is running.
- `activity` reads committed progress. `cancel` affects only the owned operation with that ID. `download` requires the exact allowed tag, manifest and explicit confirmation. It contacts the registry before requesting a pull. Ollama may retain layers or continue briefly after cancellation.
- End of input signals shutdown. Only owned operations are signalled. If a process dies mid-run, committed trials remain available and the existing 45-second lease expiry marks stale work interrupted.

The input protocol accepts no filesystem paths, URLs, SQL or executable names. The renderer must never be given an unrestricted pipe, file or shell API. The worker does not itself authenticate its parent. Shipping requires verification of the complete app and the packaged worker on each operating system.

## Compatibility and verification

History and downloads keep their existing paths and schema. Both job types acquire the history writer before checking for conflicts. The transfer row commits while that reservation is held. No copied history, migration or retention clock is started. Use only one version at a time. An older executable lacks the new coordination checks.

For the full Python suite use a separate environment with `python -m pip install ".[web]"` and run `python -m unittest discover -s tests -v`. Repeat on Windows, macOS and Linux. Verify unknown hardware, missing Ollama, unsupported local variants, abrupt shutdown, working offline after setup and preserved data with a disposable copy of an existing profile. A packaged smoke check is separate from a graphical test, a physical hardware test and approval for distribution.
