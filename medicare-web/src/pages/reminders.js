// Active & Upcoming Reminders Page with Voice & Engine Controls
import { icons } from "../components/icons.js";
import { escapeHtml } from "../components/layout.js";
import { t } from "../services/i18n.js";
import { getReminderEngineState } from "../services/reminders.js";
import { getVoiceCapabilities } from "../services/voice.js";

export function renderRemindersView(reminders = [], settings = {}) {
  const engine = getReminderEngineState();
  const voiceCaps = getVoiceCapabilities();
  const notifPerm = typeof Notification !== "undefined" ? Notification.permission : "unsupported";

  const cards = reminders.length
    ? reminders
        .map(
          (r) => `
        <div class="timeline-item">
          <div style="flex:1;min-width:220px">
            <div style="display:flex;align-items:center;gap:10px;margin-bottom:4px">
              <span class="badge badge-${escapeHtml(r.status)}">${escapeHtml(t(`status.${r.status}`, r.status))}</span>
              <strong>${escapeHtml(r.local_date)} ${escapeHtml(r.local_time)}</strong>
              ${r.snooze_count ? `<span style="font-size:0.82rem;color:var(--text-muted)">Snoozed ${r.snooze_count}x</span>` : ""}
            </div>
            <div style="font-size:1.1rem;font-weight:700">${escapeHtml(r.medicine_name)} — ${escapeHtml(r.dosage)}</div>
            <div style="font-size:0.9rem;color:var(--text-muted)">${escapeHtml(r.patient_name)} • ${escapeHtml(r.instructions)}</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn btn-success btn-sm rem-take-btn" data-id="${escapeHtml(r.id)}">${icons.check} ${escapeHtml(t("actions.mark_taken"))}</button>
            <button class="btn btn-secondary btn-sm rem-snz-btn" data-id="${escapeHtml(r.id)}" data-mins="5">${escapeHtml(t("actions.snooze_5"))}</button>
            <button class="btn btn-secondary btn-sm rem-snz-btn" data-id="${escapeHtml(r.id)}" data-mins="10">${escapeHtml(t("actions.snooze_10"))}</button>
            <button class="btn btn-outline btn-sm rem-skip-btn" data-id="${escapeHtml(r.id)}">${escapeHtml(t("actions.skip"))}</button>
          </div>
        </div>
      `
        )
        .join("")
    : `<div class="empty-state"><h3>No Pending Reminders in Next 24 Hours</h3><p>Active schedules will appear here automatically.</p></div>`;

  return `
    <div class="alert alert-info">
      ${icons.bell}
      <div>
        <strong>Reminder Engine Active</strong> (checking every ${engine.pollIntervalSeconds}s${engine.lastCheckedAt ? ` • last check ${engine.lastCheckedAt.toLocaleTimeString()}` : ""})
        <div style="font-size:0.88rem;margin-top:4px">${escapeHtml(t("safety.web_warning"))}</div>
      </div>
    </div>

    <div class="card" style="margin-bottom:18px">
      <div style="display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap">
        <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
          <button class="btn btn-secondary btn-sm" id="rem-test-voice-btn">${icons.volume} ${escapeHtml(t("actions.test_voice"))}</button>
          <button class="btn ${engine.muted ? "btn-warning" : "btn-outline"} btn-sm" id="rem-mute-btn">
            ${engine.muted ? "Unmute Alerts" : "Mute Alerts"}
          </button>
          ${
            notifPerm === "default"
              ? `<button class="btn btn-primary btn-sm" id="rem-perm-btn">Enable Browser Notifications</button>`
              : `<span style="font-size:0.86rem;color:var(--text-muted)">Browser Notifications: <strong>${escapeHtml(notifPerm)}</strong></span>`
          }
        </div>
        <div style="font-size:0.86rem;color:var(--text-muted)">
          English Voice: <strong>${voiceCaps.englishAvailable ? "Available" : "Fallback"}</strong> •
          Tamil Voice: <strong>${voiceCaps.tamilAvailable ? "Available" : "Not installed (Sound/EN fallback)"}</strong>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">Due, Snoozed & Upcoming 24h Queue</h3>
        <button class="btn btn-outline btn-sm" id="rem-check-now-btn">Check Now</button>
      </div>
      ${cards}
    </div>
  `;
}

export function bindRemindersEvents(handlers) {
  document.getElementById("rem-test-voice-btn").onclick = handlers.onTestVoice;
  document.getElementById("rem-mute-btn").onclick = handlers.onToggleMute;
  document.getElementById("rem-check-now-btn").onclick = handlers.onCheckNow;
  const permBtn = document.getElementById("rem-perm-btn");
  if (permBtn) permBtn.onclick = handlers.onRequestNotificationPermission;

  document.querySelectorAll(".rem-take-btn").forEach((b) => (b.onclick = () => handlers.onTakeDose(b.dataset.id)));
  document.querySelectorAll(".rem-snz-btn").forEach((b) => (b.onclick = () => handlers.onSnoozeDose(b.dataset.id, Number(b.dataset.mins))));
  document.querySelectorAll(".rem-skip-btn").forEach((b) => (b.onclick = () => handlers.onSkipDose(b.dataset.id)));
}
