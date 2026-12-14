// Family Patient Profiles Page
import { icons } from "../components/icons.js";
import { escapeHtml, showConfirmDialog, showToast } from "../components/layout.js";

const RELATIONSHIPS = ["Self", "Father", "Mother", "Grandfather", "Grandmother", "Spouse", "Child", "Other"];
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

export function renderPatientsView({ patients = [], activePatientId = "" }) {
  const cards = patients
    .map((p) => {
      const isSelected = activePatientId === p.id;
      const initials = (p.name || "P").slice(0, 2).toUpperCase();
      return `
        <div class="card" style="${isSelected ? "border:2px solid var(--primary)" : ""}">
          <div style="display:flex;align-items:center;gap:14px;margin-bottom:12px">
            <div class="avatar" style="width:54px;height:54px;font-size:1.1rem">
              ${p.photo_base64 ? `<img src="${escapeHtml(p.photo_base64)}" alt="${escapeHtml(p.name)}" />` : escapeHtml(initials)}
            </div>
            <div style="flex:1">
              <h3 class="card-title">${escapeHtml(p.name)}</h3>
              <div style="font-size:0.88rem;color:var(--text-muted)">${escapeHtml(p.relationship)} • ${escapeHtml(p.language === "ta" ? "தமிழ்" : "English")} • ${escapeHtml(p.timezone)}</div>
            </div>
            ${isSelected ? `<span class="badge badge-Taken">Active</span>` : ""}
          </div>

          <div style="font-size:0.92rem;display:grid;gap:4px;margin-bottom:14px">
            <div><strong>DOB:</strong> ${escapeHtml(p.date_of_birth || "Not specified")}</div>
            <div><strong>Emergency Contact:</strong> ${escapeHtml(p.emergency_contact_name || "—")} ${escapeHtml(p.emergency_contact_number || "")}</div>
            <div><strong>Medical Notes:</strong> ${escapeHtml(p.medical_notes || "None")}</div>
          </div>

          <div style="display:flex;gap:8px;flex-wrap:wrap">
            ${!isSelected ? `<button class="btn btn-primary btn-sm pat-switch-btn" data-id="${escapeHtml(p.id)}">Switch To Profile</button>` : ""}
            <button class="btn btn-secondary btn-sm pat-edit-btn" data-id="${escapeHtml(p.id)}">Edit</button>
            ${patients.length > 1 ? `<button class="btn btn-outline btn-sm pat-del-btn" data-id="${escapeHtml(p.id)}" data-name="${escapeHtml(p.name)}">Delete</button>` : ""}
          </div>
        </div>
      `;
    })
    .join("");

  return `
    <div class="card" style="margin-bottom:18px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
        <div>
          <h3 class="card-title">Family Care Profiles</h3>
          <div style="font-size:0.9rem;color:var(--text-muted)">Manage separate schedules, stocks, health records, and time zones per family member.</div>
        </div>
        <button class="btn btn-primary" id="pat-add-btn">${icons.plus} Add Family Member</button>
      </div>
    </div>
    <div class="grid grid-2">${cards}</div>
  `;
}

function openPatientModal(existing, onSave) {
  const root = document.getElementById("modal-root");
  let photoBase64 = existing?.photo_base64 || null;

  root.innerHTML = `
    <div class="modal-backdrop">
      <div class="modal" style="max-width:560px">
        <h2 style="margin:0 0 14px">${existing ? "Edit Patient Profile" : "Add Patient Profile"}</h2>
        <form id="pat-form">
          <div class="grid grid-2">
            <div class="field">
              <label>Full Name *</label>
              <input class="input" id="pf-name" required value="${escapeHtml(existing?.name || "")}" />
            </div>
            <div class="field">
              <label>Relationship *</label>
              <select class="select" id="pf-rel">
                ${RELATIONSHIPS.map((r) => `<option value="${r}" ${(existing?.relationship || "Self") === r ? "selected" : ""}>${r}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>Date of Birth</label>
              <input class="input" type="date" id="pf-dob" value="${escapeHtml(existing?.date_of_birth || "")}" />
            </div>
            <div class="field">
              <label>Preferred Language</label>
              <select class="select" id="pf-lang">
                <option value="en" ${(existing?.language || "en") === "en" ? "selected" : ""}>English</option>
                <option value="ta" ${existing?.language === "ta" ? "selected" : ""}>Tamil (தமிழ்)</option>
              </select>
            </div>
            <div class="field">
              <label>Time Zone *</label>
              <select class="select" id="pf-tz">
                ${TIMEZONES.map((tz) => `<option value="${tz}" ${(existing?.timezone || "Asia/Kolkata") === tz ? "selected" : ""}>${tz}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>Profile Photo (optional)</label>
              <input class="input" type="file" id="pf-photo" accept="image/*" />
            </div>
            <div class="field">
              <label>Emergency Contact Name</label>
              <input class="input" id="pf-ec-name" value="${escapeHtml(existing?.emergency_contact_name || "")}" />
            </div>
            <div class="field">
              <label>Emergency Contact Number</label>
              <input class="input" id="pf-ec-num" value="${escapeHtml(existing?.emergency_contact_number || "")}" />
            </div>
          </div>
          <div class="field">
            <label>Medical Notes</label>
            <textarea class="textarea" id="pf-notes" placeholder="Allergies, physician info, care notes">${escapeHtml(existing?.medical_notes || "")}</textarea>
          </div>
          <div style="display:flex;gap:10px;justify-content:flex-end">
            <button type="button" class="btn btn-outline" id="pf-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Profile</button>
          </div>
        </form>
      </div>
    </div>
  `;

  document.getElementById("pf-cancel").onclick = () => (root.innerHTML = "");
  document.getElementById("pf-photo").onchange = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string" && reader.result.length <= 450_000) {
        photoBase64 = reader.result;
      } else {
        showToast("Please select an image smaller than 300 KB.", "warning");
      }
    };
    reader.readAsDataURL(file);
  };

  document.getElementById("pat-form").onsubmit = async (e) => {
    e.preventDefault();
    try {
      await onSave({
        name: document.getElementById("pf-name").value.trim(),
        relationship: document.getElementById("pf-rel").value,
        date_of_birth: document.getElementById("pf-dob").value || null,
        language: document.getElementById("pf-lang").value,
        timezone: document.getElementById("pf-tz").value,
        photo_base64: photoBase64,
        emergency_contact_name: document.getElementById("pf-ec-name").value.trim(),
        emergency_contact_number: document.getElementById("pf-ec-num").value.trim(),
        medical_notes: document.getElementById("pf-notes").value.trim(),
      });
      root.innerHTML = "";
    } catch (err) {
      showToast(err.message, "danger");
    }
  };
}

export function bindPatientsEvents(patients, handlers) {
  document.getElementById("pat-add-btn").onclick = () => openPatientModal(null, handlers.onCreate);
  document.querySelectorAll(".pat-switch-btn").forEach((b) => (b.onclick = () => handlers.onSwitch(b.dataset.id)));
  document.querySelectorAll(".pat-edit-btn").forEach((b) => {
    b.onclick = () => {
      const p = patients.find((x) => x.id === b.dataset.id);
      if (p) openPatientModal(p, (payload) => handlers.onUpdate(p.id, payload));
    };
  });
  document.querySelectorAll(".pat-del-btn").forEach((b) => {
    b.onclick = () =>
      showConfirmDialog({
        title: `Delete ${b.dataset.name}?`,
        message: "This removes this patient profile and all of their medicines, history, stock, and health records permanently.",
        confirmText: "Delete Profile",
        danger: true,
        onConfirm: () => handlers.onDelete(b.dataset.id),
      });
  });
}
