import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api",
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("documind_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      localStorage.removeItem("documind_token");
      localStorage.removeItem("documind_user");
      if (!window.location.pathname.startsWith("/login")) {
        window.location.href = "/login";
      }
    }
    return Promise.reject(error);
  }
);

export function apiError(error) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg || JSON.stringify(d)).join("; ");
  return error?.message || "Unexpected error";
}

export const authApi = {
  register: (payload) => api.post("/auth/register", payload).then((r) => r.data),
  login: (payload) => api.post("/auth/login", payload).then((r) => r.data),
  me: () => api.get("/auth/me").then((r) => r.data),
  logout: () => api.post("/auth/logout").then((r) => r.data),
};

export const orgApi = {
  current: () => api.get("/organizations/current").then((r) => r.data),
  members: () => api.get("/organizations/members").then((r) => r.data),
  addMember: (payload) => api.post("/organizations/members", payload).then((r) => r.data),
  updateMember: (id, payload) =>
    api.patch(`/organizations/members/${id}`, payload).then((r) => r.data),
};

export const documentsApi = {
  list: (params) => api.get("/documents", { params }).then((r) => r.data),
  stats: () => api.get("/documents/stats").then((r) => r.data),
  get: (id) => api.get(`/documents/${id}`).then((r) => r.data),
  remove: (id) => api.delete(`/documents/${id}`).then((r) => r.data),
  upload: (file, onProgress) => {
    const form = new FormData();
    form.append("file", file);
    return api
      .post("/documents/upload", form, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: onProgress,
      })
      .then((r) => r.data);
  },
  permissions: (id) => api.get(`/documents/${id}/permissions`).then((r) => r.data),
  setPermissions: (id, permissions) =>
    api.put(`/documents/${id}/permissions`, { permissions }).then((r) => r.data),
  chunks: (id, params) => api.get(`/documents/${id}/chunks`, { params }).then((r) => r.data),
};

export const chatApi = {
  ask: (payload) => api.post("/chat/ask", payload).then((r) => r.data),
  conversations: (params) => api.get("/chat/conversations", { params }).then((r) => r.data),
  conversation: (id) => api.get(`/chat/conversations/${id}`).then((r) => r.data),
  remove: (id) => api.delete(`/chat/conversations/${id}`).then((r) => r.data),
};

export const auditApi = {
  list: (params) => api.get("/audit-logs", { params }).then((r) => r.data),
};

export const metaApi = {
  config: () => api.get("/config").then((r) => r.data),
};

export default api;
