from chatterbox.tts import ChatterboxTTS
from chatterbox.device import get_device_from_env
import torchaudio as ta


def main():
    device = get_device_from_env()
    print(f"Using device: {device}")

    model = ChatterboxTTS.from_pretrained(device=device)
    text = "Hello, this is a test of Chatterbox TTS."
    wav = model.generate(text)
    ta.save("test.wav", wav, model.sr)
    print("Audio saved to test.wav")


if __name__ == "__main__":
    main()
