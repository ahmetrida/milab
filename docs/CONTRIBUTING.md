# Contributing

I, Ahmet Rida, welcome focused fixes and reproducible test reports. Please explain what changed for the person using Meridian. For security concerns, [contact me privately](SECURITY.md#reporting).

## Set Up the Project

Use Python 3.11 or later. From the repository root, install the app with its browser dependencies and run the test suite.

```sh
python -m pip install -e ".[web]"
python -m unittest discover -s tests
```

The test suite uses local fixtures and needs no model weights. To check a change with real inference, install Ollama and a local model. See [Graphical Setup](GRAPHICAL-SETUP.md) or [Browser Workspace](WORKSPACE.md).

## Report a Problem

Include the affected feature, a short set of steps, and the expected and observed result. Give the app and Ollama versions if known. Share only anonymised examples. Keep raw prompts, answers, logs, local paths and device details private. See [Security and Privacy](SECURITY.md) for private vulnerability reporting.

## Submit a Change

Describe the user-visible change and the checks that ran. Update relevant guides when a command, option, or limit changes. Check the [Architecture](ARCHITECTURE.md) before changing shared CLI and browser behaviour. Review [Model Catalogue Policy](MODEL-CATALOGUE.md) for catalogue changes.

For benchmark changes, record the workload, settings, runtime version, repeat count, and timing units. Separate fixture results from real inference. Report failed and missing trials. Include the tested conditions with any comparison and disclose what the test did not control. See [Benchmark Variability](validation/BENCHMARK-VARIABILITY.md) and the [Windows checklist](release/WINDOWS-CHECKLIST.md).

## Release versions

Use a short name such as v1.0 in documentation. Use all three [Semantic Versioning](https://semver.org/) fields in release tags and versioned download names. For example, a first candidate could use `v1.0.0-rc.1` and the corresponding [Python version](https://packaging.python.org/en/latest/specifications/version-specifiers/) `1.0.0rc1`. These examples do not announce a release.

After v1.0.0, increment the patch for compatible fixes, the minor version for compatible features and the major version for breaking changes. Version benchmark presets, scoring methods and report schemas independently so earlier results remain interpretable.
