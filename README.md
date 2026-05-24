# AI Voice Cloner + Reader

AI Voice Cloner + Reader is a local voice cloning and text-to-speech web application built with FastAPI, React, and Chatterbox TTS. It lets you select bundled voices, add your own WAV voice samples, and generate speech from short prompts or long-form text.

The app is designed to run on Windows and macOS, with automatic device selection for NVIDIA CUDA, Apple Silicon MPS, and CPU fallback.

## Features

- Voice cloning from WAV prompt audio
- Text-to-speech using bundled or user-added voices
- Long-form text generation with natural text chunking
- Single final WAV output for both short and long prompts
- Automatic runtime selection: CUDA, MPS, then CPU
- FastAPI backend with JSON and multipart endpoints
- React + Vite frontend with voice management controls

## How It Works

The backend loads Chatterbox TTS once and reuses the model for generation requests. When text is long, it is split around paragraph, sentence, and word boundaries. Each chunk is generated with the same voice conditioning, stitched together in memory as WAV tensors, and written as one final `backend/output.wav`.

Intermediate audio is not converted to MP3 or other lossy formats.

## Requirements

- Git
- Python 3.10 recommended
- Node.js 18 or newer
- A few GB of disk space for Python dependencies and model weights
- Optional: NVIDIA GPU with a current driver for CUDA acceleration

Known-good Windows GPU setup:

- NVIDIA GeForce RTX 2080 Ti
- NVIDIA driver exposing CUDA 12.x
- PyTorch `2.6.0+cu126`
- Torchaudio `2.6.0+cu126`

## Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/Bluecool97/voice-cloner.git
cd voice-cloner
```

### 2. Create a Python Environment

Windows PowerShell:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip "setuptools<81" wheel
```

macOS or Linux:

```bash
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip "setuptools<81" wheel
```

The `setuptools<81` pin is intentional. The current `resemble-perth` release still imports `pkg_resources`, which is no longer available in newer setuptools releases.

### 3. Install PyTorch

Install the PyTorch build that matches your machine before installing Chatterbox.

Windows or Linux with NVIDIA CUDA:

```bash
python -m pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu126
```

CPU-only Windows or Linux:

```bash
python -m pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu
```

macOS:

```bash
python -m pip install torch==2.6.0 torchaudio==2.6.0
```

Apple Silicon uses MPS automatically when PyTorch reports it is available.

### 4. Install Chatterbox and Backend Dependencies

From the repository root:

Windows PowerShell:

```powershell
python -m pip install -e .\voice-cloner\chatterbox
python -m pip install -r .\backend\requirements.txt
```

macOS or Linux:

```bash
python -m pip install -e ./voice-cloner/chatterbox
python -m pip install -r ./backend/requirements.txt
```

### 5. Install Frontend Dependencies

```bash
cd frontend/ai-voices
npm install
cd ../..
```

## Running the App

Use two terminals.

### Terminal 1: Backend

Windows PowerShell:

```powershell
cd "C:\path\to\voice-cloner"
.\.venv\Scripts\Activate.ps1
$env:CHATTERBOX_DEVICE = "auto"
cd backend
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

macOS or Linux:

```bash
source .venv/bin/activate
export CHATTERBOX_DEVICE=auto
cd backend
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The backend runs at `http://localhost:8000`.

### Terminal 2: Frontend

```bash
cd frontend/ai-voices
npm run dev
```

The frontend runs at `http://localhost:5173`.

If the voice list is empty after startup, click the refresh button in the UI after the backend has finished starting.

## Device Selection

Set `CHATTERBOX_DEVICE` to control the runtime device:

- `auto` - default; prefer CUDA, then MPS on macOS, then CPU
- `cuda` - request NVIDIA GPU acceleration
- `mps` - request Apple Silicon acceleration
- `cpu` - force CPU mode

Unavailable GPU requests fall back to CPU instead of crashing server startup.

Examples:

Windows PowerShell:

```powershell
$env:CHATTERBOX_DEVICE = "cuda"
```

macOS or Linux:

```bash
export CHATTERBOX_DEVICE=cuda
```

## Usage

### Web Interface

1. Open `http://localhost:5173`.
2. Select a voice from the dropdown.
3. Enter text to synthesize.
4. Click `Read Text`.
5. The generated WAV is played in the browser.

You can add a custom voice by uploading a `.wav` file with the add button. Custom voices are stored under `backend/voices/` and added to `backend/voices.json`.

### Long-Form Text

Long prompts are supported. The backend:

1. Splits text around paragraph, sentence, and word boundaries.
2. Generates each chunk with the selected voice.
3. Inserts short pauses between chunks.
4. Concatenates the chunks as WAV tensors.
5. Saves one final `output.wav`.

The API response includes a `chunks` count so clients can tell how many internal chunks were used.

## API

### Get Voices

```http
GET /voices
```

Response:

```json
[
  {
    "id": "jarvis",
    "name": "Jarvis",
    "audio_prompt": "voice-audio/jarvis.wav",
    "deletable": false
  }
]
```

### Generate Speech

```http
POST /read
Content-Type: application/json
```

Request:

```json
{
  "voice": "jarvis",
  "text": "Text to convert to speech."
}
```

Response:

```json
{
  "message": "Generated speech with jarvis",
  "audio_file": "/output.wav?t=1710000000",
  "chunks": 1
}
```

### Add Voice

```http
POST /add-voice
Content-Type: multipart/form-data
```

Fields:

- `name`: display name for the voice
- `file`: `.wav` voice prompt audio

### Delete Voice

```http
DELETE /delete-voice
Content-Type: application/json
```

Request:

```json
{
  "voice_id": "voice_id_to_delete"
}
```

Bundled voices are not deletable. User-added voices are deletable.

## Project Structure

```text
voice-cloner/
  backend/
    main.py                  FastAPI server
    runtime.py               Model loading and device fallback
    requirements.txt         Backend Python dependencies
    voices.json              Voice registry
    voice-audio/             Bundled voice samples
    output.wav               Latest generated audio
  frontend/
    ai-voices/
      src/                   React UI
      package.json           Frontend scripts and dependencies
      vite.config.js         Vite configuration
  voice-cloner/
    chatterbox/
      src/chatterbox/        Chatterbox TTS package
      tests/                 Python tests
      pyproject.toml         Chatterbox dependency metadata
```

## Development

### Python Tests

From the repository root with the virtual environment active:

```bash
python -m pip install pytest httpx
python -m pytest -q
```

The test suite covers:

- device selection and CPU fallback
- backend model loading fallback
- watermarker compatibility fallback
- long-form text chunking
- WAV tensor stitching
- backend `/read` behavior

### Frontend Checks

```bash
cd frontend/ai-voices
npm run lint
npm run build
```

There is currently a non-blocking React hook lint warning in `src/App.jsx`; the build still succeeds.

### Smoke Test Real TTS

This loads the model and generates a WAV file:

```bash
cd voice-cloner/chatterbox
python test_chatterbox.py
```

The first run may download Chatterbox model weights from Hugging Face.

## Troubleshooting

### Backend Starts but Generation Is Slow

- Confirm that CUDA or MPS is being selected if you expect GPU acceleration.
- On Windows, run `nvidia-smi` to confirm the NVIDIA driver sees the GPU.
- CPU mode works, but generation can be much slower.

### CUDA Is Not Used on Windows

Check the installed PyTorch build:

```powershell
python -c "import torch; print(torch.__version__); print(torch.cuda.is_available()); print(torch.version.cuda)"
```

Expected for CUDA mode:

- `torch.cuda.is_available()` prints `True`
- `torch.version.cuda` prints a CUDA version such as `12.6`

If CUDA is unavailable, reinstall PyTorch with the CUDA wheel:

```powershell
python -m pip install --force-reinstall torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu126
```

### Voice List Is Empty

- Make sure the backend is running on port `8000`.
- Click the refresh button in the frontend.
- Confirm `backend/voices.json` exists and contains voice entries.
- Confirm the referenced files exist under `backend/voice-audio/`.

### Audio Generation Fails

- Check that the selected voice audio file exists.
- Use WAV files for custom voices.
- Make sure there is enough free disk space for model weights and generated audio.
- For very long text, try shorter paragraphs if the same chunk repeatedly fails.

### Model Download Fails

- Check your internet connection.
- Hugging Face downloads can take several minutes on first run.
- Ensure there is enough disk space for model cache files.

## Responsible Use

Only clone or synthesize voices you own, have permission to use, or are legally allowed to use. Do not use this project to impersonate people, bypass consent, commit fraud, or create misleading audio.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

Chatterbox TTS is provided by Resemble AI and is also MIT licensed. See the bundled Chatterbox package and upstream project for its license and model details.

## Acknowledgments

- [Resemble AI Chatterbox](https://github.com/resemble-ai/chatterbox) for the TTS and voice cloning model
- [FastAPI](https://fastapi.tiangolo.com/) for the backend API framework
- [React](https://react.dev/) and [Vite](https://vite.dev/) for the frontend
- [Lucide React](https://lucide.dev/) for UI icons
