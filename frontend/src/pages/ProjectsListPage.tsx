import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api, Project } from '../services/api';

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

const STATUS_LABELS: Record<string, string> = {
  pending: 'Pending',
  scraping: 'Scraping',
  analyzing: 'Analyzing',
  generating_keyframes: 'Keyframes',
  designing_wireframes: 'Wireframes',
  designing_scenes: 'Scenes',
  generating_video: 'Generating',
  completed: 'Completed',
  failed: 'Failed',
};

export default function ProjectsListPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadProjects();
  }, []);

  const loadProjects = async () => {
    try {
      setLoading(true);
      const response = await api.listProjects();
      setProjects(response.projects);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load projects');
    } finally {
      setLoading(false);
    }
  };

  const formatDate = (dateStr: string | undefined) => {
    if (!dateStr) return 'N/A';
    return new Date(dateStr).toLocaleString();
  };

  const truncateUrl = (url: string, maxLen: number = 50) => {
    if (url.length <= maxLen) return url;
    return url.substring(0, maxLen) + '...';
  };

  return (
    <div className="container">
      <header className="header">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <h1>WebToVideo</h1>
            <p>Transform any webpage into an engaging video with AI</p>
          </div>
          <Link to="/create" className="button button-primary">
            + New Video
          </Link>
        </div>
      </header>

      {loading ? (
        <div className="card" style={{ textAlign: 'center', padding: '3rem' }}>
          <span className="loading-spinner"></span>
          <p style={{ marginTop: '1rem', color: '#888' }}>Loading projects...</p>
        </div>
      ) : error ? (
        <div className="card" style={{ color: '#ef4444', textAlign: 'center' }}>
          {error}
        </div>
      ) : projects.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: '3rem' }}>
          <p style={{ color: '#888', marginBottom: '1rem' }}>No projects yet</p>
          <Link to="/create" className="button button-primary">
            Create your first video
          </Link>
        </div>
      ) : (
        <div className="projects-grid">
          {projects.map((project) => (
            <Link
              key={project.id}
              to={`/project/${project.id}`}
              className="card project-card"
              style={{ textDecoration: 'none', color: 'inherit' }}
            >
              <div className="project-header">
                <span
                  className="status-badge"
                  style={{
                    background: STATUS_COLORS[project.status] || '#888',
                    fontSize: '0.75rem',
                  }}
                >
                  {STATUS_LABELS[project.status] || project.status}
                </span>
                <span style={{ fontSize: '0.75rem', color: '#888' }}>
                  {project.video_provider || 'minimax'} / {project.aspect_ratio || 'landscape'}
                </span>
              </div>
              
              <h3 style={{ 
                fontSize: '1rem', 
                marginBottom: '0.5rem',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}>
                {truncateUrl(project.url)}
              </h3>
              
              <p style={{ fontSize: '0.75rem', color: '#666', marginBottom: '0.5rem' }}>
                {formatDate(project.created_at)}
              </p>
              
              {project.video_url && (
                <div style={{ marginTop: 'auto' }}>
                  <div
                    style={{
                      background: 'rgba(0, 212, 255, 0.1)',
                      borderRadius: '8px',
                      padding: '0.5rem',
                      fontSize: '0.75rem',
                      color: '#00d4ff',
                    }}
                  >
                    Video Ready
                  </div>
                </div>
              )}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
