<p align="center"><img src="apps/desktop/assets/meridian.svg" width="88" height="88" alt="Meridian Inference Lab (MILab) Logo"></p>

<h1 align="center">Meridian Inference Lab (MILab) — Local AI Benchmarking</h1>

<h3 align="center">Navigate Intelligence.</h3>

<p align="center"><img src="docs/readme/python.svg" alt="Python 3.11+" height="31">&ensp; <img src="docs/readme/ollama.svg" alt="Ollama Local" height="31">&ensp; <img src="docs/readme/sqlite.svg" alt="SQLite History" height="31">&ensp; <img src="docs/readme/flask.svg" alt="Flask Web" height="31"></p>

<p align="center"><img src="docs/readme/svelte.svg" alt="Svelte 5" height="31">&ensp; <img src="docs/readme/tauri.svg" alt="Tauri 2" height="31">&ensp; <img src="docs/readme/rust.svg" alt="Rust Desktop" height="31">&ensp; <img src="docs/readme/license.svg" alt="License MIT" height="31"></p>

<p align="center">Find a model that fits your computer, run repeatable tests and compare speed with answer quality.</p>

<p align="center"><sub><strong>In Development</strong> &ensp; Local AI is available for testing. Windows development builds are unsigned. Keep security protections enabled.</sub></p>

<p align="center"><a href="#demo">Watch&nbsp;Demo</a> &nbsp;·&nbsp; <a href="#start">Quick&nbsp;Start</a> &nbsp;·&nbsp; <a href="docs/INDEX.md">Documentation</a> &nbsp;·&nbsp; <a href="docs/release/READINESS.md">Release&nbsp;Readiness</a></p>

---

<h2 align="center"><a name="demo"></a>Product Demo</h2>

<p align="center"><img src="docs/readme/milab.gif" width="960" alt="A local SmolLM2 model completes nine measured requests. Exact Check scores the answers and Meridian previews an HTML report."></p>

<p align="center"><sub>28 Seconds &ensp;·&ensp; Exact Check V1 &ensp;·&ensp; Local Linux Run &ensp;·&ensp; Playback Condensed</sub></p>

---

<h2 align="center">Key Architectural Features</h2>

<details align="center">
<summary align="center"><strong>1. Model Discovery</strong></summary>

<p align="center">Browse the reviewed catalogue or choose an installed Ollama model. Hardware estimates help you choose what to try.</p>

</details>

<details align="center">
<summary align="center"><strong>2. Repeatable Benchmarks</strong></summary>

<p align="center">Quick Check measures speed. Exact Check also scores short answers against fixed keys. The default plan uses three prompts, three warm-ups and nine measured requests. Use your own prompts for custom tests.</p>

</details>

<details align="center">
<summary align="center"><strong>3. Results &amp; Comparison</strong></summary>

<p align="center">A completed request can still have a wrong or unfinished answer. Exact Check grades visible answers that stop normally. If none qualify, accuracy is unavailable.</p>

<p align="center">Compare two to five saved runs on desktop or two in the browser and CLI. Meridian withholds paired differences when conditions conflict. Preview desktop reports before saving HTML, JSON or CSV.</p>

</details>

<details align="center">
<summary align="center"><strong>4. Local History &amp; Privacy</strong></summary>

<p align="center">No Meridian account is required. Default history excludes raw prompts and responses. Review exports before sharing. For offline inference, download your model first, enable <a href="https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features">Ollama Local-Only Mode</a> and restart Ollama.</p>

</details>

<details align="center">
<summary align="center"><strong>5. Roadmap</strong></summary>

<p align="center">Local AI is the first milestone. Cloud AI, AI Advisor and Energy Insights are planned.</p>

</details>

---

<h2 align="center">Technology Stack</h2>

<table align="center">
  <tr><th align="center">Layer</th><th align="center">Technology</th></tr>
  <tr><td align="center">Benchmark Engine</td><td align="center">Python, Ollama, SQLite</td></tr>
  <tr><td align="center">Desktop</td><td align="center">Tauri, Rust, Svelte, TypeScript</td></tr>
  <tr><td align="center">Browser Workspace</td><td align="center">Flask, Waitress, JavaScript</td></tr>
  <tr><td align="center">Windows Compatibility Launcher</td><td align="center">Go, Python, Tk</td></tr>
</table>

---

<h2 align="center">Project Structure</h2>

<table align="center">
  <tr><th align="center">Path</th><th align="center">Purpose</th></tr>
  <tr><td align="center"><code>apps/desktop/</code></td><td align="center">Native desktop workspace and worker packaging</td></tr>
  <tr><td align="center"><code>src/localinferencelab/</code></td><td align="center">Shared engine, CLI and browser workspace</td></tr>
  <tr><td align="center"><code>launcher/windows/</code></td><td align="center">Windows launcher for the browser workspace</td></tr>
  <tr><td align="center"><code>tests/</code></td><td align="center">Engine and integration tests</td></tr>
  <tr><td align="center"><code>docs/</code></td><td align="center">Setup, methods and validation guides</td></tr>
</table>

---

<h2 align="center"><a name="start"></a>Quickstart &amp; Installation</h2>

<h3 align="center">Option A · Browser Workspace</h3>

<p align="center">Install Python 3.11 or later and <a href="https://ollama.com/download">Ollama</a>. Start Ollama with a local text model installed. From the repository root, use a fresh virtual environment.</p>

<pre align="center"><code>python -m pip install ".[web]"
localinferencelab serve</code></pre>

<p align="center">Open <a href="http://127.0.0.1:8765/">Local Workspace</a>. Keep it on this computer. Press <code>Ctrl+C</code> in the terminal to stop it.</p>

<details align="center">
<summary align="center"><strong>Option B · Native Desktop</strong></summary>

<p align="center">Follow the <a href="docs/DESKTOP.md">Desktop Build Guide</a> for Windows, macOS or Linux. The desktop build uses Python 3.12, Node.js 24 and Rust. The Windows <a href="docs/WINDOWS-TEST.md">Desktop Test Guide</a> covers the separate test profile.</p>

</details>

<details align="center">
<summary align="center"><strong>Option C · Windows Compatibility Launcher</strong></summary>

<p align="center">The <a href="docs/GRAPHICAL-SETUP.md">Windows Setup Guide</a> opens the browser version. Extract the whole ZIP. Use Python 3.11 or later with Tcl/Tk. Stop if Windows blocks the unsigned build.</p>

</details>

<details align="center">
<summary align="center"><strong>Option D · Command Line</strong></summary>

<p align="center">After installing the package, replace <code>MODEL</code> with an installed model tag.</p>

<pre align="center"><code>localinferencelab models
localinferencelab run --model MODEL --preset exact-check-v1
localinferencelab history list</code></pre>

<p align="center">Run <code>localinferencelab history --help</code> for comparison and export commands.</p>

</details>

---

<h2 align="center">Workspace Navigation &amp; Guides</h2>

<p align="center"><a href="docs/WORKSPACE.md">Browser&nbsp;Workspace</a> &nbsp;·&nbsp; <a href="docs/ARCHITECTURE.md">Benchmark&nbsp;Methods</a> &nbsp;·&nbsp; <a href="docs/SECURITY.md">Security&nbsp;&amp;&nbsp;Privacy</a></p>

<p align="center"><a href="docs/SUPPORT.md">Platform&nbsp;Support</a> &nbsp;·&nbsp; <a href="docs/release/WINDOWS-CHECKLIST.md">Windows&nbsp;Checklist</a> &nbsp;·&nbsp; <a href="docs/CONTRIBUTING.md">Contributing</a></p>

---

<h2 align="center">License</h2>

<p align="center">Distributed under the <a href="LICENSE">MIT License</a>. Third-party tools, fonts and model weights have separate terms.</p>

---

<p align="center"><strong>Meridian Inference Lab (MILab) · Built By <a href="https://ahmetrida.com">Ahmet Rida</a></strong><br>
<em>Local Inference • Repeatable Benchmarks • Offline Reports</em></p>

<p align="center"><a href="https://ahmetrida.com">Website&nbsp;·&nbsp;ahmetrida.com</a> &nbsp;·&nbsp; <a href="mailto:contact@ahmetrida.com">Contact&nbsp;·&nbsp;contact@ahmetrida.com</a> &nbsp;·&nbsp; <a href="mailto:support@ahmetrida.com">Support&nbsp;·&nbsp;support@ahmetrida.com</a></p>
