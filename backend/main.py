from fastapi import FastAPI, HTTPException, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import json
import os
import time
import shutil
import uuid
import torchaudio # for saving audio

from chatterbox.longform import generate_longform_audio, split_text_for_tts

try:
    from .jobs import ReadJobStore, start_thread
    from .runtime import get_tts_model
except ImportError:
    from jobs import ReadJobStore, start_thread
    from runtime import get_tts_model

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ReadRequest(BaseModel):
    voice: str
    text: str

class DeleteVoiceRequest(BaseModel):
    voice_id: str

# Load voices with audio prompt paths
def load_voices():
    voices_path = os.path.join(os.path.dirname(__file__), "voices.json")
    if not os.path.exists(voices_path):
        raise FileNotFoundError("voices.json not found")
    with open(voices_path, "r") as f:
        return json.load(f)

def save_voices(voices_data):
    voices_path = os.path.join(os.path.dirname(__file__), "voices.json")
    with open(voices_path, "w") as f:
        json.dump(voices_data, f, indent=2)

def build_voice_audio_map(voices_data):
    """Build voice audio map from voices data"""
    return {v["id"]: os.path.join(os.path.dirname(__file__), v["audio_prompt"]) for v in voices_data}

def refresh_voices_data():
    """Refresh both voices and voice_audio_map from file"""
    global voices, voice_audio_map
    voices = load_voices()
    voice_audio_map = build_voice_audio_map(voices)

# Initial load
voices = load_voices()
voice_audio_map = build_voice_audio_map(voices)
read_jobs = ReadJobStore()

@app.get("/voices")
def get_voices():
    # Always reload from file to get the most recent data
    try:
        current_voices = load_voices()
        return current_voices
    except FileNotFoundError:
        raise HTTPException(status_code=500, detail="voices.json not found")
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="Invalid voices.json format")

@app.post("/read")
def read_text(request: ReadRequest):
    voice_id = request.voice
    text = request.text
    
    # Refresh voice data to ensure we have the latest voices
    refresh_voices_data()
    
    if voice_id not in voice_audio_map:
        raise HTTPException(status_code=400, detail="Voice not found")
    
    audio_prompt_path = voice_audio_map[voice_id]
    if not os.path.exists(audio_prompt_path):
        raise HTTPException(status_code=400, detail="Audio prompt file not found")
    
    # Generate speech conditioned on audio prompt
    model = get_tts_model()
    generation = generate_longform_audio(model, text, audio_prompt_path=audio_prompt_path)
    wav = generation.wav
    
    # Fix tensor shape for torchaudio.save: [channels, samples]
    audio_tensor = wav.squeeze(0).unsqueeze(0) # remove batch dim, add channel dim
    
    # Save to a temporary file (overwrite each time)
    output_path = os.path.join(os.path.dirname(__file__), "output.wav")
    torchaudio.save(output_path, audio_tensor, sample_rate=model.sr)
    
    # Append timestamp as cache buster
    audio_url = f"/output.wav?t={int(time.time())}"
    
    return {
        "message": f"Generated speech with {voice_id}",
        "audio_file": audio_url, # Frontend fetches this URL to play
        "chunks": generation.chunk_count,
    }

def _job_output_url(job_id):
    return f"/output-{job_id}.wav?t={int(time.time())}"

def _run_read_job(job_id):
    job = read_jobs.get(job_id)
    if not job:
        return

    def mark_running(job_data):
        job_data.status = "running"

    read_jobs.update(job_id, mark_running)

    def update_progress(progress_event):
        def apply(job_data):
            job_data.status = "cancelling" if job_data.cancel_event.is_set() else "running"
            job_data.current_chunk = progress_event.current_chunk
            job_data.total_chunks = progress_event.total_chunks
            job_data.current_text = progress_event.text
            job_data.progress = int((progress_event.current_chunk / progress_event.total_chunks) * 100)

        read_jobs.update(job_id, apply)

    try:
        model = get_tts_model()
        generation = generate_longform_audio(
            model,
            job.text,
            audio_prompt_path=job.audio_prompt_path,
            progress_callback=update_progress,
            should_cancel=job.cancel_event.is_set,
        )

        output_path = os.path.join(os.path.dirname(__file__), f"output-{job_id}.wav")
        torchaudio.save(output_path, generation.wav, sample_rate=model.sr)
        audio_url = _job_output_url(job_id)

        def mark_completed(job_data):
            job_data.status = "completed"
            job_data.current_chunk = generation.chunk_count
            job_data.total_chunks = generation.chunk_count
            job_data.progress = 100
            job_data.audio_file = audio_url

        read_jobs.update(job_id, mark_completed)
    except Exception as exc:
        def mark_failed_or_cancelled(job_data):
            if job_data.cancel_event.is_set():
                job_data.status = "cancelled"
                job_data.progress = job_data.progress or 0
                job_data.error = None
            else:
                job_data.status = "failed"
                job_data.error = str(exc)

        read_jobs.update(job_id, mark_failed_or_cancelled)

@app.post("/read-jobs")
def create_read_job(request: ReadRequest):
    refresh_voices_data()

    if request.voice not in voice_audio_map:
        raise HTTPException(status_code=400, detail="Voice not found")

    audio_prompt_path = voice_audio_map[request.voice]
    if not os.path.exists(audio_prompt_path):
        raise HTTPException(status_code=400, detail="Audio prompt file not found")

    chunks = split_text_for_tts(request.text)
    job = read_jobs.create(
        voice_id=request.voice,
        text=request.text,
        audio_prompt_path=audio_prompt_path,
        total_chunks=len(chunks),
    )
    start_thread(_run_read_job, job.job_id)
    return job.to_dict()

@app.get("/read-jobs/{job_id}")
def get_read_job(job_id: str):
    snapshot = read_jobs.snapshot(job_id)
    if not snapshot:
        raise HTTPException(status_code=404, detail="Job not found")
    return snapshot

@app.delete("/read-jobs/{job_id}")
def cancel_read_job(job_id: str):
    job = read_jobs.cancel(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.to_dict()

@app.post("/add-voice")
async def add_voice(name: str = Form(...), file: UploadFile = Form(...)):
    # Check extension
    if not file.filename.lower().endswith(".wav"):
        raise HTTPException(status_code=400, detail="Only .wav files are supported")
    
    # Create voices dir if not exists
    voices_dir = os.path.join(os.path.dirname(__file__), "voices")
    os.makedirs(voices_dir, exist_ok=True)
    
    # Save file
    voice_id = str(uuid.uuid4())
    save_path = os.path.join(voices_dir, f"{voice_id}.wav")
    
    with open(save_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # Update voices.json
    voices_data = load_voices()  # Load fresh data
    
    new_voice = {
        "id": voice_id,
        "name": name,
        "audio_prompt": f"voices/{voice_id}.wav",
        "deletable": True  # User-created voices are always deletable
    }
    
    voices_data.append(new_voice)
    save_voices(voices_data)
    
    # Refresh in-memory data
    refresh_voices_data()
    
    return {"message": f"Voice '{name}' added successfully", "voice": new_voice}

@app.delete("/delete-voice")
def delete_voice(request: DeleteVoiceRequest):
    voice_id = request.voice_id
    
    # Load fresh data to find the voice
    voices_data = load_voices()
    voice_to_delete = None
    for voice in voices_data:
        if voice["id"] == voice_id:
            voice_to_delete = voice
            break
    
    if not voice_to_delete:
        raise HTTPException(status_code=404, detail="Voice not found")
    
    # Check if voice is deletable
    if not voice_to_delete.get("deletable", False):
        raise HTTPException(status_code=403, detail="This voice cannot be deleted")
    
    # Remove audio file
    audio_file_path = os.path.join(os.path.dirname(__file__), voice_to_delete["audio_prompt"])
    if os.path.exists(audio_file_path):
        try:
            os.remove(audio_file_path)
        except OSError as e:
            raise HTTPException(status_code=500, detail=f"Failed to delete audio file: {str(e)}")
    
    # Remove voice from data and save
    voices_data = [v for v in voices_data if v["id"] != voice_id]
    save_voices(voices_data)
    
    # Refresh in-memory data
    refresh_voices_data()
    
    return {"message": f"Voice '{voice_to_delete['name']}' deleted successfully"}

# Static files serving for audio (optional)
from fastapi.staticfiles import StaticFiles
app.mount("/", StaticFiles(directory=os.path.dirname(__file__), html=True), name="static")
