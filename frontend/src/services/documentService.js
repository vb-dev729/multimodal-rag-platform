import api from "./api";

export const documentService = {
  async getDocuments() {
    const { data } = await api.get("/documents");
    return data;
  },

  async getDocument(documentId) {
    const { data } = await api.get(`/documents/${documentId}`);
    return data;
  },

  async uploadDocument(file, onUploadProgress) {
    const formData = new FormData();
    formData.append("file", file);

    const { data } = await api.post("/documents/embed", formData, {
      headers: {
        "Content-Type": "multipart/form-data"
      },
      timeout: 300000,
      onUploadProgress: (progressEvent) => {
        if (!onUploadProgress || !progressEvent.total) return;
        const percent = Math.round(
          (progressEvent.loaded * 100) / progressEvent.total
        );
        onUploadProgress(percent);
      }
    });

    return data;
  },

  async deleteDocument(documentId) {
    const { data } = await api.delete(`/documents/${documentId}`);
    return data;
  }
};
