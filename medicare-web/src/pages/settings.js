// Settings Page: Theme, EN/TA Language, Voice/Sound TTS, Grace/Snooze, Change Password, Export & Delete Account
import { icons } from "../components/icons.js";
import { escapeHtml, showToast } from "../components/layout.js";
import { t } from "../services/i18n.js";
import { getSelectedVoiceUri, getVoiceCapabilities, setSelectedVoiceUri } from "../services/voice.js";

const TIMEZONES = [
  "Asia/Kolkata",
  "Asia/Colombo",
  "Asia/Singapore",
  "Asia/Dubai",
  "Europe/London",
  "America/New_York",
  "America/Chicago",
  "America/Los_Angeles",
  "UTC",
];

export function renderSettingsView(settings = {}) {
  const voiceCaps = getVoiceCapabilities();
  const savedUri = getSelectedVoiceUri();

  const voiceOptions = voiceCaps.voices.length
    ? [
        `<option value="">System Default</option>`,
        ...voiceCaps.voices.map(
          (v) =>
            `<option value="${escapeHtml(v.voiceURI)}" ${savedUri === v.voiceURI ? "selected" : ""}>${escapeHtml(v.name)} (${escapeHtml(v.lang)})</option>`
        ),
      ].join("")
    : `<option value="">No browser TTS voices detected (Sound-only fallback active)</option>`;

  return `
    <div class="alert alert-warning">
      ${icons.alert}
      <div>
        <div>${escapeHtml(t("safety.web_warning"))}</div>
        <div style="font-size:0.86rem;margin-top:4px">${escapeHtml(t("safety.grace_note"))}</div>
      </div>
    </div>

    <div class="grid grid-2" style="margin-bottom:20px">
      <div class="card">
        <div class="card-header"><h3 class="card-title">Appearance, Language & Reminder Engine</h3></div>
        <form id="settings-form">
          <div class="grid grid-2">
            <div class="field">
              <label>Theme Mode</label>
              <select class="select" id="set-theme">
                <option value="Light" ${settings.theme !== "Dark" ? "selected" : ""}>Light</option>
                <option value="Dark" ${settings.theme === "Dark" ? "selected" : ""}>Dark</option>
              </select>
            </div>
            <div class="field">
              <label>Interface Language</label>
              <select class="select" id="set-lang">
                <option value="en" ${settings.language !== "ta" ? "selected" : ""}>English</option>
                <option value="ta" ${settings.language === "ta" ? "selected" : ""}>Tamil (தமிழ்)</option>
              </select>
            </div>
            <div class="field">
              <label>Default Snooze (minutes)</label>
              <input class="input" type="number" id="set-snooze" min="1" max="60" value="${settings.snooze_minutes ?? 5}" />
            </div>
            <div class="field">
              <label>Notification Grace Period (minutes)</label>
              <input class="input" type="number" id="set-grace" min="1" max="180" value="${settings.notification_grace_minutes ?? 15}" />
            </div>
          </div>

          <div class="field">
            <label>Default Time Zone</label>
            <select class="select" id="set-tz">
              ${TIMEZONES.map((tz) => `<option value="${tz}" ${(settings.timezone || "Asia/Kolkata") === tz ? "selected" : ""}>${tz}</option>`).join("")}
            </select>
          </div>

          <div style="display:grid;gap:10px;margin:14px 0">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
              <input type="checkbox" id="set-notif" ${settings.notification_enabled !== false ? "checked" : ""} />
              <span>Enable reminder popups & browser notifications</span>
            </label>
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
              <input type="checkbox" id="set-sound" ${settings.sound_enabled !== false ? "checked" : ""} />
              <span>Enable reminder chime sound</span>
            </label>
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
              <input type="checkbox" id="set-voice" ${settings.voice_enabled !== false ? "checked" : ""} />
              <span>Enable text-to-speech voice reminders</span>
            </label>
          </div>

          <div class="grid grid-2">
            <div class="field">
              <label>Volume: <span id="vol-label">${settings.volume ?? 80}%</span></label>
              <input type="range" id="set-volume" min="0" max="100" value="${settings.volume ?? 80}" />
            </div>
            <div class="field">
              <label>Speech Speed: <span id="rate-label">${settings.speech_rate ?? 0.9}x</span></label>
              <input type="range" id="set-rate" min="0.5" max="1.8" step="0.1" value="${settings.speech_rate ?? 0.9}" />
            </div>
          </div>

          <div class="field">
            <label>Installed Voice Selection</label>
            <select class="select" id="set-voice-uri">${voiceOptions}</select>
            <div style="font-size:0.84rem;color:var(--text-muted)">
              ${
                voiceCaps.tamilAvailable
                  ? "✓ Tamil voice detected on this browser/OS."
                  : "No Tamil TTS voice installed in this browser/OS — Tamil voice reminders will use sound/English fallback unless a Tamil OS voice is installed."
              }
            </div>
          </div>

          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button type="submit" class="btn btn-primary">${escapeHtml(t("actions.save"))}</button>
            <button type="button" class="btn btn-secondary" id="set-test-voice">${icons.volume} ${escapeHtml(t("actions.test_voice"))}</button>
          </div>
        </form>
      </div>

      <div style="display:flex;flex-direction:column;gap:20px">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Change Password</h3></div>
          <form id="cp-form">
            <div class="field"><label>Current Password *</label><input class="input" type="password" id="cp-cur" required /></div>
            <div class="field"><label>New Password *</label><input class="input" type="password" id="cp-new" required minlength="8" /></div>
            <div class="field"><label>Confirm New Password *</label><input class="input" type="password" id="cp-conf" required minlength="8" /></div>
            <button type="submit" class="btn btn-primary">Update Password</button>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Personal Data & Account</h3></div>
          <p style="font-size:0.9rem;color:var(--text-muted);margin-top:0">Export all your patients, schedules, logs, stock, and health records as JSON.</p>
          <button class="btn btn-secondary" id="export-personal-btn" style="margin-bottom:18px">Export Personal Data (JSON)</button>

          <hr style="border:none;border-top:1px solid var(--border);margin:14px 0" />
          <h4 style="color:var(--danger);margin:0 0 8px">Delete Account Permanently</h4>
          <form id="del-acc-form">
            <div class="field"><label>Password *</label><input class="input" type="password" id="da-pw" required /></div>
            <div class="field"><label>Type DELETE to confirm *</label><input class="input" id="da-confirm" required placeholder="DELETE" /></div>
            <button type="submit" class="btn btn-danger">Delete My Account</button>
          </form>
        </div>
      </div>
    </div>
  `;
}

export function bindSettingsEvents(handlers) {
  const volInput = document.getElementById("set-volume");
  const rateInput = document.getElementById("set-rate");
  volInput.oninput = () => (document.getElementById("vol-label").textContent = `${volInput.value}%`);
  rateInput.oninput = () => (document.getElementById("rate-label").textContent = `${rateInput.value}x`);

  document.getElementById("set-voice-uri").onchange = (e) => setSelectedVoiceUri(e.target.value);
  document.getElementById("set-test-voice").onclick = () =>
    handlers.onTestVoice({
      volume: Number(volInput.value),
      speech_rate: Number(rateInput.value),
      voice_enabled: document.getElementById("set-voice").checked,
      sound_enabled: document.getElementById("set-sound").checked,
      language: document.getElementById("set-lang").value,
    });

  document.getElementById("settings-form").onsubmit = async (e) => {
    e.preventDefault();
    try {
      await handlers.onSaveSettings({
        theme: document.getElementById("set-theme").value,
        language: document.getElementById("set-lang").value,
        snooze_minutes: Number(document.getElementById("set-snooze").value),
        notification_grace_minutes: Number(document.getElementById("set-grace").value),
        timezone: document.getElementById("set-tz").value,
        notification_enabled: document.getElementById("set-notif").checked,
        sound_enabled: document.getElementById("set-sound").checked,
        voice_enabled: document.getElementById("set-voice").checked,
        volume: Number(volInput.value),
        speech_rate: Number(rateInput.value),
      });
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  document.getElementById("cp-form").onsubmit = async (e) => {
    e.preventDefault();
    try {
      await handlers.onChangePassword({
        current_password: document.getElementById("cp-cur").value,
        new_password: document.getElementById("cp-new").value,
        confirm_new_password: document.getElementById("cp-conf").value,
      });
      e.target.reset();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  document.getElementById("export-personal-btn").onclick = handlers.onExportPersonalData;

  document.getElementById("del-acc-form").onsubmit = async (e) => {
    e.preventDefault();
    try {
      await handlers.onDeleteAccount({
        password: document.getElementById("da-pw").value,
        confirmation_text: document.getElementById("da-confirm").value,
      });
    } catch (err) {
      showToast(err.message, "danger");
    }
  };
}
