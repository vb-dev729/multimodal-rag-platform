import api from "./api";

export const chatService = {
  async listConversations() {
    const { data } = await api.get("/conversations");
    return data;
  },

  async getConversationMessages(conversationId) {
    const { data } = await api.get(`/conversations/${conversationId}/messages`);
    return data;
  },

  async deleteConversation(conversationId) {
    const { data } = await api.delete(`/conversations/${conversationId}`);
    return data;
  },

  async sendMessage({
    query,
    top_k = 3,
    candidate_k = 20,
    image_top_k = 3,
    document_id = null,
    conversation_id = null
  }) {
    const payload = {
      query,
      top_k,
      candidate_k,
      image_top_k,
      document_id: document_id || null,
      conversation_id: conversation_id || null
    };

    const { data } = await api.post("/ask", payload, {
      timeout: 180000
    });

    return data;
  },

  async askQuestion(params) {
    return chatService.sendMessage(params);
  },

  async fetchImageObjectUrl(imagePath) {
    const response = await api.get(imagePath, {
      responseType: "blob"
    });
    return URL.createObjectURL(response.data);
  }
};
