from types import SimpleNamespace

from chatterbox.device import resolve_device, resolve_device_from_env


class FakeCuda:
    def __init__(self, available):
        self.available = available

    def is_available(self):
        return self.available


class FakeMps:
    def __init__(self, available, built=True):
        self.available = available
        self.built = built

    def is_available(self):
        return self.available

    def is_built(self):
        return self.built


def fake_torch(cuda=False, mps=False):
    return SimpleNamespace(
        cuda=FakeCuda(cuda),
        backends=SimpleNamespace(mps=FakeMps(mps)),
    )


def test_auto_prefers_cuda_over_mps_and_cpu():
    selection = resolve_device(
        "auto",
        torch_module=fake_torch(cuda=True, mps=True),
        platform_system="Windows",
    )

    assert selection.device == "cuda"
    assert selection.requested == "auto"
    assert selection.cuda_available is True


def test_auto_uses_mps_when_cuda_is_unavailable_on_macos():
    selection = resolve_device(
        "auto",
        torch_module=fake_torch(cuda=False, mps=True),
        platform_system="Darwin",
    )

    assert selection.device == "mps"
    assert selection.mps_available is True


def test_auto_falls_back_to_cpu_when_no_gpu_backend_is_available():
    selection = resolve_device(
        None,
        torch_module=fake_torch(cuda=False, mps=False),
        platform_system="Windows",
    )

    assert selection.device == "cpu"
    assert selection.requested == "auto"


def test_explicit_cpu_override_wins_even_when_cuda_is_available():
    selection = resolve_device(
        "cpu",
        torch_module=fake_torch(cuda=True, mps=True),
        platform_system="Darwin",
    )

    assert selection.device == "cpu"
    assert selection.reason == "cpu requested"


def test_unavailable_explicit_cuda_falls_back_to_cpu():
    selection = resolve_device(
        "cuda",
        torch_module=fake_torch(cuda=False, mps=True),
        platform_system="Darwin",
    )

    assert selection.device == "cpu"
    assert "CUDA requested" in selection.reason


def test_invalid_env_value_falls_back_to_auto(monkeypatch):
    monkeypatch.setenv("CHATTERBOX_DEVICE", "definitely-not-a-device")

    selection = resolve_device_from_env(
        torch_module=fake_torch(cuda=True, mps=False),
        platform_system="Windows",
    )

    assert selection.requested == "auto"
    assert selection.device == "cuda"
    assert "Invalid" in selection.reason
