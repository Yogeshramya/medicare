// Health Records Page
import { renderHealthTrendChart } from "../components/charts.js";
import { icons } from "../components/icons.js";
import { escapeHtml, showConfirmDialog, showToast } from "../components/layout.js";
import { t } from "../services/i18n.js";

const RECORD_TYPES = [
  "Blood Pressure",
  "Blood Sugar",
  "Body Temperature",
  "Body Weight",
  "Heart Rate",
  "Doctor Appointment",
];

function formatHealthVal(rec) {
  if (rec.record_type === "Blood Pressure") {
    return `${rec.values?.systolic}/${rec.values?.diastolic} ${rec.unit}`;
  }
  if (rec.record_type === "Doctor Appointment") {
    return `${rec.values?.appointment_date || ""} ${rec.values?.doctor_name ? `(${rec.values.doctor_name})` : ""}`;
  }
  return `${rec.values?.value} ${rec.unit}`;
}

export function renderHealthRecordsView({ records = [], patients = [], activePatientId = "", filterType = "Blood Pressure" }) {
  const patientMap = Object.fromEntries(patients.map((p) => [p.id, p.name]));
  const trendType = filterType === "All" || filterType === "Doctor Appointment" ? "Blood Pressure" : filterType;
  const chartRecords = records.filter((r) => r.record_type === trendType);

  const rows = records.length
    ? records
        .map(
          (r) => `
        <tr>
          <td>${escapeHtml(new Date(r.recorded_at).toLocaleString())}</td>
          <td>${escapeHtml(patientMap[r.patient_id] || "Patient")}</td>
          <td><strong>${escapeHtml(r.record_type)}</strong></td>
          <td>${escapeHtml(formatHealthVal(r))}</td>
          <td>${escapeHtml(r.notes || "—")}</td>
          <td><button class="btn btn-outline btn-sm hr-del-btn" data-id="${escapeHtml(r.id)}">${escapeHtml(t("actions.delete"))}</button></td>
        </tr>
      `
        )
        .join("")
    : `<tr><td colspan="6"><div class="empty-state"><h3>No Health Records Yet</h3><p>Log vitals or doctor appointments manually above.</p></div></td></tr>`;

  return `
    <div class="alert alert-info">
      ${icons.heart}
      <span>${escapeHtml(t("safety.health_disclaimer"))}</span>
    </div>

    <div class="grid grid-2" style="margin-bottom:20px">
      <div class="card">
        <div class="card-header"><h3 class="card-title">Log Health Measurement</h3></div>
        <form id="hr-form">
          <div class="grid grid-2">
            <div class="field">
              <label>Patient *</label>
              <select class="select" id="hr-patient" required>
                ${patients
                  .map(
                    (p) =>
                      `<option value="${escapeHtml(p.id)}" ${(activePatientId || patients[0]?.id) === p.id ? "selected" : ""}>${escapeHtml(p.name)}</option>`
                  )
                  .join("")}
              </select>
            </div>
            <div class="field">
              <label>Record Type *</label>
              <select class="select" id="hr-type">
                ${RECORD_TYPES.map((rt) => `<option value="${rt}" ${trendType === rt ? "selected" : ""}>${rt}</option>`).join("")}
              </select>
            </div>
          </div>

          <div id="hr-dynamic-inputs"></div>

          <div class="field">
            <label>Notes</label>
            <input class="input" id="hr-notes" placeholder="Optional context (e.g., fasting, resting)" />
          </div>
          <button type="submit" class="btn btn-primary">${icons.plus} Save Health Record</button>
        </form>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">${escapeHtml(trendType)} Trend</h3>
          <select class="select" id="hr-filter-type" style="width:auto;min-height:38px">
            ${["All", ...RECORD_TYPES].map((rt) => `<option value="${rt}" ${filterType === rt ? "selected" : ""}>${rt}</option>`).join("")}
          </select>
        </div>
        ${renderHealthTrendChart(chartRecords, trendType)}
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">Health Record History</h3>
        <button class="btn btn-secondary btn-sm" id="hr-export-csv">${escapeHtml(t("actions.export_csv"))}</button>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Recorded At</th>
              <th>Patient</th>
              <th>Type</th>
              <th>Measurement</th>
              <th>Notes</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>
  `;
}

export function bindHealthRecordsEvents(handlers) {
  const typeSelect = document.getElementById("hr-type");
  const dynBox = document.getElementById("hr-dynamic-inputs");

  const renderDynamicFields = () => {
    const rt = typeSelect.value;
    if (rt === "Blood Pressure") {
      dynBox.innerHTML = `
        <div class="grid grid-2">
          <div class="field"><label>Systolic (mmHg) *</label><input class="input" type="number" id="hr-sys" required min="40" max="300" value="120" /></div>
          <div class="field"><label>Diastolic (mmHg) *</label><input class="input" type="number" id="hr-dia" required min="20" max="200" value="80" /></div>
        </div>
      `;
    } else if (rt === "Doctor Appointment") {
      dynBox.innerHTML = `
        <div class="grid grid-2">
          <div class="field"><label>Appointment Date *</label><input class="input" type="date" id="hr-appt-date" required value="${new Date().toISOString().slice(0, 10)}" /></div>
          <div class="field"><label>Doctor / Clinic</label><input class="input" id="hr-appt-doc" placeholder="Dr. Name" /></div>
        </div>
      `;
    } else {
      const defaults = {
        "Blood Sugar": { unit: "mg/dL", val: "105" },
        "Body Temperature": { unit: "°F", val: "98.6" },
        "Body Weight": { unit: "kg", val: "68" },
        "Heart Rate": { unit: "bpm", val: "72" },
      }[rt] || { unit: "", val: "" };

      dynBox.innerHTML = `
        <div class="grid grid-2">
          <div class="field"><label>Value *</label><input class="input" type="number" step="0.1" id="hr-val" required value="${defaults.val}" /></div>
          <div class="field"><label>Unit *</label><input class="input" id="hr-unit" required value="${defaults.unit}" /></div>
        </div>
      `;
    }
  };

  renderDynamicFields();
  typeSelect.onchange = renderDynamicFields;

  document.getElementById("hr-filter-type").onchange = (e) => handlers.onFilterChange(e.target.value);
  document.getElementById("hr-export-csv").onclick = handlers.onExportCsv;

  document.getElementById("hr-form").onsubmit = async (e) => {
    e.preventDefault();
    const rt = typeSelect.value;
    let values = {};
    let unit = "";
    if (rt === "Blood Pressure") {
      values = { systolic: Number(document.getElementById("hr-sys").value), diastolic: Number(document.getElementById("hr-dia").value) };
      unit = "mmHg";
    } else if (rt === "Doctor Appointment") {
      values = { appointment_date: document.getElementById("hr-appt-date").value, doctor_name: document.getElementById("hr-appt-doc").value.trim() };
      unit = "date";
    } else {
      values = { value: Number(document.getElementById("hr-val").value) };
      unit = document.getElementById("hr-unit").value.trim();
    }
    try {
      await handlers.onCreate({
        patient_id: document.getElementById("hr-patient").value,
        record_type: rt,
        values,
        unit,
        notes: document.getElementById("hr-notes").value.trim(),
      });
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  document.querySelectorAll(".hr-del-btn").forEach((btn) => {
    btn.onclick = () =>
      showConfirmDialog({
        title: "Delete Health Record",
        message: "Are you sure you want to permanently remove this measurement?",
        confirmText: "Delete",
        danger: true,
        onConfirm: () => handlers.onDelete(btn.dataset.id),
      });
  });
}
