from types import SimpleNamespace

import torch

from backend import main


def test_read_text_generates_single_wav_from_longform_chunks(monkeypatch, tmp_path):
    audio_prompt = tmp_path / "voice.wav"
    audio_prompt.write_bytes(b"RIFF")

    fake_model = SimpleNamespace(sr=24000)
    captured = {}

    def fake_generate_longform_audio(model, text, audio_prompt_path):
        captured["model"] = model
        captured["text"] = text
        captured["audio_prompt_path"] = audio_prompt_path
        return SimpleNamespace(
            wav=torch.ones(1, 5),
            chunk_count=3,
            chunks=[],
        )

    def fake_save(path, tensor, sample_rate):
        captured["save_path"] = path
        captured["saved_tensor"] = tensor
        captured["sample_rate"] = sample_rate

    monkeypatch.setattr(main, "refresh_voices_data", lambda: None)
    monkeypatch.setattr(main, "voice_audio_map", {"test": str(audio_prompt)})
    monkeypatch.setattr(main, "get_tts_model", lambda: fake_model)
    monkeypatch.setattr(main, "generate_longform_audio", fake_generate_longform_audio)
    monkeypatch.setattr(main.torchaudio, "save", fake_save)

    response = main.read_text(main.ReadRequest(voice="test", text="Long text. More long text."))

    assert captured["model"] is fake_model
    assert captured["text"] == "Long text. More long text."
    assert captured["audio_prompt_path"] == str(audio_prompt)
    assert captured["saved_tensor"].shape == (1, 5)
    assert captured["sample_rate"] == 24000
    assert response["chunks"] == 3
    assert response["audio_file"].startswith("/output.wav?t=")
