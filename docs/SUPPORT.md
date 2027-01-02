# Support And Platform Coverage

I, Ahmet Rida, maintain Meridian Inference Lab. I offer support as time permits, without a guaranteed response time. These Windows packages are unsigned development builds.

## Get Help

- **Setup or a failed run** — [support@ahmetrida.com](mailto:support@ahmetrida.com). Include the version, operating system, last successful step and a short description of what happened.
- **General or privacy questions** — [contact@ahmetrida.com](mailto:contact@ahmetrida.com) or [ahmetrida.com](https://ahmetrida.com).
- **Security concerns** — [Report A Vulnerability Privately](https://github.com/ahmetrida/milab/security/advisories/new). Follow [Security And Privacy](SECURITY.md) if the form is unavailable.

Do not send credentials, prompts, unedited screenshots, device IDs, database files or raw logs. GitHub Issues are public.

## What Has Been Tested

| Area | Evidence | Still To Check |
| --- | --- | --- |
| Native Windows app | I tested an earlier portable build on Windows 11 with local Ollama. I checked scoring eligibility, different output limits, cancellation and offline reopening. | Physical checks for each new candidate |
| Windows installer | Hosted tests cover installation, conflicting files, removal, preserved history and reinstallation. | Real-device setup and publisher trust |
| CLI and browser | Automated fixtures run on Linux, macOS and Windows. Live Linux CPU tests covered models, downloads, cancellation, comparison and export. | Live macOS inference and physical Windows network isolation |
| Browser launcher | A hosted Windows job checks the executable and extracted bundle. | Clean-profile graphical setup |
| Hardware | Memory estimates and runtime snapshots are available where supported. | Physical Windows GPU placement and repeated measurements |
| Accessibility | Keyboard, contrast and narrow layouts have automated coverage. | Windows Narrator, zoom and first-time use |

A completed hosted check applies to its exact build. See [Release Readiness](release/READINESS.md) before relying on a result. The [Desktop Test ZIP](WINDOWS-TEST.md) and the [Browser Launcher Checklist](release/WINDOWS-CHECKLIST.md) have different purposes.
