import { useState, useEffect } from "react";
import axios from "axios";
import { RefreshCcw, Trash } from 'lucide-react';
import './App.css';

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

  useEffect(() => {
    axios.get("http://localhost:8000/voices")
      .then(res => {
        setVoices(res.data);
        if (res.data.length > 0) {
          setSelectedVoice(res.data[0].id);
        }
      })
      .catch(err => console.error(err));
  }, []);

  const handleGetVoices = async () => {
    try {
      const res = await axios.get("http://localhost:8000/voices");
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

  const handleRead = async () => {
    setIsGenerating(true);
    setResponse("Generating");

    try {
      const res = await axios.post("http://localhost:8000/read", {
        voice: selectedVoice,
        text: text
      });

      setResponse("Generation Complete!");
      
      if (res.data.audio_file) {
        const audio = new Audio(`http://localhost:8000${res.data.audio_file}`);
        audio.play();
      }
   } catch (err) {
      console.error(err);
      
      // Check for specific error types
      if (err.response) {
        // Server responded with an error status
        const status = err.response.status;
        const errorMessage = err.response.data?.detail || err.response.data?.message || '';
        
        if (status === 404) {
          if (errorMessage.toLowerCase().includes('audio') || errorMessage.toLowerCase().includes('file')) {
            setResponse("Audio file not found for selected voice. Please try a different voice or contact support.");
          } else if (errorMessage.toLowerCase().includes('voice')) {
            setResponse("Selected voice not found. Please refresh and try again.");
          } else {
            setResponse("Requested resource not found. Please try again.");
          }
        } else if (status === 400) {
          if (errorMessage.toLowerCase().includes('audio') || errorMessage.toLowerCase().includes('file')) {
            setResponse("Invalid audio file for selected voice. Please try a different voice.");
          } else if (errorMessage.toLowerCase().includes('text')) {
            setResponse("Invalid text input. Please check your text and try again.");
          } else {
            setResponse("Invalid request. Please check your input and try again.");
          }
        } else if (status === 500) {
          setResponse("Server error occurred. Please try again later or contact support.");
        } else if (status >= 500) {
          setResponse("Server is temporarily unavailable. Please try again later.");
        } else {
          setResponse(`Error: ${errorMessage || 'Unknown server error occurred'}`);
        }
      } else if (err.request) {
        // Network error - request was made but no response received
        setResponse("Network error. Please check your connection and try again.");
      } else {
        // Something else happened in setting up the request
        setResponse("Unexpected error occurred during generation. Please try again.");
      }
    } finally {
      setIsGenerating(false);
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
      await axios.delete("http://localhost:8000/delete-voice", {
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

    axios.post("http://localhost:8000/add-voice", formData, {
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

  // Component for animated loading dots
  const LoadingDots = () => {
    const [dots, setDots] = useState("");

    useEffect(() => {
      if (!isGenerating) return;

      const interval = setInterval(() => {
        setDots(prev => {
          if (prev === "") return ".";
          if (prev === ".") return "..";
          if (prev === "..") return "...";
          return "";
        });
      }, 500);

      return () => clearInterval(interval);
    }, [isGenerating]);

    return <span className="loading-dots">{dots}</span>;
  };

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
        {isGenerating ? "Generating..." : "Read Text"}
      </button>

      {response && (
        <div className="response-text">
          <strong>Response:&nbsp;</strong> {response}{isGenerating && <LoadingDots />}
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