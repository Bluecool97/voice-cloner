# AI Voice Cloner + Reader

A complete voice cloning and text-to-speech application built with React, FastAPI, and Chatterbox TTS. This project allows users to clone voices from audio samples and generate natural-sounding speech with a modern web interface.

## 🎯 Features

- **Voice Cloning**: Upload audio samples to create custom voice profiles
- **Text-to-Speech**: Generate speech using cloned or pre-built voices
- **Modern UI**: Beautiful React frontend with real-time audio playback
- **Voice Management**: Add, delete, and manage voice profiles
- **RESTful API**: FastAPI backend with comprehensive endpoints
- **Real-time Processing**: Live audio generation and playback

## 🚀 Quick Start

### Prerequisites

- **Python 3.10** (required for Chatterbox)
- **Node.js** (v18+ recommended)
- **Git**

### 1. Clone the Repository

```bash
git clone https://github.com/Bluecool97/voice-cloner.git
cd voice-cloner
```

### 2. Backend Setup (Python + FastAPI + Chatterbox)

#### Create Python Virtual Environment

```bash
python3.10 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

#### Install Chatterbox TTS

```bash
cd voice-cloner/chatterbox
pip install -e .
```

This installs all required dependencies including:
- PyTorch 2.6.0
- Torchaudio 2.6.0
- Transformers 4.46.3
- Diffusers 0.29.0
- And other ML dependencies

#### Install Additional Backend Dependencies

```bash
cd ../../backend
pip install fastapi uvicorn python-multipart
```

#### Start the Backend Server

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

### 3. Frontend Setup (React + Vite)

#### Install Node Dependencies

```bash
cd ../frontend/ai-voices
npm install
```

#### Start the Development Server

```bash
npm run dev
```

The frontend will be available at `http://localhost:5173`

## 📁 Project Structure

```
voice-cloner/
├── backend/
│   ├── main.py              # FastAPI server
│   ├── voices.json          # Voice configuration
│   ├── voice-audio/         # Voice sample files
│   └── output.wav           # Generated audio output
├── frontend/ai-voices/
│   ├── src/
│   │   ├── App.jsx          # Main React component
│   │   ├── App.css          # Styling
│   │   └── ...
│   ├── package.json
│   └── vite.config.js
└── voice-cloner/chatterbox/
    ├── src/chatterbox/      # Chatterbox TTS source
    ├── pyproject.toml       # Python dependencies
    └── README.md
```

## 🎮 Usage

### Web Interface

1. **Open the frontend** at `http://localhost:5173`
2. **Select a voice** from the dropdown menu
3. **Enter text** you want to convert to speech
4. **Click "Read Text"** to generate audio
5. **Add new voices** using the "+" button
6. **Delete custom voices** using the trash icon

### API Endpoints

#### Get Available Voices
```http
GET /voices
```

#### Generate Speech
```http
POST /read
Content-Type: application/json

{
  "voice": "voice_id_here",
  "text": "Text to convert to speech"
}
```

#### Add New Voice
```http
POST /add-voice
Content-Type: multipart/form-data

name: Voice Name
file: audio_file.wav
```

#### Delete Voice
```http
DELETE /delete-voice
Content-Type: application/json

{
  "voice_id": "voice_id_to_delete"
}
```

## ⚙️ Configuration

### Voice Configuration (`backend/voices.json`)

```json
[
  {
    "id": "unique_voice_id",
    "name": "Display Name",
    "audio_prompt": "voice-audio/sample.wav",
    "deletable": true
  }
]
```

### Environment Variables

You can optionally set these environment variables:

- `CHATTERBOX_DEVICE`: Set to "cuda", "mps", or "cpu" (default: "mps" on Mac)
- `API_HOST`: Backend host (default: localhost)
- `API_PORT`: Backend port (default: 8000)

## 🔧 Development

### Running Tests

```bash
# Test Chatterbox TTS
cd voice-cloner/chatterbox
python test_chatterbox.py

# Test TTS examples
python example_tts.py
```

### Model Information

This project uses the Chatterbox TTS model from ResembleAI:
- **Model**: Chatterbox TTS
- **Repository**: [ResembleAI/Chatterbox](https://huggingface.co/ResembleAI/Chatterbox)
- **License**: MIT

## 🐛 Troubleshooting

### Common Issues

**Backend won't start:**
- Ensure Python 3.10 is installed
- Check that all pip dependencies are installed
- Verify the virtual environment is activated

**Frontend won't connect to backend:**
- Ensure backend is running on port 8000
- Check CORS settings in `main.py`
- Verify the API URL in frontend code

**Audio generation fails:**
- Check that voice audio files exist in `backend/voice-audio/`
- Verify `voices.json` configuration
- Ensure sufficient disk space for output files

**Model loading issues:**
- On first run, Chatterbox will download model weights
- Ensure stable internet connection
- Check available disk space (models are ~1-2GB)

### GPU Support

For faster inference with NVIDIA GPU:
```bash
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
```

For Apple Silicon Macs, MPS acceleration is enabled by default.

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **Chatterbox TTS** by ResembleAI for the voice cloning technology
- **FastAPI** for the robust backend framework
- **React** and **Vite** for the modern frontend
- **Lucide React** for beautiful icons

## 📞 Support

If you encounter issues:

1. Check the troubleshooting section above
2. Review the example scripts in `voice-cloner/chatterbox/`
3. Open an issue on GitHub with detailed error logs
4. Ensure all dependencies match the versions in `pyproject.toml`

---

**Happy voice cloning! 🎤✨**