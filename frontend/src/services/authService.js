import api, { TOKEN_STORAGE_KEY } from "./api";

export const authService = {
  async login({ email, password }) {
    const { data } = await api.post("/auth/login", { email, password });
    if (data?.access_token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, data.access_token);
    }
    return data;
  },

  async signup({ email, password }) {
    const { data } = await api.post("/auth/signup", { email, password });
    if (data?.access_token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, data.access_token);
    }
    return data;
  },

  async getCurrentUser() {
    const { data } = await api.get("/auth/me");
    return data.user;
  },

  logout() {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  },

  getStoredToken() {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  }
};
