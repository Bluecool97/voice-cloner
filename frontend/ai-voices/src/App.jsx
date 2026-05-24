import { useState, useEffect, useRef } from "react";
import axios from "axios";
import { RefreshCcw, Square, Trash } from 'lucide-react';
import './App.css';

const API_BASE_URL = "http://localhost:8000";
const POLL_INTERVAL_MS = 500;

function App() {
  const [voices, setVoices] = useState([]);
  const [selectedVoice, setSelectedVoice] = useState("");
  const [text, setText] = useState("");
  const [response, setResponse] = useState("");
  const [isGenerating, setIsGenerating] = useState(false);
  const [showModal, setShowModal] = useState(false);
  const [newVoiceName, setNewVoiceName] = useState("");
  const [newVoiceFile, setNewVoiceFile] = useState(null);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [voiceToDelete, setVoiceToDelete] = useState(null);
  const [activeJobId, setActiveJobId] = useState(null);
  const [jobStatus, setJobStatus] = useState(null);
  const pollTimerRef = useRef(null);

  const clearPollTimer = () => {
    if (pollTimerRef.current) {
      clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  };

  useEffect(() => {
    axios.get(`${API_BASE_URL}/voices`)
      .then(res => {
        setVoices(res.data);
        if (res.data.length > 0) {
          setSelectedVoice(res.data[0].id);
        }
      })
      .catch(err => console.error(err));

    return () => clearPollTimer();
  }, []);

  const handleGetVoices = async () => {
    try {
      const res = await axios.get(`${API_BASE_URL}/voices`);
      setVoices(res.data);
      if (res.data.length > 0) {
        setSelectedVoice(res.data[0].id);
      } else {
        setSelectedVoice("");
      }
    } catch (err) {
      console.error(err);
      setResponse("Error fetching voices. Please try again later.");
    }
  };

  const finishJob = (status) => {
    clearPollTimer();
    setJobStatus(status);
    setActiveJobId(null);
    setIsGenerating(false);

    if (status.status === "completed") {
      setResponse("Generation complete!");
      if (status.audio_file) {
        const audio = new Audio(`${API_BASE_URL}${status.audio_file}`);
        audio.play();
      }
    } else if (status.status === "cancelled") {
      setResponse("Generation cancelled.");
    } else if (status.status === "failed") {
      setResponse(status.error || "Generation failed.");
    }
  };

  const pollJob = async (jobId) => {
    try {
      const res = await axios.get(`${API_BASE_URL}/read-jobs/${jobId}`);
      const status = res.data;
      setJobStatus(status);

      if (["completed", "failed", "cancelled"].includes(status.status)) {
        finishJob(status);
        return;
      }

      pollTimerRef.current = setTimeout(() => pollJob(jobId), POLL_INTERVAL_MS);
    } catch (err) {
      console.error(err);
      clearPollTimer();
      setIsGenerating(false);
      setActiveJobId(null);
      setResponse("Lost connection while checking generation progress.");
    }
  };

  const getGenerationErrorMessage = (err) => {
    if (err.response) {
      const status = err.response.status;
      const errorMessage = err.response.data?.detail || err.response.data?.message || '';

      if (status === 404) {
        if (errorMessage.toLowerCase().includes('audio') || errorMessage.toLowerCase().includes('file')) {
          return "Audio file not found for selected voice. Please try a different voice or contact support.";
        }
        if (errorMessage.toLowerCase().includes('voice')) {
          return "Selected voice not found. Please refresh and try again.";
        }
        return "Requested resource not found. Please try again.";
      }
      if (status === 400) {
        if (errorMessage.toLowerCase().includes('audio') || errorMessage.toLowerCase().includes('file')) {
          return "Invalid audio file for selected voice. Please try a different voice.";
        }
        if (errorMessage.toLowerCase().includes('text')) {
          return "Invalid text input. Please check your text and try again.";
        }
        return "Invalid request. Please check your input and try again.";
      }
      if (status === 500) {
        return "Server error occurred. Please try again later or contact support.";
      }
      if (status >= 500) {
        return "Server is temporarily unavailable. Please try again later.";
      }
      return `Error: ${errorMessage || 'Unknown server error occurred'}`;
    }
    if (err.request) {
      return "Network error. Please check your connection and try again.";
    }
    return "Unexpected error occurred during generation. Please try again.";
  };

  const handleRead = async () => {
    clearPollTimer();
    setIsGenerating(true);
    setResponse("");
    setJobStatus({
      status: "queued",
      current_chunk: 0,
      total_chunks: 0,
      progress: 0,
      message: "Preparing generation job"
    });

    try {
      const res = await axios.post(`${API_BASE_URL}/read-jobs`, {
        voice: selectedVoice,
        text: text
      });
      setActiveJobId(res.data.job_id);
      setJobStatus(res.data);
      pollJob(res.data.job_id);
   } catch (err) {
      console.error(err);
      setResponse(getGenerationErrorMessage(err));
      setJobStatus(null);
      setActiveJobId(null);
      setIsGenerating(false);
    }
  };

  const handleCancelGeneration = async () => {
    if (!activeJobId) return;

    clearPollTimer();
    setJobStatus(prev => prev ? { ...prev, status: "cancelling", message: "Cancelling after the current chunk" } : prev);

    try {
      const res = await axios.delete(`${API_BASE_URL}/read-jobs/${activeJobId}`);
      setJobStatus(res.data);
      pollJob(activeJobId);
    } catch (err) {
      console.error(err);
      setResponse("Unable to cancel generation. Please try again.");
      pollJob(activeJobId);
    }
  };

  const handleDeleteVoice = (voiceId, voiceName) => {
    const voice = voices.find(v => v.id === voiceId);
    if (voice && voice.deletable) {
      setVoiceToDelete({ id: voiceId, name: voiceName });
      setShowDeleteConfirm(true);
    }
  };

  const confirmDeleteVoice = async () => {
    if (!voiceToDelete) return;

    try {
      await axios.delete(`${API_BASE_URL}/delete-voice`, {
        data: { voice_id: voiceToDelete.id }
      });

      // Remove from local state
      setVoices(prev => prev.filter(v => v.id !== voiceToDelete.id));
      
      // If the deleted voice was selected, select the first available voice
      if (selectedVoice === voiceToDelete.id) {
        const remainingVoices = voices.filter(v => v.id !== voiceToDelete.id);
        if (remainingVoices.length > 0) {
          setSelectedVoice(remainingVoices[0].id);
        } else {
          setSelectedVoice("");
        }
      }

      setShowDeleteConfirm(false);
      setVoiceToDelete(null);
    } catch (err) {
      console.error(err);
      alert(err.response?.data?.detail || "Error deleting voice");
      setShowDeleteConfirm(false);
      setVoiceToDelete(null);
    }
  };

  const cancelDeleteVoice = () => {
    setShowDeleteConfirm(false);
    setVoiceToDelete(null);
  };

  const handleAddVoice = () => {
    if (!newVoiceName || !newVoiceFile) {
      alert("Please enter a name and select a .wav file");
      return;
    }

    const formData = new FormData();
    formData.append("name", newVoiceName);
    formData.append("file", newVoiceFile);

    axios.post(`${API_BASE_URL}/add-voice`, formData, {
      headers: { "Content-Type": "multipart/form-data" }
    })
      .then(res => {
        setVoices(prev => [...prev, res.data.voice]);
        setSelectedVoice(res.data.voice.id);
        setShowModal(false);
        setNewVoiceName("");
        setNewVoiceFile(null);
      })
      .catch(err => {
        console.error(err);
        alert(err.response?.data?.detail || "Error adding voice");
      });
  };

  const progressValue = jobStatus?.progress ?? 0;
  const hasChunkCount = Boolean(jobStatus?.total_chunks);

  return (
    <div className="app-container">
      <h2>AI Voice Cloner + Reader</h2>
      
      <label>Choose a voice: </label>
      <div className="voice-select-container">
        <div className="voice-dropdown-wrapper">
          <select
            value={selectedVoice}
            onChange={(e) => setSelectedVoice(e.target.value)}
            disabled={isGenerating}
          >
            {voices.map(voice => (
              <option key={voice.id} value={voice.id}>
                {voice.name}
              </option>
            ))}
          </select>
          
          {/* Delete buttons for deletable voices */}
          {voices.map(voice => 
            voice.deletable && voice.id === selectedVoice && (
              <button
                key={`delete-${voice.id}`}
                className="delete-voice-button"
                onClick={() => handleDeleteVoice(voice.id, voice.name)}
                disabled={isGenerating}
                title={`Delete ${voice.name}`}
              >
                <Trash size={16} />
              </button>
            )
          )}
        </div>

        <button 
          className="add-voice-button" 
          onClick={() => setShowModal(true)}
          disabled={isGenerating}
        >
          +
        </button>

        <button 
          className="refresh-voices-button" 
          onClick={handleGetVoices}
          disabled={isGenerating}
          title="Refresh Voices"
        >
          <RefreshCcw size={20} />
        </button>
      </div>

      <textarea
        rows={5}
        cols={40}
        placeholder="Type text here..."
        value={text}
        onChange={(e) => setText(e.target.value)}
        disabled={isGenerating}
      />

      <button
        onClick={handleRead}
        disabled={isGenerating || !text.trim()}
        className={`read-button ${isGenerating ? "generating" : ""}`}
      >
        Read Text
      </button>

      {isGenerating && jobStatus && (
        <div className="generation-progress" role="status" aria-live="polite">
          <div className="progress-header">
            <div>
              <strong>{jobStatus.message || "Generating audio"}</strong>
              {hasChunkCount && (
                <span>
                  Chunk {jobStatus.current_chunk || 0} of {jobStatus.total_chunks}
                </span>
              )}
            </div>
            <button
              type="button"
              className="cancel-generation-button"
              onClick={handleCancelGeneration}
              disabled={jobStatus.status === "cancelling"}
              title="Cancel generation"
            >
              <Square size={16} />
              Cancel
            </button>
          </div>
          <div className="progress-track" aria-label="Generation progress">
            <div className="progress-fill" style={{ width: `${Math.max(0, Math.min(100, progressValue))}%` }} />
          </div>
          <div className="progress-meta">
            <span>{progressValue}%</span>
            <span>{jobStatus.status}</span>
          </div>
        </div>
      )}

      {response && (
        <div className="response-text">
          <strong>Response:&nbsp;</strong> {response}
        </div>
      )}

      {showModal && (
        <div className="modal-backdrop">
          <div className="modal-content">
            <h3>Add New Voice</h3>
            <input
              type="text"
              placeholder="Voice name"
              value={newVoiceName}
              onChange={(e) => setNewVoiceName(e.target.value)}
              className="modal-input"
            />
            <input
              type="file"
              accept=".wav"
              onChange={(e) => setNewVoiceFile(e.target.files[0])}
              className="modal-input"
            />
            <div className="modal-buttons">
              <button onClick={handleAddVoice}>Save</button>
              <button onClick={() => setShowModal(false)}>Cancel</button>
            </div>
          </div>
        </div>
      )}
        {showDeleteConfirm && (
        <div className="modal-backdrop">
          <div className="modal-content">
            <h3>Delete Voice</h3>
            <p>Are you sure you want to remove the voice "{voiceToDelete?.name}"?</p>
            <p className="warning-text">This action cannot be undone.</p>
            <div className="modal-buttons">
              <button onClick={confirmDeleteVoice} className="delete-confirm-btn">
                Delete
              </button>
              <button onClick={cancelDeleteVoice}>Cancel</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
