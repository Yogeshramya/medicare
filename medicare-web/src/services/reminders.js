// Background Reminder Polling Engine (runs independently of active route)
import { api } from "./api.js";
import { buildReminderMessage, getVoiceCapabilities, playReminderChime, speakReminder } from "./voice.js";
import { getLang } from "./i18n.js";

const POLL_MS = 10000; // 10 seconds per specification
let timerId = null;
let isPolling = false;
let mutedUntilDismiss = false;
let lastCheckedAt = null;
const activeQueue = [];
const handledTriggerKeys = new Set();

let listeners = new Set();

export function subscribeReminders(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function notifyListeners() {
  for (const fn of listeners) {
    try {
      fn({
        currentPopup: activeQueue[0] || null,
        queueCount: activeQueue.length,
        lastCheckedAt,
        muted: mutedUntilDismiss,
      });
    } catch (_) {}
  }
}

export function getReminderEngineState() {
  return {
    running: timerId !== null,
    pollIntervalSeconds: POLL_MS / 1000,
    lastCheckedAt,
    queueCount: activeQueue.length,
    currentPopup: activeQueue[0] || null,
    muted: mutedUntilDismiss,
  };
}

export function setRemindersMuted(muted) {
  mutedUntilDismiss = Boolean(muted);
  notifyListeners();
}

export function clearReminderQueue() {
  activeQueue.length = 0;
  handledTriggerKeys.clear();
  notifyListeners();
}

export function removeFromReminderQueue(logId) {
  const idx = activeQueue.findIndex((item) => item.id === logId);
  if (idx >= 0) {
    activeQueue.splice(idx, 1);
  }
  notifyListeners();
}

function triggerKeyForDose(dose) {
  // Unique per dose + snooze iteration so re-triggering after snooze pops up cleanly without duplicate spam
  return `${dose.id}:${dose.status}:${dose.snooze_count || 0}`;
}

function fireBrowserNotification(dose) {
  if (typeof Notification === "undefined" || Notification.permission !== "granted") return;
  try {
    new Notification(`MediCare Reminder – ${dose.medicine_name}`, {
      body: `${dose.patient_name || "Patient"} • ${dose.dosage} • ${dose.local_time} (${dose.instructions})`,
      tag: `medicare-${dose.id}-${dose.snooze_count || 0}`,
      requireInteraction: true,
    });
  } catch (_) {}
}

export async function pollDueRemindersNow(getState) {
  if (isPolling) return;
  const state = getState();
  if (!state.user || !state.token) return;

  isPolling = true;
  try {
    const dueList = await api.getDueReminders();
    lastCheckedAt = new Date();
    const settings = state.settings || {};
    const notificationsEnabled = settings.notification_enabled !== false;
    const lang = settings.language || getLang();
    const caps = getVoiceCapabilities();

    let added = false;
    for (const dose of dueList) {
      const key = triggerKeyForDose(dose);
      if (handledTriggerKeys.has(key)) continue;
      if (activeQueue.some((q) => q.id === dose.id)) continue;

      handledTriggerKeys.add(key);
      activeQueue.push(dose);
      added = true;

      if (!mutedUntilDismiss && notificationsEnabled) {
        fireBrowserNotification(dose);
        const msg = buildReminderMessage(dose, lang, caps.tamilAvailable);
        if (settings.voice_enabled) {
          speakReminder(msg, settings, lang);
        } else if (settings.sound_enabled) {
          playReminderChime(settings.volume ?? 80);
        }
      }
    }

    if (added) {
      notifyListeners();
    } else {
      // Still update lastCheckedAt listeners if needed
      notifyListeners();
    }
  } catch (_) {
    // Gracefully survive temporary network/DB interruptions without crashing UI
  } finally {
    isPolling = false;
  }
}

export function startReminderEngine(getState) {
  stopReminderEngine();
  pollDueRemindersNow(getState);
  timerId = setInterval(() => pollDueRemindersNow(getState), POLL_MS);
}

export function stopReminderEngine() {
  if (timerId !== null) {
    clearInterval(timerId);
    timerId = null;
  }
}
