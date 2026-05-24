import os
import platform
from dataclasses import dataclass
from typing import Any, Optional

import torch


CHATTERBOX_DEVICE_ENV = "CHATTERBOX_DEVICE"
VALID_DEVICE_REQUESTS = {"auto", "cuda", "mps", "cpu"}


@dataclass(frozen=True)
class DeviceSelection:
    requested: str
    device: str
    reason: str
    cuda_available: bool
    mps_available: bool


def _cuda_available(torch_module: Any) -> bool:
    cuda = getattr(torch_module, "cuda", None)
    is_available = getattr(cuda, "is_available", None)
    if not callable(is_available):
        return False
    try:
        return bool(is_available())
    except Exception:
        return False


def _mps_available(torch_module: Any, platform_system: str) -> bool:
    if platform_system != "Darwin":
        return False

    backends = getattr(torch_module, "backends", None)
    mps = getattr(backends, "mps", None)
    is_available = getattr(mps, "is_available", None)
    if not callable(is_available):
        return False
    try:
        return bool(is_available())
    except Exception:
        return False


def _normalize_request(requested_device: Optional[str]) -> tuple[str, Optional[str]]:
    requested = str(requested_device or "auto").strip().lower()
    aliases = {
        "": "auto",
        "gpu": "auto",
        "nvidia": "cuda",
        "metal": "mps",
        "apple": "mps",
    }
    requested = aliases.get(requested, requested)
    if requested in VALID_DEVICE_REQUESTS:
        return requested, None
    return "auto", f"Invalid {CHATTERBOX_DEVICE_ENV} value '{requested_device}'"


def resolve_device(
    requested_device: Optional[str] = None,
    *,
    torch_module: Any = torch,
    platform_system: Optional[str] = None,
) -> DeviceSelection:
    platform_name = platform_system or platform.system()
    requested, invalid_reason = _normalize_request(requested_device)
    cuda_available = _cuda_available(torch_module)
    mps_available = _mps_available(torch_module, platform_name)

    if requested == "cpu":
        return DeviceSelection(requested, "cpu", "cpu requested", cuda_available, mps_available)

    if requested == "cuda":
        if cuda_available:
            return DeviceSelection(requested, "cuda", "CUDA requested and available", cuda_available, mps_available)
        return DeviceSelection(
            requested,
            "cpu",
            "CUDA requested but unavailable; falling back to CPU",
            cuda_available,
            mps_available,
        )

    if requested == "mps":
        if mps_available:
            return DeviceSelection(requested, "mps", "MPS requested and available", cuda_available, mps_available)
        return DeviceSelection(
            requested,
            "cpu",
            "MPS requested but unavailable; falling back to CPU",
            cuda_available,
            mps_available,
        )

    if cuda_available:
        reason = "auto selected CUDA"
        device = "cuda"
    elif mps_available:
        reason = "auto selected MPS"
        device = "mps"
    else:
        reason = "auto selected CPU"
        device = "cpu"

    if invalid_reason:
        reason = f"{invalid_reason}; {reason}"

    return DeviceSelection("auto", device, reason, cuda_available, mps_available)


def resolve_device_from_env(
    *,
    env_var: str = CHATTERBOX_DEVICE_ENV,
    torch_module: Any = torch,
    platform_system: Optional[str] = None,
) -> DeviceSelection:
    return resolve_device(
        os.getenv(env_var, "auto"),
        torch_module=torch_module,
        platform_system=platform_system,
    )


def get_device(requested_device: Optional[str] = None) -> str:
    return resolve_device(requested_device).device


def get_device_from_env(env_var: str = CHATTERBOX_DEVICE_ENV) -> str:
    return resolve_device_from_env(env_var=env_var).device
