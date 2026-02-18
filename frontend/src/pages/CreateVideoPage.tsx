import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, CreateVideoRequest, ProjectDetails, VideoProvider, AspectRatio } from '../services/api';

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

export default function CreateVideoPage() {
  const navigate = useNavigate();
  const [url, setUrl] = useState('');
  const [duration, setDuration] = useState(20);
  const [videoProvider, setVideoProvider] = useState<VideoProvider>('minimax');
  const [aspectRatio, setAspectRatio] = useState<AspectRatio>('landscape');
  const [projectId, setProjectId] = useState<string | null>(null);
  const [status, setStatus] = useState<string>('pending');
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [projectDetails, setProjectDetails] = useState<ProjectDetails | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

  const progress = STATUS_PROGRESS[status] || 0;

  return (
    <div className="container">
      <header className="header">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <Link to="/" style={{ color: '#888', fontSize: '0.875rem', textDecoration: 'none' }}>
              ← Back to Projects
            </Link>
            <h1 style={{ marginTop: '0.5rem' }}>Create Video</h1>
          </div>
        </div>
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
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <small style={{ color: '#888' }}>
                Project ID: {projectId}
              </small>
              <button
                className="button"
                onClick={() => navigate(`/project/${projectId}`)}
                style={{
                  background: 'rgba(255,255,255,0.05)',
                  color: '#00d4ff',
                  fontSize: '0.75rem',
                  padding: '0.5rem 1rem'
                }}
              >
                View Details
              </button>
            </div>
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
          <h3 style={{ marginBottom: '1rem' }}>Generation Complete!</h3>
          <p style={{ color: '#888', marginBottom: '1rem' }}>
            Your video has been generated successfully.
          </p>
          <button
            className="button button-primary"
            onClick={() => navigate(`/project/${projectId}`)}
          >
            View Full Project Details
          </button>
        </div>
      )}
    </div>
  );
}

function Link({ to, children, style }: { to: string; children: React.ReactNode; style?: React.CSSProperties }) {
  const navigate = useNavigate();
  return (
    <a 
      href={to} 
      onClick={(e) => { e.preventDefault(); navigate(to); }}
      style={style}
    >
      {children}
    </a>
  );
}
