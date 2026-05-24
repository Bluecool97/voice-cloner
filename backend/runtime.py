import logging
import os
from dataclasses import dataclass
from threading import Lock
from typing import Any, Callable, Optional

from chatterbox import ChatterboxTTS
from chatterbox.device import CHATTERBOX_DEVICE_ENV, DeviceSelection, resolve_device


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ModelLoadResult:
    model: Any
    selection: DeviceSelection


_model_lock = Lock()
_model_result: Optional[ModelLoadResult] = None


def load_tts_model(
    *,
    requested_device: Optional[str] = None,
    model_factory: Optional[Callable[[str], Any]] = None,
    torch_module: Any = None,
    platform_system: Optional[str] = None,
    allow_cpu_fallback: bool = True,
) -> ModelLoadResult:
    selected_request = requested_device if requested_device is not None else os.getenv(CHATTERBOX_DEVICE_ENV, "auto")
    selection_kwargs = {}
    if torch_module is not None:
        selection_kwargs["torch_module"] = torch_module
    if platform_system is not None:
        selection_kwargs["platform_system"] = platform_system

    selection = resolve_device(selected_request, **selection_kwargs)
    factory = model_factory or ChatterboxTTS.from_pretrained
    logger.info("Loading Chatterbox TTS on %s (%s)", selection.device, selection.reason)

    try:
        return ModelLoadResult(factory(selection.device), selection)
    except Exception:
        if not allow_cpu_fallback or selection.device == "cpu":
            raise

        logger.exception("Failed to load Chatterbox TTS on %s; falling back to CPU.", selection.device)
        fallback_selection = DeviceSelection(
            requested=selection.requested,
            device="cpu",
            reason=f"{selection.reason}; model load failed on {selection.device}, fallback to CPU",
            cuda_available=selection.cuda_available,
            mps_available=selection.mps_available,
        )
        return ModelLoadResult(factory("cpu"), fallback_selection)


def get_tts_model():
    global _model_result

    if _model_result is None:
        with _model_lock:
            if _model_result is None:
                _model_result = load_tts_model()

    return _model_result.model


def get_tts_device_selection() -> Optional[DeviceSelection]:
    return _model_result.selection if _model_result is not None else None
