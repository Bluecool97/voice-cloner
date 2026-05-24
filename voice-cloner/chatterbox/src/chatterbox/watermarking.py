import logging
from typing import Any

import perth


logger = logging.getLogger(__name__)


def create_watermarker(perth_module: Any = perth):
    implicit_watermarker = getattr(perth_module, "PerthImplicitWatermarker", None)
    if implicit_watermarker is not None:
        return implicit_watermarker()

    dummy_watermarker = getattr(perth_module, "DummyWatermarker", None)
    if dummy_watermarker is not None:
        logger.warning(
            "PerthImplicitWatermarker is unavailable; generated audio will use the fallback watermarker."
        )
        return dummy_watermarker()

    raise RuntimeError("No compatible Perth watermarker is available.")
