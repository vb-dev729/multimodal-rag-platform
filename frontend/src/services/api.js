import axios from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

export const TOKEN_STORAGE_KEY = "multimodal_rag_access_token";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    "Content-Type": "application/json"
  }
});

api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (!error.response) {
      error.friendlyMessage =
        "Network error. Please verify the backend server is running.";
      return Promise.reject(error);
    }

    const { status, data } = error.response;

    if (status === 401) {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      window.dispatchEvent(new CustomEvent("auth:unauthorized"));
      error.friendlyMessage =
        data?.detail || "Your session has expired. Please sign in again.";
    } else if (status === 403) {
      error.friendlyMessage =
        data?.detail || "You do not have permission to perform this action.";
    } else {
      error.friendlyMessage =
        data?.detail || "An unexpected error occurred. Please try again.";
    }

    return Promise.reject(error);
  }
);

export default api;
