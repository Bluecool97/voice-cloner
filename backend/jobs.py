from dataclasses import dataclass, field
from threading import Event, Lock, Thread
from typing import Callable, Dict, Optional
import time
import uuid


TERMINAL_STATUSES = {"completed", "failed", "cancelled"}


@dataclass
class ReadJob:
    job_id: str
    voice_id: str
    text: str
    audio_prompt_path: str
    total_chunks: int
    status: str = "queued"
    current_chunk: int = 0
    current_text: str = ""
    progress: int = 0
    audio_file: Optional[str] = None
    error: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    cancel_event: Event = field(default_factory=Event, repr=False)

    def to_dict(self):
        return {
            "job_id": self.job_id,
            "voice": self.voice_id,
            "status": self.status,
            "current_chunk": self.current_chunk,
            "total_chunks": self.total_chunks,
            "progress": self.progress,
            "message": self.message,
            "audio_file": self.audio_file,
            "error": self.error,
        }

    @property
    def message(self) -> str:
        if self.status == "queued":
            return f"Queued {self.total_chunks} chunks"
        if self.status == "running":
            return f"Generating chunk {self.current_chunk} of {self.total_chunks}"
        if self.status == "cancelling":
            return "Cancelling after the current chunk"
        if self.status == "cancelled":
            return "Generation cancelled"
        if self.status == "completed":
            return f"Generation complete ({self.total_chunks} chunks)"
        if self.status == "failed":
            return self.error or "Generation failed"
        return self.status


class ReadJobStore:
    def __init__(self):
        self._jobs: Dict[str, ReadJob] = {}
        self._lock = Lock()

    def create(self, *, voice_id: str, text: str, audio_prompt_path: str, total_chunks: int) -> ReadJob:
        job = ReadJob(
            job_id=uuid.uuid4().hex,
            voice_id=voice_id,
            text=text,
            audio_prompt_path=audio_prompt_path,
            total_chunks=total_chunks,
        )
        with self._lock:
            self._jobs[job.job_id] = job
        return job

    def get(self, job_id: str) -> Optional[ReadJob]:
        with self._lock:
            return self._jobs.get(job_id)

    def snapshot(self, job_id: str) -> Optional[dict]:
        with self._lock:
            job = self._jobs.get(job_id)
            return job.to_dict() if job else None

    def update(self, job_id: str, updater: Callable[[ReadJob], None]) -> Optional[ReadJob]:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            updater(job)
            job.updated_at = time.time()
            return job

    def cancel(self, job_id: str) -> Optional[ReadJob]:
        def mark_cancelling(job: ReadJob):
            if job.status not in TERMINAL_STATUSES:
                job.status = "cancelling"
                job.cancel_event.set()

        return self.update(job_id, mark_cancelling)


def start_thread(target, *args, **kwargs) -> Thread:
    thread = Thread(target=target, args=args, kwargs=kwargs, daemon=True)
    thread.start()
    return thread
