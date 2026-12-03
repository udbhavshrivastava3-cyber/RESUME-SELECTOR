// ResumeIQ API service — connects the existing frontend to the FastAPI backend.
// Base URL comes from Vite env: VITE_API_URL (default http://localhost:8000/api).

// Exported so non-auth pages (Settings health check) can show the resolved base URL.
export const API_URL = (import.meta.env?.VITE_API_URL || 'http://localhost:8000/api').replace(/\/$/, '');

const API_BASE = API_URL;

const TOKEN_KEY = 'resumeiq_token';

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (token) =>
  token ? localStorage.setItem(TOKEN_KEY, token) : localStorage.removeItem(TOKEN_KEY);

/**
 * Low-level request helper. Returns parsed `data` from the backend envelope
 * { success, data } or throws ApiError with a human-readable message.
 */
async function request(path, { method = 'GET', body, headers = {}, isForm = false } = {}) {
  const opts = { method, headers: { ...headers } };

  if (!isForm) opts.headers['Content-Type'] = 'application/json';
  const token = getToken();
  if (token) opts.headers['Authorization'] = `Bearer ${token}`;

  if (body !== undefined) {
    opts.body = isForm ? body : JSON.stringify(body);
  }

  let resp;
  try {
    resp = await fetch(`${API_BASE}${path}`, opts);
  } catch {
    // Network failure (backend down) — caller decides how to degrade.
    const err = new ApiError('Cannot reach the ResumeIQ server.', 0, true);
    throw err;
  }

  let payload = null;
  try {
    payload = await resp.json();
  } catch {
    payload = null;
  }

  if (!resp.ok || payload?.success === false) {
    const message = payload?.message || `Request failed (${resp.status}).`;
    throw new ApiError(message, resp.status, false, payload?.detail);
  }
  return payload?.data ?? payload;
}

export class ApiError extends Error {
  constructor(message, status = 0, isNetwork = false, detail = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.isNetwork = isNetwork;
    this.detail = detail;
  }
}

// ---------------------------------------------------------------- Auth
export const authApi = {
  async register(name, email, company, password) {
    const data = await request('/auth/register', {
      method: 'POST',
      body: { name, email, company, password },
    });
    setToken(data.token);
    return data.user;
  },

  async login(email, password, rememberMe = true) {
    const data = await request('/auth/login', {
      method: 'POST',
      body: { email, password, rememberMe },
    });
    setToken(data.token);
    return data.user;
  },

  async me() {
    const data = await request('/auth/me');
    return data.user;
  },

  async logout() {
    try {
      await request('/auth/logout', { method: 'POST' });
    } finally {
      setToken(null);
    }
  },

  async updateProfile(fields) {
    const data = await request('/users/me', { method: 'PUT', body: fields });
    return data.user;
  },

  async forgotPassword(email) {
    return request('/auth/forgot-password', { method: 'POST', body: { email } });
  },
};

// ---------------------------------------------------------------- Jobs
export const jobsApi = {
  create(job) {
    return request('/jobs', { method: 'POST', body: job });
  },
  list(params = {}) {
    const qs = new URLSearchParams(params).toString();
    return request(`/jobs${qs ? `?${qs}` : ''}`);
  },
  get(jobId) {
    return request(`/jobs/${jobId}`);
  },
  update(jobId, patch) {
    return request(`/jobs/${jobId}`, { method: 'PUT', body: patch });
  },
  remove(jobId) {
    return request(`/jobs/${jobId}`, { method: 'DELETE' });
  },
};

// ---------------------------------------------------------------- Resumes
export const resumesApi = {
  async upload(file, { jobId } = {}) {
    const form = new FormData();
    form.append('file', file);
    if (jobId) form.append('job_id', jobId);
    const data = await request('/resumes/upload', {
      method: 'POST',
      body: form,
      isForm: true,
    });
    return data; // { resume_id, file_name, resume: parsed }
  },
  list(params = {}) {
    const qs = new URLSearchParams(params).toString();
    return request(`/resumes${qs ? `?${qs}` : ''}`);
  },
  get(resumeId, includeText = false) {
    return request(`/resumes/${resumeId}${includeText ? '?include_text=true' : ''}`);
  },
  remove(resumeId) {
    return request(`/resumes/${resumeId}`, { method: 'DELETE' });
  },
  taxonomy() {
    return request('/resumes/skills/taxonomy');
  },
};

// ---------------------------------------------------------------- Screening
export const screeningApi = {
  screenOne(jobId, resumeId) {
    return request(`/screening/${jobId}/${resumeId}`, { method: 'POST' });
  },
  runForJob(jobId, resumeIds = null) {
    const qs = resumeIds ? `?resume_ids=${encodeURIComponent(resumeIds.join(','))}` : '';
    return request(`/screening/job/${jobId}/run${qs}`, { method: 'POST' });
  },
  results(jobId, params = {}) {
    const qs = new URLSearchParams(params).toString();
    return request(`/screening/job/${jobId}${qs ? `?${qs}` : ''}`);
  },
  ranking(jobId) {
    return request(`/screening/job/${jobId}/ranking`);
  },
};

// ---------------------------------------------------------------- Candidates
export const candidatesApi = {
  list(params = {}) {
    const qs = new URLSearchParams(params).toString();
    return request(`/candidates${qs ? `?${qs}` : ''}`);
  },
  get(candidateId) {
    return request(`/candidates/${candidateId}`);
  },
  updateStatus(candidateId, status) {
    return request(`/candidates/${candidateId}/status`, { method: 'PUT', body: { status } });
  },
  remove(candidateId) {
    return request(`/candidates/${candidateId}`, { method: 'DELETE' });
  },
};

// ---------------------------------------------------------------- Interviews
export const interviewsApi = {
  generate(candidateId) {
    return request('/interviews/generate', { method: 'POST', body: { candidate_id: candidateId } });
  },
  forCandidate(candidateId) {
    return request(`/interviews/candidate/${candidateId}`);
  },
  get(recId) {
    return request(`/interviews/${recId}`);
  },
};

// ---------------------------------------------------------------- Dashboard
export const dashboardApi = {
  stats() {
    return request('/dashboard/stats');
  },
};

export const api = {
  authApi,
  jobsApi,
  resumesApi,
  screeningApi,
  candidatesApi,
  interviewsApi,
  dashboardApi,
};

export default api;
