import re
from dataclasses import dataclass
from typing import Iterable, Optional, Sequence

import torch


DEFAULT_MAX_CHARS = 300
DEFAULT_SENTENCE_PAUSE_MS = 200
DEFAULT_PARAGRAPH_PAUSE_MS = 500
DEFAULT_CHUNK_RETRIES = 1


@dataclass(frozen=True)
class TextChunk:
    text: str
    pause_after_ms: int = 0


@dataclass(frozen=True)
class LongFormGenerationResult:
    wav: torch.Tensor
    chunks: Sequence[TextChunk]

    @property
    def chunk_count(self) -> int:
        return len(self.chunks)


@dataclass(frozen=True)
class LongFormProgress:
    current_chunk: int
    total_chunks: int
    text: str


def _clean_spaces(text: str) -> str:
    return " ".join(text.split())


def _split_paragraphs(text: str) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return [""]
    return [_clean_spaces(part) for part in re.split(r"\n\s*\n+", text) if part.strip()]


def _split_sentences(paragraph: str) -> list[str]:
    parts = re.findall(r"[^.!?]+[.!?]+(?:[\"']+)?|[^.!?]+$", paragraph)
    return [_clean_spaces(part) for part in parts if part.strip()]


def _split_by_words(text: str, max_chars: int) -> list[str]:
    words = text.split()
    if not words:
        return [text]

    chunks = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if len(candidate) <= max_chars:
            current = candidate
            continue

        if current:
            chunks.append(current)
            current = ""

        while len(word) > max_chars:
            chunks.append(word[:max_chars])
            word = word[max_chars:]
        current = word

    if current:
        chunks.append(current)
    return chunks


def _pack_units(units: Iterable[str], max_chars: int) -> list[str]:
    chunks = []
    current = ""

    for unit in units:
        if len(unit) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_by_words(unit, max_chars))
            continue

        candidate = unit if not current else f"{current} {unit}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current)
            current = unit

    if current:
        chunks.append(current)
    return chunks


def split_text_for_tts(
    text: str,
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
    sentence_pause_ms: int = DEFAULT_SENTENCE_PAUSE_MS,
    paragraph_pause_ms: int = DEFAULT_PARAGRAPH_PAUSE_MS,
) -> list[TextChunk]:
    if max_chars < 1:
        raise ValueError("max_chars must be at least 1")

    paragraphs = _split_paragraphs(text)
    all_chunks: list[TextChunk] = []

    for paragraph_index, paragraph in enumerate(paragraphs):
        paragraph_chunks = _pack_units(_split_sentences(paragraph), max_chars)
        is_last_paragraph = paragraph_index == len(paragraphs) - 1

        for chunk_index, chunk_text in enumerate(paragraph_chunks):
            is_last_chunk_in_paragraph = chunk_index == len(paragraph_chunks) - 1
            if is_last_chunk_in_paragraph:
                pause_ms = 0 if is_last_paragraph else paragraph_pause_ms
            else:
                pause_ms = sentence_pause_ms
            all_chunks.append(TextChunk(chunk_text, pause_ms))

    return all_chunks or [TextChunk("", 0)]


def _as_channel_first(wav: torch.Tensor) -> torch.Tensor:
    if wav.dim() == 1:
        return wav.unsqueeze(0)
    if wav.dim() == 2:
        return wav
    raise ValueError(f"Expected a 1D or 2D waveform tensor, got shape {tuple(wav.shape)}")


def concatenate_wav_chunks(
    chunks: Sequence[tuple[torch.Tensor, int]],
    *,
    sample_rate: int,
) -> torch.Tensor:
    if not chunks:
        return torch.zeros(1, 0)

    parts = []
    channels = None
    for wav, pause_after_ms in chunks:
        wav = _as_channel_first(wav)
        channels = channels or wav.shape[0]
        if wav.shape[0] != channels:
            raise ValueError("All waveform chunks must have the same number of channels")

        parts.append(wav)
        silence_samples = round(sample_rate * pause_after_ms / 1000)
        if silence_samples > 0:
            parts.append(torch.zeros(channels, silence_samples, dtype=wav.dtype, device=wav.device))

    return torch.cat(parts, dim=1)


def generate_longform_audio(
    model,
    text: str,
    *,
    audio_prompt_path: Optional[str] = None,
    max_chars: int = DEFAULT_MAX_CHARS,
    sentence_pause_ms: int = DEFAULT_SENTENCE_PAUSE_MS,
    paragraph_pause_ms: int = DEFAULT_PARAGRAPH_PAUSE_MS,
    repetition_penalty=1.2,
    min_p=0.05,
    top_p=1.0,
    exaggeration=0.5,
    cfg_weight=0.5,
    temperature=0.8,
    chunk_retries: int = DEFAULT_CHUNK_RETRIES,
    progress_callback=None,
    should_cancel=None,
) -> LongFormGenerationResult:
    chunks = split_text_for_tts(
        text,
        max_chars=max_chars,
        sentence_pause_ms=sentence_pause_ms,
        paragraph_pause_ms=paragraph_pause_ms,
    )

    if audio_prompt_path:
        model.prepare_conditionals(audio_prompt_path, exaggeration=exaggeration)

    wav_chunks = []
    for chunk_index, chunk in enumerate(chunks, start=1):
        if should_cancel and should_cancel():
            raise RuntimeError("Long-form generation cancelled")
        if progress_callback:
            progress_callback(LongFormProgress(chunk_index, len(chunks), chunk.text))

        attempts = 0
        while True:
            try:
                wav = model.generate(
                    chunk.text,
                    repetition_penalty=repetition_penalty,
                    min_p=min_p,
                    top_p=top_p,
                    audio_prompt_path=None,
                    exaggeration=exaggeration,
                    cfg_weight=cfg_weight,
                    temperature=temperature,
                )
                break
            except Exception as exc:
                if should_cancel and should_cancel():
                    raise RuntimeError("Long-form generation cancelled") from exc
                attempts += 1
                if attempts > chunk_retries:
                    raise RuntimeError(f"Failed to generate TTS chunk: {chunk.text[:80]}") from exc
        wav_chunks.append((wav, chunk.pause_after_ms))

        if should_cancel and should_cancel():
            raise RuntimeError("Long-form generation cancelled")

    wav = concatenate_wav_chunks(wav_chunks, sample_rate=model.sr)
    return LongFormGenerationResult(wav=wav, chunks=chunks)
