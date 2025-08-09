from chatterbox.tts import ChatterboxTTS
import torchaudio as ta
import torch

device = "mps" if torch.backends.mps.is_available() else "cpu"
print(f"Using device: {device}")

model = ChatterboxTTS.from_pretrained(device=device)
text = "Hello, this is a test of Chatterbox TTS on Apple Silicon."
wav = model.generate(text)
ta.save("test.wav", wav, model.sr)
print("Audio saved to test.wav")
