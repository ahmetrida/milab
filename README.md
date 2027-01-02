<p align="center"><img src="apps/desktop/assets/meridian.svg" width="88" height="88" alt="Meridian Inference Lab (MILab) Logo"></p>

<h3 align="center">
  <picture>
    <source media="(max-width: 720px)" srcset="docs/readme/title-narrow.svg">
    <img src="docs/readme/title.svg" alt="MILab: Meridian Inference Lab">
  </picture>
</h3>

<p align="center"><strong>Navigate Intelligence with Local AI Benchmarking</strong></p>

<p align="center"><img src="docs/readme/python.svg" alt="Python 3.11+" height="31">&ensp; <img src="docs/readme/ollama.svg" alt="Ollama Local" height="31">&ensp; <img src="docs/readme/sqlite.svg" alt="SQLite History" height="31">&ensp; <img src="docs/readme/flask.svg" alt="Flask Web" height="31"></p>

<p align="center"><img src="docs/readme/svelte.svg" alt="Svelte 5" height="31">&ensp; <img src="docs/readme/tauri.svg" alt="Tauri 2" height="31">&ensp; <img src="docs/readme/rust.svg" alt="Rust Desktop" height="31">&ensp; <img src="docs/readme/license.svg" alt="License MIT" height="31"></p>

<p align="center">I built Meridian to help you choose a local model, test it on your computer and compare speed with answer quality.</p>

<p align="center"><sub><strong>In Development</strong> &ensp; Local AI is available for testing. Windows development builds are unsigned. Keep security protections enabled.</sub></p>

<p align="center"><a href="#demo">Watch&nbsp;Demo</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="#start">Quick&nbsp;Start</a>&emsp; &emsp;<a href="docs/INDEX.md">Documentation</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="docs/release/READINESS.md">Release&nbsp;Readiness</a></p>

## <a name="demo"></a>Product Demo

<img src="docs/readme/milab.gif" width="960" alt="A local SmolLM2 model completes nine measured requests. Exact Check scores the answers and Meridian previews an HTML report.">

<sub>28 Seconds &ensp;·&ensp; Exact Check V1 &ensp;·&ensp; Local Linux Run &ensp;·&ensp; Playback Condensed</sub>

## Key Architectural Features

<details open>
<summary><strong>1. Model Discovery</strong></summary>

Browse the reviewed catalogue or choose an installed Ollama model. Hardware estimates help you choose what to try.

</details>

<details open>
<summary><strong>2. Repeatable Benchmarks</strong></summary>

Quick Check measures speed. Exact Check also scores short answers against fixed keys. The default plan uses three prompts, three warm-ups and nine measured requests. Use your own prompts for custom tests.

</details>

<details open>
<summary><strong>3. Results & Comparison</strong></summary>

A completed request can still have a wrong or unfinished answer. Exact Check grades visible answers that stop normally. If none qualify, accuracy is unavailable.

Compare two to five saved runs on desktop or two in the browser and CLI. Meridian withholds paired differences when conditions conflict. Preview desktop reports before saving HTML, JSON or CSV.

</details>

<details open>
<summary><strong>4. Local History & Privacy</strong></summary>

No Meridian account is required. Default history excludes raw prompts and responses. Review exports before sharing. For offline inference, download your model first, enable [Ollama Local-Only Mode](https://docs.ollama.com/faq#how-do-i-disable-ollama-cloud-features) and restart Ollama.

</details>

<details open>
<summary><strong>5. Roadmap</strong></summary>

Local AI is the first milestone. Cloud AI, AI Advisor and Energy Insights are planned.

</details>

## Technology Stack

| Layer | Technology |
| --- | --- |
| Benchmark Engine | Python, Ollama, SQLite |
| Desktop | Tauri, Rust, Svelte, TypeScript |
| Browser Workspace | Flask, Waitress, JavaScript |
| Windows Compatibility Launcher | Go, Python, Tk |

## Project Structure

| Path | Purpose |
| --- | --- |
| `apps/desktop/` | Native desktop workspace and worker packaging |
| `src/localinferencelab/` | Shared engine, CLI and browser workspace |
| `launcher/windows/` | Windows launcher for the browser workspace |
| `tests/` | Engine and integration tests |
| `docs/` | Setup, methods and validation guides |

## <a name="start"></a>Quickstart & Installation

### Option A · Browser Workspace

Install Python 3.11 or later and [Ollama](https://ollama.com/download). Start Ollama with a local text model installed. From the repository root, use a fresh virtual environment.

```sh
python -m pip install ".[web]"
localinferencelab serve
```

Open [Local Workspace](http://127.0.0.1:8765/). Keep it on this computer. Press `Ctrl+C` in the terminal to stop it.

<details open>
<summary><strong>Option B · Native Desktop</strong></summary>

Follow the [Desktop Build Guide](docs/DESKTOP.md) for Windows, macOS or Linux. The desktop build needs Node.js 24, Rust and the Python version listed for your platform. On Windows 11 x64, choose the [Installer](docs/WINDOWS-INSTALLER.md) for ordinary history or the [Test ZIP](docs/WINDOWS-TEST.md) for a separate profile. Both are unsigned. Read the Windows conditions before you proceed.

</details>

<details open>
<summary><strong>Option C · Windows Compatibility Launcher</strong></summary>

The [Windows Setup Guide](docs/GRAPHICAL-SETUP.md) opens the browser version. Extract the whole ZIP. Use Python 3.11 or later with Tcl/Tk. Stop if Windows blocks the unsigned build.

</details>

<details open>
<summary><strong>Option D · Command Line</strong></summary>

After installing the package, replace `MODEL` with an installed model tag.

```sh
localinferencelab models
localinferencelab run --model MODEL --preset exact-check-v1
localinferencelab history list
```

Run `localinferencelab history --help` for comparison and export commands.

</details>

## Workspace Navigation & Guides

[Browser Workspace](docs/WORKSPACE.md) &nbsp;·&nbsp; [Benchmark Methods](docs/ARCHITECTURE.md) &nbsp;·&nbsp; [Security & Privacy](docs/SECURITY.md)

[Platform Support](docs/SUPPORT.md) &nbsp;·&nbsp; [Windows Checklist](docs/release/WINDOWS-CHECKLIST.md) &nbsp;·&nbsp; [Contributing](docs/CONTRIBUTING.md)

## License

I, Ahmet Rida, provide Meridian under the [MIT License](LICENSE). Third-party tools, fonts, Windows components and model weights have separate terms.

## Contact

**[Ahmet Rida](https://ahmetrida.com) · Meridian Inference Lab (MILab)**<br>
*Local Inference • Repeatable Benchmarks • Offline Reports*

For security concerns, [Report A Vulnerability Privately](https://github.com/ahmetrida/milab/security/advisories/new). Keep private prompts, credentials and logs out of public issues.

[Website · ahmetrida.com](https://ahmetrida.com) &nbsp;·&nbsp; [Contact · contact@ahmetrida.com](mailto:contact@ahmetrida.com) &nbsp;·&nbsp; [Support · support@ahmetrida.com](mailto:support@ahmetrida.com)
