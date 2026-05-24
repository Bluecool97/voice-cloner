import numpy as np

from chatterbox.watermarking import create_watermarker


class FakeImplicitWatermarker:
    pass


class FakeDummyWatermarker:
    def apply_watermark(self, wav, sample_rate=44100, **kwargs):
        return wav


class FakePerthWithImplicit:
    PerthImplicitWatermarker = FakeImplicitWatermarker
    DummyWatermarker = FakeDummyWatermarker


class FakePerthWithoutImplicit:
    PerthImplicitWatermarker = None
    DummyWatermarker = FakeDummyWatermarker


def test_create_watermarker_prefers_implicit_watermarker():
    watermarker = create_watermarker(perth_module=FakePerthWithImplicit)

    assert isinstance(watermarker, FakeImplicitWatermarker)


def test_create_watermarker_falls_back_to_dummy_when_implicit_is_missing():
    watermarker = create_watermarker(perth_module=FakePerthWithoutImplicit)

    wav = np.array([0.1, -0.2], dtype=np.float32)
    assert isinstance(watermarker, FakeDummyWatermarker)
    assert watermarker.apply_watermark(wav, sample_rate=24000) is wav
