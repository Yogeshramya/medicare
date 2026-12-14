// Main MediCare Web Application Orchestrator
import { openMedicineModal } from "./components/medicine_form.js";
import { renderReminderPopup, renderShell, showConfirmDialog, showToast } from "./components/layout.js";
import { renderAuthPage } from "./pages/auth.js";
import { bindDashboardEvents, formatCountdown, renderDashboardView } from "./pages/dashboard.js";
import { bindHealthRecordsEvents, renderHealthRecordsView } from "./pages/health_records.js";
import { bindHistoryEvents, renderHistoryView } from "./pages/history.js";
import { bindMedicinesEvents, renderMedicinesView } from "./pages/medicines.js";
import { bindPatientsEvents, renderPatientsView } from "./pages/patients.js";
import { bindRemindersEvents, renderRemindersView } from "./pages/reminders.js";
import { bindReportsEvents, renderReportsView } from "./pages/reports.js";
import { bindScheduleEvents, renderScheduleView } from "./pages/schedule.js";
import { bindSettingsEvents, renderSettingsView } from "./pages/settings.js";
import { bindStockEvents, renderStockView } from "./pages/stock.js";
import { api, getStoredPatientId, getToken, setStoredPatientId, setToken, triggerBlobDownload } from "./services/api.js";
import { getLang, loadLocales, setLang } from "./services/i18n.js";
import {
  clearReminderQueue,
  getReminderEngineState,
  pollDueRemindersNow,
  removeFromReminderQueue,
  setRemindersMuted,
  startReminderEngine,
  stopReminderEngine,
  subscribeReminders,
} from "./services/reminders.js";
import { getVoiceCapabilities, speakReminder } from "./services/voice.js";

function isoTodayOffset(days = 0) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

const state = {
  token: getToken(),
  user: null,
  authMode: "login",
  route: "dashboard",
  theme: localStorage.getItem("medicare_theme") || "Light",
  sidebarCollapsed: false,
  mobileNavOpen: false,
  loading: false,
  patients: [],
  activePatientId: getStoredPatientId(),
  settings: null,
  dashboard: null,
  countdownSeconds: null,
  medicines: [],
  medFilter: { search: "", includeArchived: false },
  todaySchedule: [],
  reminders: [],
  dueCount: 0,
  historyData: null,
  historyFilters: {
    preset: "7d",
    start_date: isoTodayOffset(-6),
    end_date: isoTodayOffset(0),
    status: "All",
    search: "",
    sort_order: "desc",
    page: 1,
    page_size: 20,
  },
  stockItems: [],
  stockTransactions: [],
  healthRecords: [],
  healthFilterType: "Blood Pressure",
  reportData: null,
  reportRange: {
    preset: "weekly",
    start_date: isoTodayOffset(-6),
    end_date: isoTodayOffset(0),
  },
};

function applyTheme(theme) {
  state.theme = theme === "Dark" ? "Dark" : "Light";
  localStorage.setItem("medicare_theme", state.theme);
  document.documentElement.setAttribute("data-theme", state.theme.toLowerCase());
}

let clockTimer = null;
function ensureClockTicker() {
  if (clockTimer) clearInterval(clockTimer);
  clockTimer = setInterval(() => {
    const clockEl = document.getElementById("live-clock-val");
    if (clockEl) {
      const tz = state.dashboard?.timezone || "Asia/Kolkata";
      try {
        clockEl.textContent = new Date().toLocaleString(undefined, { timeZone: tz });
      } catch (_) {
        clockEl.textContent = new Date().toLocaleString();
      }
    }
    if (state.countdownSeconds !== null && state.countdownSeconds > 0) {
      state.countdownSeconds -= 1;
      const cdEl = document.getElementById("next-countdown-val");
      if (cdEl) cdEl.textContent = formatCountdown(state.countdownSeconds);
    }
  }, 1000);
}

async function fetchRouteData() {
  if (!state.user) return;
  const pid = state.activePatientId || undefined;
  state.loading = true;
  renderApp();

  try {
    switch (state.route) {
      case "dashboard":
        state.dashboard = await api.getDashboard(pid);
        state.countdownSeconds = state.dashboard?.countdown_seconds ?? null;
        break;
      case "medicines":
        state.medicines = await api.getMedicines({
          patient_id: pid,
          include_archived: state.medFilter.includeArchived,
          search: state.medFilter.search,
        });
        break;
      case "schedule":
        state.todaySchedule = await api.getTodaySchedule(pid);
        break;
      case "reminders":
        state.reminders = await api.getReminders(pid);
        break;
      case "history":
        state.historyData = await api.getHistory({ ...state.historyFilters, patient_id: pid });
        break;
      case "stock": {
        const [items, txs] = await Promise.all([api.getStock(pid), api.getStockTransactions(pid)]);
        state.stockItems = items;
        state.stockTransactions = txs;
        break;
      }
      case "health_records":
        state.healthRecords = await api.getHealthRecords(pid, state.healthFilterType);
        break;
      case "reports":
        state.reportData = await api.getReport(state.reportRange.start_date, state.reportRange.end_date, pid);
        break;
      case "patients":
        state.patients = await api.getPatients();
        break;
      case "settings":
        state.settings = await api.getSettings();
        break;
    }
  } catch (err) {
    if (err.status === 401) {
      logoutUser();
      return;
    }
    showToast(err.message, "danger");
  } finally {
    state.loading = false;
    renderApp();
  }
}

async function handleDoseAction(actionFn, logId, successFallback) {
  try {
    const res = await actionFn();
    removeFromReminderQueue(logId);
    showToast(res?.message || successFallback, res?.low_stock_alert ? "warning" : "success");
    await fetchRouteData();
  } catch (err) {
    showToast(err.message, "danger");
  }
}

function triggerTestVoice(customSettings = null) {
  const s = customSettings || state.settings || {};
  const lang = s.language || getLang();
  const caps = getVoiceCapabilities();
  const sampleMsg =
    lang === "ta" && caps.tamilAvailable
      ? "வணக்கம். இது மெடிகேர் மருந்து நினைவூட்டல் குரல் சோதனை."
      : "Hello. This is a MediCare medication voice reminder test.";
  const result = speakReminder(sampleMsg, { ...s, voice_enabled: true }, lang);
  if (lang === "ta" && !caps.tamilAvailable) {
    showToast("Tamil TTS voice is not installed on this device; played English/sound fallback.", "warning");
  } else if (!result.spoke) {
    showToast("Speech engine unavailable; played reminder chime fallback.", "warning");
  } else {
    showToast(`Playing test voice (${result.voiceName})`, "info");
  }
}

function logoutUser() {
  stopReminderEngine();
  clearReminderQueue();
  setToken(null);
  state.token = null;
  state.user = null;
  state.patients = [];
  state.dashboard = null;
  renderReminderPopup(null, {});
  renderApp();
}

function renderPopupFromEngine(snapshot) {
  state.dueCount = snapshot?.queueCount || 0;
  renderReminderPopup(snapshot?.currentPopup || null, {
    onTake: (id) => handleDoseAction(() => api.takeDose(id), id, "Dose marked as taken."),
    onSnooze: (id, mins) => handleDoseAction(() => api.snoozeDose(id, mins), id, `Snoozed for ${mins} minutes.`),
    onSkip: (id) => handleDoseAction(() => api.skipDose(id), id, "Dose marked as skipped."),
    onDismiss: async (id) => {
      try {
        await api.dismissReminder(id);
      } catch (_) {}
      removeFromReminderQueue(id);
    },
  });
}

function renderApp() {
  if (!state.user) {
    renderAuthPage(state.authMode, {
      onSwitchMode: (mode) => {
        state.authMode = mode;
        renderApp();
      },
      onToggleLang: () => {
        setLang(getLang() === "en" ? "ta" : "en");
        renderApp();
      },
      onAuthSuccess: async (authRes) => {
        setToken(authRes.access_token);
        state.token = authRes.access_token;
        state.user = authRes.user;
        if (authRes.default_patient_id && !state.activePatientId) {
          state.activePatientId = authRes.default_patient_id;
          setStoredPatientId(authRes.default_patient_id);
        }
        await bootstrapSession();
      },
    });
    return;
  }

  let viewHtml = "";
  switch (state.route) {
    case "dashboard":
      viewHtml = renderDashboardView(state.dashboard, { countdownSeconds: state.countdownSeconds });
      break;
    case "medicines":
      viewHtml = renderMedicinesView({
        medicines: state.medicines,
        patients: state.patients,
        search: state.medFilter.search,
        includeArchived: state.medFilter.includeArchived,
      });
      break;
    case "schedule":
      viewHtml = renderScheduleView(state.todaySchedule);
      break;
    case "reminders":
      viewHtml = renderRemindersView(state.reminders, state.settings || {});
      break;
    case "history":
      viewHtml = renderHistoryView({ historyData: state.historyData, filters: state.historyFilters, patients: state.patients });
      break;
    case "stock":
      viewHtml = renderStockView({ items: state.stockItems, transactions: state.stockTransactions });
      break;
    case "health_records":
      viewHtml = renderHealthRecordsView({
        records: state.healthRecords,
        patients: state.patients,
        activePatientId: state.activePatientId,
        filterType: state.healthFilterType,
      });
      break;
    case "reports":
      viewHtml = renderReportsView({ report: state.reportData, range: state.reportRange });
      break;
    case "patients":
      viewHtml = renderPatientsView({ patients: state.patients, activePatientId: state.activePatientId });
      break;
    case "settings":
      viewHtml = renderSettingsView(state.settings || {});
      break;
  }

  renderShell(state, viewHtml, {
    onToggleCollapse: () => {
      state.sidebarCollapsed = !state.sidebarCollapsed;
      renderApp();
    },
    onToggleMobileNav: () => {
      state.mobileNavOpen = !state.mobileNavOpen;
      renderApp();
    },
    onCloseMobileNav: () => {
      state.mobileNavOpen = false;
      renderApp();
    },
    onNavigate: (route) => {
      state.route = route;
      state.mobileNavOpen = false;
      fetchRouteData();
    },
    onSelectPatient: (pid) => {
      state.activePatientId = pid;
      setStoredPatientId(pid);
      fetchRouteData();
    },
    onToggleLang: async () => {
      const nextLang = getLang() === "en" ? "ta" : "en";
      setLang(nextLang);
      if (state.settings) state.settings.language = nextLang;
      try {
        await api.updateSettings({ language: nextLang });
      } catch (_) {}
      renderApp();
    },
    onToggleTheme: async () => {
      const nextTheme = state.theme === "Dark" ? "Light" : "Dark";
      applyTheme(nextTheme);
      if (state.settings) state.settings.theme = nextTheme;
      try {
        await api.updateSettings({ theme: nextTheme });
      } catch (_) {}
      renderApp();
    },
    onLogout: () =>
      showConfirmDialog({
        title: "Logout from MediCare",
        message: "Are you sure you want to sign out? Browser reminders will pause until you sign back in.",
        confirmText: "Logout",
        onConfirm: () => logoutUser(),
      }),
  });

  bindCurrentPageEvents();
}

function openAddMedicineDialog() {
  openMedicineModal({
    patients: state.patients,
    activePatientId: state.activePatientId,
    onSubmit: async (payload) => {
      await api.createMedicine(payload);
      showToast("Medicine schedule added.", "success");
      await fetchRouteData();
    },
  });
}

function bindCurrentPageEvents() {
  switch (state.route) {
    case "dashboard":
      bindDashboardEvents({
        onAddMedicine: openAddMedicineDialog,
        onTakeDose: (id) =>
          showConfirmDialog({
            title: "Confirm Dose Taken",
            message: "Record this scheduled dose as taken and deduct stock?",
            confirmText: "Mark as Taken",
            onConfirm: () => handleDoseAction(() => api.takeDose(id), id, "Dose marked as taken."),
          }),
        onSnoozeDose: (id, mins) => handleDoseAction(() => api.snoozeDose(id, mins), id, `Snoozed for ${mins} min.`),
        onSkipDose: (id) => handleDoseAction(() => api.skipDose(id), id, "Dose marked as skipped."),
      });
      break;

    case "medicines":
      bindMedicinesEvents(state.medicines, {
        onAdd: openAddMedicineDialog,
        onEdit: (med) =>
          openMedicineModal({
            patients: state.patients,
            activePatientId: state.activePatientId,
            existing: med,
            onSubmit: async (payload) => {
              await api.updateMedicine(med.id, payload);
              showToast("Medicine schedule updated (historical logs preserved).", "success");
              await fetchRouteData();
            },
          }),
        onArchive: (id, name) =>
          showConfirmDialog({
            title: `Archive ${name}?`,
            message: "Future upcoming doses will be cancelled, while your historical medication logs remain preserved.",
            confirmText: "Archive",
            danger: true,
            onConfirm: async () => {
              await api.archiveMedicine(id);
              showToast("Medicine archived.", "info");
              await fetchRouteData();
            },
          }),
        onFilterChange: (patch) => {
          state.medFilter = { ...state.medFilter, ...patch };
          fetchRouteData();
        },
      });
      break;

    case "schedule":
      bindScheduleEvents({
        onRefresh: fetchRouteData,
        onTakeDose: (id) => handleDoseAction(() => api.takeDose(id), id, "Dose marked as taken."),
        onSnoozeDose: (id, mins) => handleDoseAction(() => api.snoozeDose(id, mins), id, `Snoozed for ${mins} min.`),
        onSkipDose: (id) => handleDoseAction(() => api.skipDose(id), id, "Dose marked as skipped."),
      });
      break;

    case "reminders":
      bindRemindersEvents({
        onTestVoice: () => triggerTestVoice(),
        onToggleMute: () => {
          const eng = getReminderEngineState();
          setRemindersMuted(!eng.muted);
          showToast(!eng.muted ? "Reminder alerts muted." : "Reminder alerts unmuted.", "info");
          renderApp();
        },
        onCheckNow: async () => {
          await pollDueRemindersNow(() => state);
          await fetchRouteData();
        },
        onRequestNotificationPermission: async () => {
          if (typeof Notification !== "undefined") {
            await Notification.requestPermission();
            renderApp();
          }
        },
        onTakeDose: (id) => handleDoseAction(() => api.takeDose(id), id, "Dose marked as taken."),
        onSnoozeDose: (id, mins) => handleDoseAction(() => api.snoozeDose(id, mins), id, `Snoozed for ${mins} min.`),
        onSkipDose: (id) => handleDoseAction(() => api.skipDose(id), id, "Dose marked as skipped."),
      });
      break;

    case "history":
      bindHistoryEvents(state.historyFilters, {
        onPreset: (preset) => {
          const today = isoTodayOffset(0);
          if (preset === "today") {
            state.historyFilters = { ...state.historyFilters, preset, start_date: today, end_date: today, page: 1 };
          } else if (preset === "yesterday") {
            const y = isoTodayOffset(-1);
            state.historyFilters = { ...state.historyFilters, preset, start_date: y, end_date: y, page: 1 };
          } else if (preset === "7d") {
            state.historyFilters = { ...state.historyFilters, preset, start_date: isoTodayOffset(-6), end_date: today, page: 1 };
          } else if (preset === "30d") {
            state.historyFilters = { ...state.historyFilters, preset, start_date: isoTodayOffset(-29), end_date: today, page: 1 };
          } else {
            state.historyFilters = { ...state.historyFilters, preset };
            renderApp();
            return;
          }
          fetchRouteData();
        },
        onFilter: (patch) => {
          state.historyFilters = { ...state.historyFilters, ...patch };
          fetchRouteData();
        },
      });
      break;

    case "stock":
      bindStockEvents({
        onRefill: async (medId, qty, notes) => {
          await api.refillStock(medId, qty, notes);
          showToast("Stock refill added.", "success");
          await fetchRouteData();
        },
        onAdjust: async (medId, newStock, reason) => {
          await api.adjustStock(medId, newStock, reason);
          showToast("Stock adjusted.", "success");
          await fetchRouteData();
        },
      });
      break;

    case "health_records":
      bindHealthRecordsEvents({
        onFilterChange: (rt) => {
          state.healthFilterType = rt;
          fetchRouteData();
        },
        onCreate: async (payload) => {
          await api.createHealthRecord(payload);
          showToast("Health record saved.", "success");
          await fetchRouteData();
        },
        onDelete: async (id) => {
          await api.deleteHealthRecord(id);
          showToast("Health record deleted.", "info");
          await fetchRouteData();
        },
        onExportCsv: async () => {
          const blob = await api.exportHealthCsv(state.activePatientId || undefined);
          triggerBlobDownload(blob, "medicare_health_records.csv");
        },
      });
      break;

    case "reports":
      bindReportsEvents({
        onPreset: (preset) => {
          const today = isoTodayOffset(0);
          if (preset === "daily") {
            state.reportRange = { preset, start_date: today, end_date: today };
          } else if (preset === "weekly") {
            state.reportRange = { preset, start_date: isoTodayOffset(-6), end_date: today };
          } else if (preset === "monthly") {
            state.reportRange = { preset, start_date: isoTodayOffset(-29), end_date: today };
          } else {
            state.reportRange = { ...state.reportRange, preset };
            renderApp();
            return;
          }
          fetchRouteData();
        },
        onRangeChange: (start_date, end_date) => {
          state.reportRange = { preset: "custom", start_date, end_date };
          fetchRouteData();
        },
        onExport: async (fmt) => {
          try {
            const blob = await api.exportReport(
              fmt,
              state.reportRange.start_date,
              state.reportRange.end_date,
              state.activePatientId || undefined
            );
            triggerBlobDownload(blob, `medicare_report_${state.reportRange.start_date}_to_${state.reportRange.end_date}.${fmt}`);
          } catch (err) {
            showToast(err.message, "danger");
          }
        },
      });
      break;

    case "patients":
      bindPatientsEvents(state.patients, {
        onSwitch: (pid) => {
          state.activePatientId = pid;
          setStoredPatientId(pid);
          showToast("Switched active patient profile.", "info");
          renderApp();
        },
        onCreate: async (payload) => {
          const created = await api.createPatient(payload);
          showToast("Patient profile created.", "success");
          state.activePatientId = created.id;
          setStoredPatientId(created.id);
          await fetchRouteData();
        },
        onUpdate: async (id, payload) => {
          await api.updatePatient(id, payload);
          showToast("Patient profile updated.", "success");
          await fetchRouteData();
        },
        onDelete: async (id) => {
          await api.deletePatient(id);
          if (state.activePatientId === id) {
            state.activePatientId = "";
            setStoredPatientId("");
          }
          showToast("Patient profile deleted.", "info");
          await fetchRouteData();
        },
      });
      break;

    case "settings":
      bindSettingsEvents({
        onTestVoice: (custom) => triggerTestVoice(custom),
        onSaveSettings: async (payload) => {
          const updated = await api.updateSettings(payload);
          state.settings = updated;
          applyTheme(updated.theme);
          setLang(updated.language);
          showToast("Settings saved.", "success");
          renderApp();
        },
        onChangePassword: async (payload) => {
          await api.changePassword(payload);
          showToast("Password changed successfully.", "success");
        },
        onExportPersonalData: async () => {
          const blob = await api.exportPersonalData();
          triggerBlobDownload(blob, "medicare_personal_data.json");
        },
        onDeleteAccount: async (payload) => {
          await api.deleteAccount(payload);
          showToast("Account deleted permanently.", "info");
          logoutUser();
        },
      });
      break;
  }
}

async function bootstrapSession() {
  if (!state.token) {
    renderApp();
    return;
  }
  try {
    const [user, patients, settings] = await Promise.all([api.me(), api.getPatients(), api.getSettings()]);
    state.user = user;
    state.patients = patients;
    state.settings = settings;
    applyTheme(settings.theme);
    setLang(settings.language);
    if (state.activePatientId && !patients.some((p) => p.id === state.activePatientId)) {
      state.activePatientId = patients[0]?.id || "";
      setStoredPatientId(state.activePatientId);
    }
    startReminderEngine(() => state);
    await fetchRouteData();
  } catch (err) {
    if (err.status === 401) {
      logoutUser();
    } else {
      showToast(err.message || "Unable to connect to MediCare backend.", "danger");
      renderApp();
    }
  }
}

async function init() {
  applyTheme(state.theme);
  await loadLocales();
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    window.speechSynthesis.onvoiceschanged = () => {
      if (state.route === "settings" || state.route === "reminders") {
        renderApp();
      }
    };
  }
  subscribeReminders(renderPopupFromEngine);
  ensureClockTicker();
  await bootstrapSession();
}

init();
