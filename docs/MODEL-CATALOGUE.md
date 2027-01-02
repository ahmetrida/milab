# Model Catalogue

I, Ahmet Rida, include a small catalogue to help you choose what to try. I do not bundle model weights or grant rights to them. Finder can show installed tags and the bundled catalogue without an external connection. A catalogue entry records an exact reviewed tag, registry manifest SHA-256, download and weight sizes, and an Ollama library link. The source date is shown in Finder. A stale catalogue remains useful as an estimate and is marked for review.

## Recommendations

Purpose filters reflect the model family description. They do not assert task quality or measured performance. Fit uses reported available NVIDIA VRAM or system RAM, the weight layer size, a 384 MiB runtime allowance for short context, and a separate memory reserve. Check the estimate with a short local run. Memory availability can change. Non-NVIDIA GPU memory and unmeasured safeguards stay unavailable. On confined Linux hosts, system memory readings may differ from an executor quota. Measure speed separately in Lab.

## Download and Update

- Download is limited to bundled tags. Confirm the internet use first. The workspace estimates free space on the configured Ollama model path or the local default. That estimate cannot establish free space for a daemon using a different path.
- The explicit download checks the manifest over HTTPS and refuses an unavailable or changed tag. Ollama pulls the model through its loopback API. Meridian confirms the reported digest after completion. The byte indicator counts observed layer progress and may differ from the actual network bytes if Ollama reuses cached layers.
- Review the official Ollama library entry and registry `/v2/library/<name>/manifests/<tag>` before updating an entry. Record the manifest hash and add the configuration size to the sum of all layer sizes. Check family notes, model licence, and expected use. Update the review date and regression fixtures in the same PR.
- Catalogue changes require a reviewed app update. Installed models and offline work remain available if the registry is unreachable.

[Ollama Model Library](https://ollama.com/library) · [Ollama Pull API](https://docs.ollama.com/api/pull)

## Desktop discovery

The bundled discovery list in `models-v1.json` includes 16 local variants. On 28 December 2026 the SHA-256 of each raw registry manifest matched its recorded 12-character identifier. The list stores each full digest, the model layer size and the sum of declared layer sizes in bytes. Tag availability can change. The four download permissions remain separately defined in `catalogue.MODELS`. Additional entries support discovery and comparison with installed digests only.

For a review, read the exact tag at `https://registry.ollama.ai/v2/library/{repository}/manifests/{tag}`, requesting the Docker distribution manifest v2 media type. Hash the original response bytes before parsing. Confirm model identity, licence and intended use independently before updating a record. Never grant download permission solely because a digest matches.

Task labels suggest experiments. Hardware fit is a short-context estimate using the weight bytes plus 384 MiB. Recommended means at least another 512 MiB of observed free NVIDIA memory. Conditional means at least another 768 MiB of available system RAM when the GPU criterion is unmet. Not Recommended means observed system headroom falls short. Unverified means the matching weights or necessary memory reading are missing. These allowances are provisional and require physical calibration. No score or speed follows from a label.
