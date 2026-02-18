import { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api, ProjectDetails, DecisionLog } from '../services/api';

const STATUS_COLORS: Record<string, string> = {
  pending: '#fbbf24',
  scraping: '#60a5fa',
  analyzing: '#60a5fa',
  generating_keyframes: '#a78bfa',
  designing_wireframes: '#a78bfa',
  designing_scenes: '#a78bfa',
  generating_video: '#f472b6',
  completed: '#34d399',
  failed: '#f87171',
};

export default function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const [project, setProject] = useState<ProjectDetails | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'video' | 'analysis' | 'logs'>('video');
  const [editingStep, setEditingStep] = useState<string | null>(null);
  const [editedPrompt, setEditedPrompt] = useState<string>('');

  useEffect(() => {
    if (projectId) {
      loadProject();
    }
  }, [projectId]);

  const loadProject = async () => {
    if (!projectId) return;
    try {
      setLoading(true);
      const details = await api.getVideoDetails(projectId);
      setProject(details);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load project');
    } finally {
      setLoading(false);
    }
  };

  const handleRebuild = async (step: string, modifiedPrompt: string) => {
    if (!projectId) return;
    try {
      await api.rebuildFromStep({
        project_id: projectId,
        step,
        modified_prompt: modifiedPrompt,
      });
      setEditingStep(null);
      setEditedPrompt('');
      alert('Rebuild initiated! Check the projects list for the new project.');
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to rebuild');
    }
  };

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleString();
  };

  if (loading) {
    return (
      <div className="container">
        <div className="card" style={{ textAlign: 'center', padding: '3rem' }}>
          <span className="loading-spinner"></span>
          <p style={{ marginTop: '1rem', color: '#888' }}>Loading project...</p>
        </div>
      </div>
    );
  }

  if (error || !project) {
    return (
      <div className="container">
        <div className="card" style={{ color: '#ef4444', textAlign: 'center' }}>
          {error || 'Project not found'}
        </div>
        <Link to="/" className="button" style={{ marginTop: '1rem' }}>
          Back to Projects
        </Link>
      </div>
    );
  }

  return (
    <div className="container">
      <header className="header">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div>
            <Link to="/" style={{ color: '#888', fontSize: '0.875rem', textDecoration: 'none' }}>
              ← Back to Projects
            </Link>
            <h1 style={{ marginTop: '0.5rem' }}>Project Details</h1>
          </div>
          <span
            className="status-badge"
            style={{ background: STATUS_COLORS[project.status] || '#888' }}
          >
            {project.status}
          </span>
        </div>
      </header>

      <div className="card">
        <div style={{ marginBottom: '1rem', fontSize: '0.875rem', color: '#888' }}>
          <p><strong>URL:</strong> {project.url}</p>
          <p><strong>Project ID:</strong> {project.id}</p>
          <p><strong>Provider:</strong> {project.video_provider || 'minimax'} | <strong>Aspect:</strong> {project.aspect_ratio || 'landscape'}</p>
        </div>

        <div className="tabs">
          <button
            className={`tab ${activeTab === 'video' ? 'active' : ''}`}
            onClick={() => setActiveTab('video')}
          >
            Video
          </button>
          <button
            className={`tab ${activeTab === 'analysis' ? 'active' : ''}`}
            onClick={() => setActiveTab('analysis')}
          >
            Analysis
          </button>
          <button
            className={`tab ${activeTab === 'logs' ? 'active' : ''}`}
            onClick={() => setActiveTab('logs')}
          >
            Thinking Logs
          </button>
        </div>

        {activeTab === 'video' && (
          <div>
            {project.video_url ? (
              <div className="video-container">
                <video controls src={project.video_url} style={{ width: '100%' }} />
              </div>
            ) : (
              <div style={{ textAlign: 'center', padding: '3rem', color: '#888' }}>
                {project.status === 'failed' 
                  ? 'Video generation failed'
                  : 'Video is being generated...'}
              </div>
            )}
          </div>
        )}

        {activeTab === 'analysis' && (
          <div>
            {project.analysis && (
              <div className="decision-log">
                <h4>Page Analysis</h4>
                <p><strong>Type:</strong> {project.analysis.page_type}</p>
                <p><strong>Confidence:</strong> {(project.analysis.confidence * 100).toFixed(0)}%</p>
                {project.analysis.target_audience && (
                  <p><strong>Target Audience:</strong> {project.analysis.target_audience}</p>
                )}
                {project.analysis.tone && (
                  <p><strong>Tone:</strong> {project.analysis.tone}</p>
                )}
                <details style={{ marginTop: '1rem' }}>
                  <summary style={{ cursor: 'pointer', color: '#00d4ff' }}>View Full Analysis</summary>
                  <pre style={{ marginTop: '0.5rem', fontSize: '0.75rem' }}>
                    {JSON.stringify(project.analysis, null, 2)}
                  </pre>
                </details>
              </div>
            )}
            
            {project.scraped_data && (
              <div className="decision-log">
                <h4>Scraped Content</h4>
                <p><strong>Title:</strong> {project.scraped_data.title}</p>
                {project.scraped_data.description && (
                  <p><strong>Description:</strong> {project.scraped_data.description}</p>
                )}
                <details style={{ marginTop: '1rem' }}>
                  <summary style={{ cursor: 'pointer', color: '#00d4ff' }}>View Full Data</summary>
                  <pre style={{ marginTop: '0.5rem', fontSize: '0.75rem' }}>
                    {JSON.stringify(project.scraped_data, null, 2)}
                  </pre>
                </details>
              </div>
            )}
          </div>
        )}

        {activeTab === 'logs' && (
          <div className="decision-logs">
            <p style={{ color: '#888', marginBottom: '1rem', fontSize: '0.875rem' }}>
              View the AI's thinking process and modify prompts to rebuild from any step.
            </p>
            {project.decision_logs.map((log: DecisionLog) => (
              <div key={log.id} className="decision-log">
                <div style={{ 
                  display: 'flex', 
                  justifyContent: 'space-between', 
                  alignItems: 'center',
                  marginBottom: '0.5rem'
                }}>
                  <h4 style={{ margin: 0 }}>{log.step}</h4>
                  <span style={{ fontSize: '0.75rem', color: '#666' }}>
                    {formatDate(log.timestamp)}
                  </span>
                </div>
                
                {editingStep === log.step ? (
                  <div>
                    <textarea
                      value={editedPrompt}
                      onChange={(e) => setEditedPrompt(e.target.value)}
                      style={{ minHeight: '150px' }}
                    />
                    <div style={{ marginTop: '0.5rem', display: 'flex', gap: '0.5rem' }}>
                      <button
                        className="button button-primary"
                        onClick={() => handleRebuild(log.step, editedPrompt)}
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
                    <details>
                      <summary style={{ cursor: 'pointer', color: '#00d4ff', fontSize: '0.875rem' }}>
                        View Prompt
                      </summary>
                      <pre style={{ marginTop: '0.5rem', fontSize: '0.75rem' }}>{log.prompt}</pre>
                    </details>
                    
                    {log.reasoning && (
                      <p style={{ fontSize: '0.875rem', color: '#a0a0a0', marginTop: '0.5rem' }}>
                        <strong>Reasoning:</strong> {log.reasoning}
                      </p>
                    )}
                    
                    {log.response && (
                      <details style={{ marginTop: '0.5rem' }}>
                        <summary style={{ cursor: 'pointer', color: '#888', fontSize: '0.75rem' }}>
                          Response
                        </summary>
                        <pre style={{ marginTop: '0.5rem', fontSize: '0.7rem' }}>
                          {typeof log.response === 'string' 
                            ? log.response 
                            : JSON.stringify(log.response, null, 2)}
                        </pre>
                      </details>
                    )}
                    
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
    </div>
  );
}
