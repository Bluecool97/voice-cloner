import time
from types import SimpleNamespace

import torch
from fastapi.testclient import TestClient

from backend import main


def test_read_job_reports_progress_and_completion(monkeypatch, tmp_path):
    audio_prompt = tmp_path / "voice.wav"
    audio_prompt.write_bytes(b"RIFF")

    fake_model = SimpleNamespace(sr=10)

    def fake_generate_longform_audio(model, text, audio_prompt_path, progress_callback, should_cancel):
        assert model is fake_model
        assert text == "First sentence. Second sentence."
        assert audio_prompt_path == str(audio_prompt)
        progress_callback(SimpleNamespace(current_chunk=1, total_chunks=2, text="First sentence."))
        progress_callback(SimpleNamespace(current_chunk=2, total_chunks=2, text="Second sentence."))
        return SimpleNamespace(wav=torch.ones(1, 4), chunk_count=2, chunks=[])

    saved = {}

    def fake_save(path, tensor, sample_rate):
        saved["path"] = path
        saved["tensor"] = tensor
        saved["sample_rate"] = sample_rate

    monkeypatch.setattr(main, "refresh_voices_data", lambda: None)
    monkeypatch.setattr(main, "voice_audio_map", {"test": str(audio_prompt)})
    monkeypatch.setattr(main, "get_tts_model", lambda: fake_model)
    monkeypatch.setattr(main, "generate_longform_audio", fake_generate_longform_audio)
    monkeypatch.setattr(main.torchaudio, "save", fake_save)

    client = TestClient(main.app)
    created = client.post("/read-jobs", json={"voice": "test", "text": "First sentence. Second sentence."})

    assert created.status_code == 200
    job_id = created.json()["job_id"]

    status = {}
    for _ in range(20):
        status = client.get(f"/read-jobs/{job_id}").json()
        if status["status"] == "completed":
            break
        time.sleep(0.01)

    assert status["status"] == "completed"
    assert status["current_chunk"] == 2
    assert status["total_chunks"] == 2
    assert status["progress"] == 100
    assert status["audio_file"].startswith("/output-")
    assert saved["tensor"].shape == (1, 4)
    assert saved["sample_rate"] == 10


def test_read_job_can_be_cancelled(monkeypatch, tmp_path):
    audio_prompt = tmp_path / "voice.wav"
    audio_prompt.write_bytes(b"RIFF")

    started = {"value": False}

    def fake_generate_longform_audio(model, text, audio_prompt_path, progress_callback, should_cancel):
        started["value"] = True
        progress_callback(SimpleNamespace(current_chunk=1, total_chunks=2, text="First sentence."))
        while not should_cancel():
            time.sleep(0.01)
        raise RuntimeError("Long-form generation cancelled")

    monkeypatch.setattr(main, "refresh_voices_data", lambda: None)
    monkeypatch.setattr(main, "voice_audio_map", {"test": str(audio_prompt)})
    monkeypatch.setattr(main, "get_tts_model", lambda: SimpleNamespace(sr=10))
    monkeypatch.setattr(main, "generate_longform_audio", fake_generate_longform_audio)

    client = TestClient(main.app)
    created = client.post("/read-jobs", json={"voice": "test", "text": "First sentence. Second sentence."})
    job_id = created.json()["job_id"]

    for _ in range(20):
        if started["value"]:
            break
        time.sleep(0.01)

    cancelled = client.delete(f"/read-jobs/{job_id}")
    status = client.get(f"/read-jobs/{job_id}").json()

    assert cancelled.status_code == 200
    assert status["status"] in {"cancelling", "cancelled"}
