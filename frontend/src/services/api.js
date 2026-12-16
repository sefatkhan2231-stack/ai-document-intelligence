import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000",
  timeout: 30000,
});

export const getDocuments = async () => {
  const response = await api.get("/api/v1/documents/");
  return response.data;
};

export const searchDocuments = async (params) => {
  const response = await api.get("/api/v1/search/", {
    params,
  });

  return response.data;
};

export const semanticSearchDocuments = async (query, limit = 10) => {
  const response = await api.get("/api/v1/search/semantic", {
    params: {
      q: query,
      limit,
    },
  });

  return response.data;
};

export const uploadDocuments = async (files, onProgress) => {
  const formData = new FormData();

  files.forEach((file) => {
    formData.append("files", file);
  });

  const response = await api.post("/api/v1/documents/upload", formData, {
    timeout: 0,
    onUploadProgress: (event) => {
      if (event.total && onProgress) {
        const percentage = Math.round((event.loaded * 100) / event.total);

        onProgress(percentage);
      }
    },
  });

  return response.data;
};

export const reprocessDocument = async (documentId) => {
  const response = await api.post(`/api/v1/documents/${documentId}/reprocess`);

  return response.data;
};

export const getInvoiceResult = async (documentId) => {
  const response = await api.get(`/api/v1/invoices/${documentId}/result`);

  return response.data;
};

export const correctInvoice = async (documentId, corrections) => {
  const response = await api.patch(
    `/api/v1/invoices/${documentId}/corrections`,
    corrections,
  );

  return response.data;
};

export const getProcessingHistory = async (documentId) => {
  const response = await api.get(`/api/v1/documents/${documentId}/history`);

  return response.data;
};

export const compareInvoices = async (documentIdA, documentIdB) => {
  const response = await api.post("/api/v1/invoices/compare", {
    document_id_a: documentIdA,
    document_id_b: documentIdB,
  });

  return response.data;
};

export default api;
