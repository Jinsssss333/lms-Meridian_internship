import { apiClient } from './client';

export const messagesApi = {
  sendEmail: async (formData: FormData) => {
    const response = await apiClient.post('/messages/email', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  sendWhatsApp: async (formData: FormData) => {
    const response = await apiClient.post('/messages/whatsapp', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },
};
