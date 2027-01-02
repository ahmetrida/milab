# Meridian Inference Lab Guides

I, Ahmet Rida, maintain these guides for people testing, building and reviewing Meridian. Start with the file you have. The Windows packages are unsigned development builds. Keep your security protections enabled.

## Choose Your Starting Point

| If You Have | Start Here | What Opens |
| --- | --- | --- |
| A Windows setup file | [Windows Installer](WINDOWS-INSTALLER.md) | Desktop app with your ordinary profile |
| A ZIP containing `Meridian.exe` | [Windows Test ZIP](WINDOWS-TEST.md) | Desktop app with a separate test profile |
| A ZIP containing `Launch LocalInferenceLab.exe` | [Windows Browser Launcher](GRAPHICAL-SETUP.md) | Local browser workspace |
| A source checkout | [Desktop Build](DESKTOP.md) or [Browser Workspace](WORKSPACE.md) | The interface you choose |

Before sharing a result, read [Security And Privacy](SECURITY.md). For setup help, [email me](mailto:support@ahmetrida.com). Use [GitHub Security](https://github.com/ahmetrida/milab/security/advisories/new) for a private vulnerability report.

## Understand The Results

- [Platform Support](SUPPORT.md) and [Release Readiness](release/READINESS.md) distinguish tested workflows from open checks.
- [Architecture And Measurements](ARCHITECTURE.md) explains grading, timing, storage and comparisons.
- [Model Catalogue](MODEL-CATALOGUE.md) explains downloads and hardware estimates.
- [Benchmark Variability](validation/BENCHMARK-VARIABILITY.md) shows why the same workload can give different timings.

## Build And Test

- [Contributing](CONTRIBUTING.md) and [Browser Design](design/PHASE-3.md)
- [Windows CLI Diagnostics](WINDOWS-VALIDATION.md)
- [Browser Launcher Checklist](release/WINDOWS-CHECKLIST.md) and [Private Results Form](release/WINDOWS-RESULTS.md)

## Earlier Validation Records

Each record covers the build and conditions described in it.

- [Browser Workspace](validation/WORKSPACE-VALIDATION.md)
- [Model Downloads And Launcher](validation/PHASE-4-VALIDATION.md)
- [V1 Scoring And Exports](validation/V1-VALIDATION.md)
