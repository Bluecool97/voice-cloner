from types import SimpleNamespace

from backend.runtime import load_tts_model


class FakeCuda:
    def __init__(self, available):
        self.available = available

    def is_available(self):
        return self.available


class FakeMps:
    def __init__(self, available):
        self.available = available

    def is_available(self):
        return self.available

    def is_built(self):
        return True


def fake_torch(cuda=False, mps=False):
    return SimpleNamespace(
        cuda=FakeCuda(cuda),
        backends=SimpleNamespace(mps=FakeMps(mps)),
    )


def test_load_tts_model_uses_best_available_device():
    calls = []

    def model_factory(device):
        calls.append(device)
        return {"device": device}

    result = load_tts_model(
        requested_device="auto",
        model_factory=model_factory,
        torch_module=fake_torch(cuda=True, mps=False),
        platform_system="Windows",
    )

    assert calls == ["cuda"]
    assert result.model == {"device": "cuda"}
    assert result.selection.device == "cuda"


def test_load_tts_model_falls_back_to_cpu_when_gpu_load_fails():
    calls = []

    def model_factory(device):
        calls.append(device)
        if device == "cuda":
            raise RuntimeError("CUDA out of memory")
        return {"device": device}

    result = load_tts_model(
        requested_device="auto",
        model_factory=model_factory,
        torch_module=fake_torch(cuda=True, mps=False),
        platform_system="Windows",
    )

    assert calls == ["cuda", "cpu"]
    assert result.model == {"device": "cpu"}
    assert result.selection.device == "cpu"
    assert "fallback" in result.selection.reason.lower()
