import React, { useState, useEffect } from 'react';
import { api, CreateVideoRequest, VideoResponse, ProjectDetails, DecisionLog, VideoProvider, AspectRatio } from './services/api';

const STATUS_PROGRESS: Record<string, number> = {
  pending: 0,
  scraping: 10,
  analyzing: 25,
  generating_keyframes: 40,
  designing_wireframes: 55,
  designing_scenes: 70,
  generating_video: 85,
  completed: 100,
  failed: 0,
};

const STATUS_LABELS: Record<string, string> = {
  pending: 'Initializing...',
  scraping: 'Scraping webpage...',
  analyzing: 'Analyzing content...',
  generating_keyframes: 'Generating keyframes...',
  designing_wireframes: 'Designing wireframes...',
  designing_scenes: 'Designing scenes...',
  generating_video: 'Generating video...',
  completed: 'Completed!',
  failed: 'Failed',
};

function App() {
  const [url, setUrl] = useState('');
  const [duration, setDuration] = useState(20);
  const [videoProvider, setVideoProvider] = useState<VideoProvider>('minimax');
  const [aspectRatio, setAspectRatio] = useState<AspectRatio>('landscape');
  const [projectId, setProjectId] = useState<string | null>(null);
  const [status, setStatus] = useState<string>('pending');
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [projectDetails, setProjectDetails] = useState<ProjectDetails | null>(null);
  const [activeTab, setActiveTab] = useState<'details' | 'decisions'>('details');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [editingStep, setEditingStep] = useState<string | null>(null);
  const [editedPrompt, setEditedPrompt] = useState<string>('');

  useEffect(() => {
    if (!projectId || status === 'completed' || status === 'failed') return;

    const interval = setInterval(async () => {
      try {
        const response = await api.getVideoStatus(projectId);
        setStatus(response.status);

        if (response.video_url) {
          setVideoUrl(response.video_url);
        }

        if (response.status === 'completed' || response.status === 'failed') {
          clearInterval(interval);
          const details = await api.getVideoDetails(projectId);
          setProjectDetails(details);
        }
      } catch (err) {
        console.error('Error polling status:', err);
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [projectId, status]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url) return;

    setLoading(true);
    setError(null);
    setProjectId(null);
    setStatus('pending');
    setVideoUrl(null);
    setProjectDetails(null);

    try {
      const request: CreateVideoRequest = { 
        url, 
        duration, 
        video_provider: videoProvider,
        aspect_ratio: aspectRatio 
      };
      const response = await api.createVideo(request);
      setProjectId(response.id);
      setStatus(response.status);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create video');
    } finally {
      setLoading(false);
    }
  };

  const handleRebuild = async (step: string, modifiedPrompt: string) => {
    if (!projectId) return;

    setLoading(true);
    try {
      await api.rebuildFromStep({
        project_id: projectId,
        step,
        modified_prompt: modifiedPrompt,
      });
      setEditingStep(null);
      setEditedPrompt('');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to rebuild');
    } finally {
      setLoading(false);
    }
  };

  const progress = STATUS_PROGRESS[status] || 0;

  return (
    <div className="container">
      <header className="header">
        <h1>WebToVideo</h1>
        <p>Transform any webpage into an engaging video with AI</p>
      </header>

      <div className="card">
        <form onSubmit={handleSubmit}>
          <div className="input-group">
            <input
              type="url"
              placeholder="Enter webpage URL..."
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              required
              style={{ flex: 2 }}
            />
            <input
              type="number"
              placeholder="Duration (sec)"
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
              min={10}
              max={60}
              style={{ width: '130px' }}
            />
            <select
              value={aspectRatio}
              onChange={(e) => setAspectRatio(e.target.value as AspectRatio)}
              style={{
                padding: '1rem',
                borderRadius: '12px',
                background: 'rgba(255, 255, 255, 0.05)',
                border: '2px solid rgba(255, 255, 255, 0.1)',
                color: '#fff',
                fontSize: '1rem',
                cursor: 'pointer'
              }}
            >
              <option value="landscape">Landscape (16:9)</option>
              <option value="portrait">Portrait (9:16)</option>
            </select>
            <select
              value={videoProvider}
              onChange={(e) => setVideoProvider(e.target.value as VideoProvider)}
              style={{
                padding: '1rem',
                borderRadius: '12px',
                background: 'rgba(255, 255, 255, 0.05)',
                border: '2px solid rgba(255, 255, 255, 0.1)',
                color: '#fff',
                fontSize: '1rem',
                cursor: 'pointer'
              }}
            >
              <option value="minimax">MiniMax</option>
              <option value="zhipu">ZhipuAI</option>
            </select>
            <button
              type="submit"
              className="button button-primary"
              disabled={loading || !url}
            >
              {loading ? <><span className="loading-spinner"></span>Processing...</> : 'Generate Video'}
            </button>
          </div>
        </form>

        {error && (
          <div style={{ color: '#ef4444', marginTop: '1rem' }}>{error}</div>
        )}

        {projectId && (
          <div className="status-section">
            <span className={`status-badge status-${status}`}>
              {STATUS_LABELS[status] || status}
            </span>
            <div className="progress-bar">
              <div
                className="progress-fill"
                style={{ width: `${progress}%` }}
              />
            </div>
            <small style={{ color: '#888' }}>
              Project ID: {projectId} | Provider: {projectDetails?.video_provider || videoProvider} | {projectDetails?.aspect_ratio || aspectRatio === 'landscape' ? '16:9 Landscape' : '9:16 Portrait'}
            </small>
          </div>
        )}

        {videoUrl && (
          <div className="video-container">
            <video controls src={videoUrl} />
          </div>
        )}
      </div>

      {projectDetails && (
        <div className="card">
          <div className="tabs">
            <button
              className={`tab ${activeTab === 'details' ? 'active' : ''}`}
              onClick={() => setActiveTab('details')}
            >
              Details
            </button>
            <button
              className={`tab ${activeTab === 'decisions' ? 'active' : ''}`}
              onClick={() => setActiveTab('decisions')}
            >
              Decision Logs
            </button>
          </div>

          {activeTab === 'details' && (
            <div>
              <h3 style={{ marginBottom: '1rem' }}>Analysis Results</h3>
              {projectDetails.analysis && (
                <div className="decision-log">
                  <h4>Page Type: {projectDetails.analysis.page_type}</h4>
                  <pre>{JSON.stringify(projectDetails.analysis, null, 2)}</pre>
                </div>
              )}
              {projectDetails.scraped_data && (
                <div className="decision-log">
                  <h4>Scraped Data</h4>
                  <pre>{JSON.stringify(projectDetails.scraped_data, null, 2)}</pre>
                </div>
              )}
            </div>
          )}

          {activeTab === 'decisions' && (
            <div className="decision-logs">
              <h3 style={{ marginBottom: '1rem' }}>Chain of Thought</h3>
              <p style={{ color: '#888', marginBottom: '1rem', fontSize: '0.875rem' }}>
                View and modify prompts to rebuild specific steps
              </p>
              {projectDetails.decision_logs.map((log: DecisionLog) => (
                <div key={log.id} className="decision-log">
                  <h4>
                    {log.step} - {new Date(log.timestamp).toLocaleTimeString()}
                  </h4>
                  {editingStep === log.step ? (
                    <div>
                      <textarea
                        value={editedPrompt}
                        onChange={(e) => setEditedPrompt(e.target.value)}
                      />
                      <div style={{ marginTop: '0.5rem', display: 'flex', gap: '0.5rem' }}>
                        <button
                          className="button button-primary"
                          onClick={() => handleRebuild(log.step, editedPrompt)}
                          disabled={loading}
                        >
                          Rebuild from this step
                        </button>
                        <button
                          className="button"
                          onClick={() => {
                            setEditingStep(null);
                            setEditedPrompt('');
                          }}
                          style={{ background: 'rgba(255,255,255,0.1)', color: '#fff' }}
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div>
                      <pre>{log.prompt}</pre>
                      <button
                        className="button"
                        onClick={() => {
                          setEditingStep(log.step);
                          setEditedPrompt(log.prompt);
                        }}
                        style={{
                          marginTop: '0.5rem',
                          background: 'rgba(255,255,255,0.05)',
                          color: '#00d4ff',
                          fontSize: '0.75rem',
                          padding: '0.5rem 1rem'
                        }}
                      >
                        Edit & Rebuild
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default App;
