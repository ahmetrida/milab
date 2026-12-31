"""Curated Ollama tags with reviewed registry manifests and conservative fit labels."""

from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .hardware import MIB
from .preflight import MIN_AVAILABLE_RAM_BYTES

REVIEWED = date(2026, 12, 24)
PURPOSES = {
    "everyday": "Everyday",
    "coding": "Coding",
    "writing": "Writing",
    "research": "Research",
    "reasoning": "Reasoning",
}


@dataclass(frozen=True)
class Model:
    tag: str
    label: str
    uses: tuple[str, ...]
    evidence: str
    download_bytes: int
    weight_bytes: int
    manifest: str

    @property
    def source(self) -> str:
        return "https://ollama.com/library/" + self.tag


MODELS = {
    model.tag: model for model in (
        Model("smollm2:135m", "SmolLM2 135M", ("everyday", "writing"),
              "Compact instruction model for short, simple prompts.", 270898111, 270885952,
              "9077fe9d2ae1a4a41a868836b56b8163731a8fe16621397028c2c76f838c6907"),
        Model("qwen2.5:0.5b", "Qwen 2.5 0.5B", ("everyday", "writing"),
              "General instruction model with a small download.", 397820829, 397807936,
              "a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67"),
        Model("qwen2.5-coder:1.5b", "Qwen 2.5 Coder 1.5B", ("coding",),
              "Code-focused family. Test outputs before reuse.", 986061602, 986048576,
              "d7372fd828518a4d38b1eb196c673c31a85f2ed302b3d1e406c4c2d1b64a0668"),
        Model("gemma3:1b", "Gemma 3 1B", ("everyday", "writing", "research", "reasoning"),
              "Small general model for trying prompts. Verify claims and reasoning independently.", 806067267, 806058400,
              "97558784bdc9175075a72655bf360b15da17df6b3b9e5182af9f8c0c8e58ba7c"),
    )
}


def hardware_fit(weights: int | None, machine: dict) -> dict:
    """Short-context screening only. Never add dedicated VRAM and system RAM together."""
    estimate = weights + 384 * MIB if weights else None
    available = machine["ram_available"]
    group = machine.get("group_memory")
    gpu_room = max((gpu["free"] for gpu in machine["gpus"]), default=None)
    if not estimate:
        label, reason = "Unverified", "No matching weight size is available. Verify the installed tag and its source."
    elif available is None:
        label, reason = "Unverified", "Available RAM could not be confirmed. Check system memory before a short trial."
    elif available < MIN_AVAILABLE_RAM_BYTES:
        label, reason = "Not Recommended", "Available system memory is very low. Close other apps and refresh readings."
    elif group and group["limit"] - group["usage"] < estimate + 768 * MIB:
        label, reason = "Unverified", ("Meridian's Linux memory group has limited headroom. "
                                       "Check the limit where Ollama runs before starting.")
    elif gpu_room is not None and gpu_room >= estimate + 512 * MIB:
        label, reason = "Recommended", ("A single NVIDIA device has room for a short-context trial. "
                                        "Ollama's actual placement can differ.")
    elif available >= estimate + 768 * MIB:
        label, reason = "Conditional", "Host RAM looks sufficient. GPU placement and speed remain unverified."
    elif machine.get("gpu_status") in ("partial", "unavailable", "error"):
        label, reason = "Unverified", ("Host RAM is limited and GPU readings are incomplete. "
                                      "Check free graphics memory or try a smaller model.")
    else:
        label, reason = "Not Recommended", ("Available RAM is below the short-context budget. "
                                            "Free memory or try a smaller variant.")
    return {
        "estimate": estimate, "fit": label, "reason": reason, "weights": weights,
        "host_budget": estimate + 768 * MIB if estimate else None,
        "gpu_budget": estimate + 512 * MIB if estimate else None,
    }


def recommendations(purpose: str, machine: dict) -> list[dict]:
    # Preserve the wording used by the existing browser workspace.
    labels = {"Recommended": "Likely fits", "Unverified": "Fit unknown",
              "Conditional": "Try on CPU", "Not Recommended": "Limited headroom"}
    result = []
    for model in MODELS.values():
        if purpose in model.uses:
            fit = hardware_fit(model.weight_bytes, machine)
            result.append({"model": model, **fit, "fit": labels[fit["fit"]]})
    return result


class RegistryRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, target):
        raise HTTPError(request.full_url, code, "Registry redirect rejected", headers, file)


def verify_manifest(model: Model) -> None:
    """Refuse changed tags before asking Ollama to fetch any model layers."""
    if MODELS.get(model.tag) != model:
        raise ValueError("Choose a reviewed model from the catalogue.")
    repo, tag = model.tag.split(":")
    target = f"https://registry.ollama.ai/v2/library/{repo}/manifests/{tag}"
    request = Request(target, headers={"Accept": "application/vnd.docker.distribution.manifest.v2+json"})
    try:
        with build_opener(RegistryRedirects()).open(request, timeout=8) as response:
            if response.status != 200:
                raise RuntimeError("The Ollama registry could not confirm this tag. Try again while online.")
            manifest = response.read(262145)
    except HTTPError as exc:
        exc.close()
        raise RuntimeError("The Ollama registry could not confirm this tag. Try again while online.") from exc
    except (OSError, HTTPException) as exc:
        raise RuntimeError("The Ollama registry is unavailable. Installed models remain usable offline.") from exc
    if len(manifest) > 262144 or sha256(manifest).hexdigest() != model.manifest:
        raise RuntimeError("This tag changed since catalogue review. Its download needs a catalogue update.")
