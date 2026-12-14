// Add / Edit Medicine Modal supporting all prescription fields and dynamic time slots
import { escapeHtml, showToast } from "./layout.js";

const MEDICINE_TYPES = ["Tablet", "Capsule", "Syrup", "Injection", "Drops", "Inhaler", "Other"];
const FREQUENCIES = [
  "Once daily",
  "Twice daily",
  "Three times daily",
  "Four times daily",
  "Selected weekdays",
  "Custom recurring schedule",
];
const INSTRUCTIONS = ["Before food", "After food", "With food", "As prescribed", "Custom"];
const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function openMedicineModal({ patients = [], activePatientId = "", existing = null, onSubmit }) {
  const root = document.getElementById("modal-root");
  if (!root) return;

  const todayStr = new Date().toISOString().slice(0, 10);
  const initialTimes = existing?.schedule?.length ? [...existing.schedule] : ["08:00"];
  const initialWeekdays = new Set(existing?.weekdays?.length ? existing.weekdays : [0, 1, 2, 3, 4, 5, 6]);
  const isCustomInstr = existing?.instructions && !INSTRUCTIONS.includes(existing.instructions);

  let selectedTimes = [...initialTimes];

  const renderForm = () => {
    root.innerHTML = `
      <div class="modal-backdrop" id="med-modal-backdrop">
        <div class="modal" role="dialog" aria-modal="true">
          <div class="card-header">
            <h2 class="card-title">${existing ? "Edit Medicine" : "Add New Medicine"}</h2>
            <button class="btn btn-outline btn-sm" id="med-close-btn">Close</button>
          </div>

          <div class="alert alert-info" style="font-size:0.88rem">
            <span>Enter exact dosage and schedule values from your doctor's prescription. MediCare never auto-calculates dosages.</span>
          </div>

          <form id="med-form">
            <div class="grid grid-2">
              <div class="field">
                <label>Patient Profile *</label>
                <select class="select" id="mf-patient" ${existing ? "disabled" : ""} required>
                  ${patients
                    .map(
                      (p) =>
                        `<option value="${escapeHtml(p.id)}" ${(existing?.patient_id || activePatientId || patients[0]?.id) === p.id ? "selected" : ""}>${escapeHtml(p.name)} (${escapeHtml(p.relationship)})</option>`
                    )
                    .join("")}
                </select>
              </div>
              <div class="field">
                <label>Medicine Name *</label>
                <input class="input" id="mf-name" required value="${escapeHtml(existing?.name || "")}" placeholder="e.g., Metformin 500mg" />
              </div>
              <div class="field">
                <label>Category</label>
                <input class="input" id="mf-category" value="${escapeHtml(existing?.category || "")}" placeholder="e.g., Diabetes, Blood Pressure" />
              </div>
              <div class="field">
                <label>Medicine Type *</label>
                <select class="select" id="mf-type">
                  ${MEDICINE_TYPES.map((tp) => `<option value="${tp}" ${(existing?.medicine_type || "Tablet") === tp ? "selected" : ""}>${tp}</option>`).join("")}
                </select>
              </div>
              <div class="field">
                <label>Prescribed Dosage Text *</label>
                <input class="input" id="mf-dosage" required value="${escapeHtml(existing?.dosage || "")}" placeholder="e.g., 1 tablet / 5 ml" />
              </div>
              <div class="field">
                <label>Quantity Consumed Per Dose *</label>
                <input class="input" id="mf-qty" type="number" step="0.25" min="0.25" required value="${existing?.quantity_per_dose ?? 1}" />
              </div>
              <div class="field">
                <label>Frequency *</label>
                <select class="select" id="mf-frequency">
                  ${FREQUENCIES.map((f) => `<option value="${f}" ${(existing?.frequency || "Once daily") === f ? "selected" : ""}>${f}</option>`).join("")}
                </select>
              </div>
              <div class="field">
                <label>Doctor Name</label>
                <input class="input" id="mf-doctor" value="${escapeHtml(existing?.doctor_name || "")}" placeholder="e.g., Dr. Kavitha" />
              </div>
            </div>

            <div class="field">
              <label>Scheduled Times (24h HH:MM) *</label>
              <div id="mf-times-list" style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px">
                ${selectedTimes
                  .map(
                    (tm, idx) => `
                  <div style="display:flex;align-items:center;gap:4px;background:var(--surface-alt);padding:4px 8px;border-radius:10px;border:1px solid var(--border)">
                    <input type="time" class="input mf-time-input" data-idx="${idx}" value="${escapeHtml(tm)}" style="width:130px;min-height:36px;padding:4px 8px" required />
                    ${selectedTimes.length > 1 ? `<button type="button" class="btn btn-outline btn-sm mf-rm-time" data-idx="${idx}">×</button>` : ""}
                  </div>
                `
                  )
                  .join("")}
                <button type="button" class="btn btn-secondary btn-sm" id="mf-add-time-btn">+ Add Time</button>
              </div>
            </div>

            <div class="field" id="mf-weekdays-wrap">
              <label>Weekdays</label>
              <div class="chip-group">
                ${WEEKDAYS.map(
                  (d, idx) => `<button type="button" class="chip ${initialWeekdays.has(idx) ? "selected" : ""} mf-weekday-chip" data-day="${idx}">${d}</button>`
                ).join("")}
              </div>
            </div>

            <div class="grid grid-3">
              <div class="field" id="mf-interval-wrap">
                <label>Interval (Days)</label>
                <input class="input" id="mf-interval" type="number" min="1" max="365" value="${existing?.interval_days ?? 1}" />
              </div>
              <div class="field">
                <label>Start Date *</label>
                <input class="input" id="mf-start" type="date" required value="${escapeHtml(existing?.start_date || todayStr)}" />
              </div>
              <div class="field">
                <label>End Date (optional)</label>
                <input class="input" id="mf-end" type="date" value="${escapeHtml(existing?.end_date || "")}" />
              </div>
            </div>

            <div class="grid grid-2">
              <div class="field">
                <label>Prescription Instructions</label>
                <select class="select" id="mf-instr-select">
                  ${INSTRUCTIONS.map((opt) => {
                    const sel = isCustomInstr ? opt === "Custom" : (existing?.instructions || "As prescribed") === opt;
                    return `<option value="${opt}" ${sel ? "selected" : ""}>${opt}</option>`;
                  }).join("")}
                </select>
              </div>
              <div class="field" id="mf-custom-instr-wrap" style="display:${isCustomInstr ? "flex" : "none"}">
                <label>Custom Instruction Text</label>
                <input class="input" id="mf-custom-instr" value="${escapeHtml(isCustomInstr ? existing.instructions : "")}" placeholder="Enter prescription instructions" />
              </div>
            </div>

            <div class="grid grid-3">
              <div class="field">
                <label>Current Stock *</label>
                <input class="input" id="mf-stock" type="number" step="0.5" min="0" required value="${existing?.stock ?? 30}" />
              </div>
              <div class="field">
                <label>Stock Unit *</label>
                <input class="input" id="mf-unit" required value="${escapeHtml(existing?.stock_unit || "tablet")}" placeholder="tablet / ml / puffs" />
              </div>
              <div class="field">
                <label>Low-Stock Threshold *</label>
                <input class="input" id="mf-threshold" type="number" step="0.5" min="0" required value="${existing?.low_stock_threshold ?? 5}" />
              </div>
            </div>

            <div class="field">
              <label>Additional Notes</label>
              <textarea class="textarea" id="mf-notes" placeholder="Optional doctor or pharmacy notes">${escapeHtml(existing?.notes || "")}</textarea>
            </div>

            <div style="display:flex;gap:10px;justify-content:flex-end;margin-top:14px">
              <button type="button" class="btn btn-outline" id="med-cancel-btn">Cancel</button>
              <button type="submit" class="btn btn-primary" id="med-save-btn">${existing ? "Save Changes" : "Save Medicine"}</button>
            </div>
          </form>
        </div>
      </div>
    `;

    const close = () => { root.innerHTML = ""; };
    document.getElementById("med-close-btn").onclick = close;
    document.getElementById("med-cancel-btn").onclick = close;

    const syncTimesFromDom = () => {
      selectedTimes = Array.from(document.querySelectorAll(".mf-time-input")).map((el) => el.value || "08:00");
    };

    document.getElementById("mf-add-time-btn").onclick = () => {
      syncTimesFromDom();
      selectedTimes.push("20:00");
      renderForm();
    };

    document.querySelectorAll(".mf-rm-time").forEach((btn) => {
      btn.onclick = () => {
        syncTimesFromDom();
        selectedTimes.splice(Number(btn.dataset.idx), 1);
        renderForm();
      };
    });

    document.querySelectorAll(".mf-weekday-chip").forEach((chip) => {
      chip.onclick = () => {
        const d = Number(chip.dataset.day);
        if (initialWeekdays.has(d)) {
          if (initialWeekdays.size > 1) initialWeekdays.delete(d);
        } else {
          initialWeekdays.add(d);
        }
        chip.classList.toggle("selected", initialWeekdays.has(d));
      };
    });

    document.getElementById("mf-instr-select").onchange = (e) => {
      document.getElementById("mf-custom-instr-wrap").style.display = e.target.value === "Custom" ? "flex" : "none";
    };

    document.getElementById("med-form").onsubmit = async (e) => {
      e.preventDefault();
      syncTimesFromDom();
      const instrChoice = document.getElementById("mf-instr-select").value;
      const instrText = instrChoice === "Custom"
        ? document.getElementById("mf-custom-instr").value.trim() || "As prescribed"
        : instrChoice;

      const endVal = document.getElementById("mf-end").value;
      const payload = {
        patient_id: document.getElementById("mf-patient").value,
        name: document.getElementById("mf-name").value.trim(),
        category: document.getElementById("mf-category").value.trim(),
        medicine_type: document.getElementById("mf-type").value,
        dosage: document.getElementById("mf-dosage").value.trim(),
        quantity_per_dose: Number(document.getElementById("mf-qty").value),
        frequency: document.getElementById("mf-frequency").value,
        schedule: selectedTimes,
        weekdays: Array.from(initialWeekdays).sort(),
        interval_days: Number(document.getElementById("mf-interval").value || 1),
        start_date: document.getElementById("mf-start").value,
        end_date: endVal || null,
        clear_end_date: Boolean(existing && !endVal),
        doctor_name: document.getElementById("mf-doctor").value.trim(),
        instructions: instrText,
        stock: Number(document.getElementById("mf-stock").value),
        stock_unit: document.getElementById("mf-unit").value.trim(),
        low_stock_threshold: Number(document.getElementById("mf-threshold").value),
        notes: document.getElementById("mf-notes").value.trim(),
      };

      const btn = document.getElementById("med-save-btn");
      btn.disabled = true;
      try {
        await onSubmit(payload);
        close();
      } catch (err) {
        showToast(err.message, "danger");
        btn.disabled = false;
      }
    };
  };

  renderForm();
}
