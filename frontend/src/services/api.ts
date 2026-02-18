import axios from 'axios';

const API_BASE = '/api';

export type VideoProvider = 'minimax' | 'zhipu';
export type AspectRatio = 'landscape' | 'portrait';

export interface CreateVideoRequest {
  url: string;
  duration?: number;
  video_provider?: VideoProvider;
  aspect_ratio?: AspectRatio;
}

export interface VideoResponse {
  id: string;
  status: string;
  message: string;
  video_url?: string;
}

export interface DecisionLog {
  id: string;
  step: string;
  timestamp: string;
  prompt: string;
  response: any;
  reasoning: string;
  metadata: any;
}

export interface Project {
  id: string;
  url: string;
  status: string;
  video_url: string | null;
  video_provider?: VideoProvider;
  aspect_ratio?: AspectRatio;
  duration?: string;
  created_at?: string;
}

export interface ProjectDetails {
  id: string;
  url: string;
  status: string;
  video_url: string | null;
  video_provider?: VideoProvider;
  aspect_ratio?: AspectRatio;
  scraped_data: any;
  analysis: any;
  decision_logs: DecisionLog[];
}

export const api = {
  createVideo: async (data: CreateVideoRequest): Promise<VideoResponse> => {
    const response = await axios.post(`${API_BASE}/videos`, data);
    return response.data;
  },

  getVideoStatus: async (projectId: string): Promise<VideoResponse> => {
    const response = await axios.get(`${API_BASE}/videos/${projectId}`);
    return response.data;
  },

  getVideoDetails: async (projectId: string): Promise<ProjectDetails> => {
    const response = await axios.get(`${API_BASE}/videos/${projectId}/details`);
    return response.data;
  },

  getDecisions: async (projectId: string): Promise<{ decisions: DecisionLog[] }> => {
    const response = await axios.get(`${API_BASE}/videos/${projectId}/decisions`);
    return response.data;
  },

  rebuildFromStep: async (data: {
    project_id: string;
    step: string;
    modified_prompt?: string;
  }): Promise<{ success: boolean; message: string }> => {
    const response = await axios.post(`${API_BASE}/videos/rebuild`, data);
    return response.data;
  },

  listProjects: async (): Promise<{ projects: Project[] }> => {
    const response = await axios.get(`${API_BASE}/projects`);
    return response.data;
  },
};
