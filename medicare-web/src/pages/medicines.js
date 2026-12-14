// My Medicines Page
import { icons } from "../components/icons.js";
import { escapeHtml } from "../components/layout.js";
import { t } from "../services/i18n.js";

const WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function renderMedicinesView({ medicines = [], patients = [], search = "", includeArchived = false }) {
  const patientMap = Object.fromEntries(patients.map((p) => [p.id, p.name]));

  const cards = medicines.length
    ? medicines
        .map((m) => {
          const daysStr = (m.weekdays || []).length === 7
            ? "Every day"
            : (m.weekdays || []).map((d) => WEEKDAY_NAMES[d]).join(", ");
          const stockBadge = m.is_out_of_stock
            ? `<span class="badge badge-Overdue">Out of Stock (0 ${escapeHtml(m.stock_unit)})</span>`
            : m.is_low_stock
            ? `<span class="badge badge-Due">Low Stock: ${m.stock} ${escapeHtml(m.stock_unit)}</span>`
            : `<span class="badge badge-Taken">Stock: ${m.stock} ${escapeHtml(m.stock_unit)}</span>`;

          return `
            <div class="card">
              <div class="card-header" style="margin-bottom:10px">
                <div>
                  <h3 class="card-title" style="font-size:1.18rem">${escapeHtml(m.name)}</h3>
                  <div style="font-size:0.86rem;color:var(--text-muted)">
                    ${escapeHtml(m.medicine_type)} • ${escapeHtml(m.category || "General")} • Patient: <strong>${escapeHtml(patientMap[m.patient_id] || "Patient")}</strong>
                  </div>
                </div>
                ${m.active ? stockBadge : `<span class="badge badge-Cancelled">Archived</span>`}
              </div>

              <div style="display:grid;gap:6px;font-size:0.94rem;margin-bottom:14px">
                <div><strong>Dosage:</strong> ${escapeHtml(m.dosage)} (${m.quantity_per_dose} ${escapeHtml(m.stock_unit)} / dose)</div>
                <div><strong>Schedule:</strong> ${escapeHtml(m.frequency)} — ${m.schedule.map(escapeHtml).join(", ")}</div>
                <div><strong>Days:</strong> ${escapeHtml(daysStr)} • <strong>Dates:</strong> ${escapeHtml(m.start_date)} ${m.end_date ? `to ${escapeHtml(m.end_date)}` : "(Ongoing)"}</div>
                <div><strong>Instructions:</strong> ${escapeHtml(m.instructions)} ${m.doctor_name ? `• <strong>Doctor:</strong> ${escapeHtml(m.doctor_name)}` : ""}</div>
                ${m.estimated_remaining_days !== null ? `<div><strong>Estimated supply:</strong> ~${m.estimated_remaining_days} days</div>` : ""}
              </div>

              ${
                m.active
                  ? `
                <div style="display:flex;gap:8px;flex-wrap:wrap">
                  <button class="btn btn-secondary btn-sm med-edit-btn" data-id="${escapeHtml(m.id)}">${escapeHtml(t("actions.edit"))}</button>
                  <button class="btn btn-outline btn-sm med-archive-btn" data-id="${escapeHtml(m.id)}" data-name="${escapeHtml(m.name)}">${escapeHtml(t("actions.archive"))}</button>
                </div>
              `
                  : ""
              }
            </div>
          `;
        })
        .join("")
    : `<div class="card"><div class="empty-state"><h3>No Medicines Found</h3><p>Click "+ Add Medicine" to record a prescription schedule.</p></div></div>`;

  return `
    <div class="card" style="margin-bottom:18px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
        <div style="display:flex;align-items:center;gap:10px;flex:1;min-width:240px;flex-wrap:wrap">
          <input class="input" id="med-search-input" style="max-width:300px" placeholder="Search medicines or doctors…" value="${escapeHtml(search)}" />
          <label style="display:flex;align-items:center;gap:6px;cursor:pointer;font-size:0.92rem">
            <input type="checkbox" id="med-archived-chk" ${includeArchived ? "checked" : ""} />
            <span>Show archived</span>
          </label>
        </div>
        <button class="btn btn-primary" id="add-medicine-btn">${icons.plus} ${escapeHtml(t("actions.add_medicine"))}</button>
      </div>
    </div>

    <div class="grid grid-2">${cards}</div>
  `;
}

export function bindMedicinesEvents(medicines, handlers) {
  document.getElementById("add-medicine-btn").onclick = handlers.onAdd;
  document.getElementById("med-search-input").oninput = (e) => handlers.onFilterChange({ search: e.target.value });
  document.getElementById("med-archived-chk").onchange = (e) => handlers.onFilterChange({ includeArchived: e.target.checked });

  document.querySelectorAll(".med-edit-btn").forEach((btn) => {
    btn.onclick = () => {
      const med = medicines.find((m) => m.id === btn.dataset.id);
      if (med) handlers.onEdit(med);
    };
  });

  document.querySelectorAll(".med-archive-btn").forEach((btn) => {
    btn.onclick = () => handlers.onArchive(btn.dataset.id, btn.dataset.name);
  });
}
