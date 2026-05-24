import torch

from chatterbox.longform import (
    concatenate_wav_chunks,
    generate_longform_audio,
    split_text_for_tts,
)


def test_split_text_for_tts_prefers_sentence_boundaries():
    text = "Alpha beta. Gamma delta. Third sentence."

    chunks = split_text_for_tts(text, max_chars=20)

    assert [chunk.text for chunk in chunks] == [
        "Alpha beta.",
        "Gamma delta.",
        "Third sentence.",
    ]
    assert all(len(chunk.text) <= 20 for chunk in chunks)


def test_split_text_for_tts_preserves_paragraph_pause():
    text = "First paragraph.\n\nSecond paragraph."

    chunks = split_text_for_tts(text, max_chars=80, paragraph_pause_ms=500)

    assert [chunk.text for chunk in chunks] == ["First paragraph.", "Second paragraph."]
    assert chunks[0].pause_after_ms == 500
    assert chunks[1].pause_after_ms == 0


def test_split_text_for_tts_falls_back_to_word_boundaries():
    text = "one two three four five six"

    chunks = split_text_for_tts(text, max_chars=13)

    assert [chunk.text for chunk in chunks] == ["one two three", "four five six"]
    assert all(len(chunk.text) <= 13 for chunk in chunks)


def test_concatenate_wav_chunks_inserts_silence_between_chunks():
    first = torch.tensor([[1.0, 1.0, 1.0]])
    second = torch.tensor([[2.0, 2.0]])

    wav = concatenate_wav_chunks(
        [(first, 200), (second, 0)],
        sample_rate=10,
    )

    assert wav.tolist() == [[1.0, 1.0, 1.0, 0.0, 0.0, 2.0, 2.0]]


def test_generate_longform_audio_reuses_prepared_voice_conditionals():
    class FakeModel:
        sr = 10

        def __init__(self):
            self.prepared = []
            self.generated = []

        def prepare_conditionals(self, wav_fpath, exaggeration=0.5):
            self.prepared.append((wav_fpath, exaggeration))

        def generate(self, text, audio_prompt_path=None, **kwargs):
            self.generated.append((text, audio_prompt_path, kwargs))
            return torch.full((1, 2), float(len(self.generated)))

    model = FakeModel()

    result = generate_longform_audio(
        model,
        "First sentence. Second sentence.",
        audio_prompt_path="voice.wav",
        max_chars=17,
        sentence_pause_ms=100,
        exaggeration=0.7,
        cfg_weight=0.4,
    )

    assert model.prepared == [("voice.wav", 0.7)]
    assert [call[0] for call in model.generated] == ["First sentence.", "Second sentence."]
    assert [call[1] for call in model.generated] == [None, None]
    assert model.generated[0][2]["cfg_weight"] == 0.4
    assert result.chunk_count == 2
    assert result.wav.tolist() == [[1.0, 1.0, 0.0, 2.0, 2.0]]


def test_generate_longform_audio_retries_transient_chunk_failure():
    class FakeModel:
        sr = 10

        def __init__(self):
            self.calls = []
            self.failures = 0

        def prepare_conditionals(self, wav_fpath, exaggeration=0.5):
            pass

        def generate(self, text, audio_prompt_path=None, **kwargs):
            self.calls.append(text)
            if text == "Second sentence." and self.failures == 0:
                self.failures += 1
                raise RuntimeError("transient failure")
            return torch.full((1, 1), float(len(self.calls)))

    model = FakeModel()

    result = generate_longform_audio(
        model,
        "First sentence. Second sentence.",
        audio_prompt_path="voice.wav",
        max_chars=17,
        sentence_pause_ms=0,
    )

    assert model.calls == ["First sentence.", "Second sentence.", "Second sentence."]
    assert result.wav.tolist() == [[1.0, 3.0]]


def test_generate_longform_audio_reports_chunk_progress():
    class FakeModel:
        sr = 10

        def prepare_conditionals(self, wav_fpath, exaggeration=0.5):
            pass

        def generate(self, text, audio_prompt_path=None, **kwargs):
            return torch.ones(1, 1)

    progress_events = []

    generate_longform_audio(
        FakeModel(),
        "First sentence. Second sentence.",
        audio_prompt_path="voice.wav",
        max_chars=17,
        sentence_pause_ms=0,
        progress_callback=progress_events.append,
    )

    assert [(event.current_chunk, event.total_chunks, event.text) for event in progress_events] == [
        (1, 2, "First sentence."),
        (2, 2, "Second sentence."),
    ]


def test_generate_longform_audio_stops_between_chunks_when_cancelled():
    class FakeModel:
        sr = 10

        def __init__(self):
            self.generated = []

        def prepare_conditionals(self, wav_fpath, exaggeration=0.5):
            pass

        def generate(self, text, audio_prompt_path=None, **kwargs):
            self.generated.append(text)
            return torch.ones(1, 1)

    model = FakeModel()

    def should_cancel():
        return len(model.generated) >= 1

    try:
        generate_longform_audio(
            model,
            "First sentence. Second sentence.",
            audio_prompt_path="voice.wav",
            max_chars=17,
            sentence_pause_ms=0,
            should_cancel=should_cancel,
        )
    except RuntimeError as exc:
        assert "cancelled" in str(exc).lower()
    else:
        raise AssertionError("Expected cancelled long-form generation")

    assert model.generated == ["First sentence."]
