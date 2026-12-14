// Authenticated API client for MediCare FastAPI backend
const TOKEN_KEY = "medicare_access_token";
const REMEMBER_EMAIL_KEY = "medicare_remembered_email";
const ACTIVE_PATIENT_KEY = "medicare_active_patient_id";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export function getRememberedEmail() {
  return localStorage.getItem(REMEMBER_EMAIL_KEY) || "";
}

export function setRememberedEmail(email) {
  if (email) {
    localStorage.setItem(REMEMBER_EMAIL_KEY, email);
  } else {
    localStorage.removeItem(REMEMBER_EMAIL_KEY);
  }
}

export function getStoredPatientId() {
  return localStorage.getItem(ACTIVE_PATIENT_KEY) || "";
}

export function setStoredPatientId(patientId) {
  if (patientId) {
    localStorage.setItem(ACTIVE_PATIENT_KEY, patientId);
  } else {
    localStorage.removeItem(ACTIVE_PATIENT_KEY);
  }
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = {
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  let resp;
  try {
    resp = await fetch(path, {
      ...options,
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
  } catch (err) {
    throw new ApiError("Cannot reach MediCare server. Please verify the backend is running.", 0);
  }

  if (options.expectBlob) {
    if (!resp.ok) {
      let detail = `Request failed (${resp.status})`;
      try {
        const j = await resp.json();
        detail = j.detail || detail;
      } catch (_) {}
      throw new ApiError(detail, resp.status);
    }
    return await resp.blob();
  }

  let data = null;
  const contentType = resp.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await resp.json();
  }

  if (!resp.ok) {
    let message = `Request failed (${resp.status})`;
    if (data?.detail) {
      if (Array.isArray(data.detail)) {
        message = data.detail.map((e) => e.msg || JSON.stringify(e)).join("; ");
      } else {
        message = String(data.detail);
      }
    }
    throw new ApiError(message, resp.status);
  }

  return data;
}

export const api = {
  health: () => request("/health"),
  register: (body) => request("/api/v1/auth/register", { method: "POST", body }),
  login: (body) => request("/api/v1/auth/login", { method: "POST", body }),
  me: () => request("/api/v1/auth/me"),
  changePassword: (body) => request("/api/v1/auth/change-password", { method: "POST", body }),
  deleteAccount: (body) => request("/api/v1/auth/delete-account", { method: "POST", body }),

  getPatients: () => request("/api/v1/patients"),
  createPatient: (body) => request("/api/v1/patients", { method: "POST", body }),
  updatePatient: (id, body) => request(`/api/v1/patients/${id}`, { method: "PUT", body }),
  deletePatient: (id) => request(`/api/v1/patients/${id}`, { method: "DELETE" }),

  getMedicines: (params = {}) => {
    const q = new URLSearchParams();
    if (params.patient_id) q.set("patient_id", params.patient_id);
    if (params.include_archived) q.set("include_archived", "true");
    if (params.search) q.set("search", params.search);
    return request(`/api/v1/medicines?${q.toString()}`);
  },
  createMedicine: (body) => request("/api/v1/medicines", { method: "POST", body }),
  updateMedicine: (id, body) => request(`/api/v1/medicines/${id}`, { method: "PUT", body }),
  archiveMedicine: (id) => request(`/api/v1/medicines/${id}/archive`, { method: "POST" }),

  getDashboard: (patientId) => {
    const q = patientId ? `?patient_id=${encodeURIComponent(patientId)}` : "";
    return request(`/api/v1/dashboard${q}`);
  },

  getTodaySchedule: (patientId) => {
    const q = patientId ? `?patient_id=${encodeURIComponent(patientId)}` : "";
    return request(`/api/v1/schedule/today${q}`);
  },
  getReminders: (patientId) => {
    const q = patientId ? `?patient_id=${encodeURIComponent(patientId)}` : "";
    return request(`/api/v1/schedule/reminders${q}`);
  },
  getDueReminders: (patientId) => {
    const q = patientId ? `?patient_id=${encodeURIComponent(patientId)}` : "";
    return request(`/api/v1/schedule/due${q}`);
  },
  getHistory: (params = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") q.set(k, String(v));
    });
    return request(`/api/v1/schedule/history?${q.toString()}`);
  },
  takeDose: (logId, notes = "") => request(`/api/v1/schedule/${logId}/take`, { method: "POST", body: { notes } }),
  snoozeDose: (logId, snooze_minutes = 5) =>
    request(`/api/v1/schedule/${logId}/snooze`, { method: "POST", body: { snooze_minutes } }),
  skipDose: (logId, notes = "") => request(`/api/v1/schedule/${logId}/skip`, { method: "POST", body: { notes } }),
  dismissReminder: (logId) => request(`/api/v1/schedule/${logId}/dismiss`, { method: "POST" }),

  getStock: (patientId, lowOnly = false) => {
    const q = new URLSearchParams();
    if (patientId) q.set("patient_id", patientId);
    if (lowOnly) q.set("low_stock_only", "true");
    return request(`/api/v1/stock?${q.toString()}`);
  },
  getStockTransactions: (patientId, medicineId) => {
    const q = new URLSearchParams();
    if (patientId) q.set("patient_id", patientId);
    if (medicineId) q.set("medicine_id", medicineId);
    return request(`/api/v1/stock/transactions?${q.toString()}`);
  },
  refillStock: (medId, quantity, notes = "Refill added") =>
    request(`/api/v1/stock/${medId}/refill`, { method: "POST", body: { quantity, notes } }),
  adjustStock: (medId, new_stock, reason = "Manual stock adjustment") =>
    request(`/api/v1/stock/${medId}/adjust`, { method: "POST", body: { new_stock, reason } }),

  getHealthRecords: (patientId, recordType) => {
    const q = new URLSearchParams();
    if (patientId) q.set("patient_id", patientId);
    if (recordType && recordType !== "All") q.set("record_type", recordType);
    return request(`/api/v1/health-records?${q.toString()}`);
  },
  createHealthRecord: (body) => request("/api/v1/health-records", { method: "POST", body }),
  deleteHealthRecord: (id) => request(`/api/v1/health-records/${id}`, { method: "DELETE" }),
  exportHealthCsv: (patientId) => {
    const q = patientId ? `?patient_id=${encodeURIComponent(patientId)}` : "";
    return request(`/api/v1/health-records/export/csv${q}`, { expectBlob: true });
  },

  getReport: (start_date, end_date, patient_id) => {
    const q = new URLSearchParams({ start_date, end_date });
    if (patient_id) q.set("patient_id", patient_id);
    return request(`/api/v1/reports?${q.toString()}`);
  },
  exportReport: (fmt, start_date, end_date, patient_id) => {
    const q = new URLSearchParams({ start_date, end_date });
    if (patient_id) q.set("patient_id", patient_id);
    return request(`/api/v1/reports/export/${fmt}?${q.toString()}`, { expectBlob: true });
  },

  getSettings: () => request("/api/v1/settings"),
  updateSettings: (body) => request("/api/v1/settings", { method: "PUT", body }),
  exportPersonalData: () => request("/api/v1/settings/export-personal-data", { expectBlob: true }),
};

export function triggerBlobDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
