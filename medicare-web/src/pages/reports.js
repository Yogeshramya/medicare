// Reports & Analytics Page with PDF, Excel, and CSV Export
import { escapeHtml } from "../components/layout.js";
import { t } from "../services/i18n.js";

export function renderReportsView({ report, range }) {
  const s = report?.summary;
  const adhText = s && s.adherence_percentage !== null && s.adherence_percentage !== undefined
    ? `${s.adherence_percentage}%`
    : "N/A";

  return `
    <div class="card" style="margin-bottom:18px">
      <div class="chip-group" style="margin-bottom:14px">
        <button class="chip ${range.preset === "daily" ? "selected" : ""} rep-preset" data-preset="daily">Today (Daily)</button>
        <button class="chip ${range.preset === "weekly" ? "selected" : ""} rep-preset" data-preset="weekly">Last 7 Days (Weekly)</button>
        <button class="chip ${range.preset === "monthly" ? "selected" : ""} rep-preset" data-preset="monthly">Last 30 Days (Monthly)</button>
        <button class="chip ${range.preset === "custom" ? "selected" : ""} rep-preset" data-preset="custom">Custom Range</button>
      </div>

      <div style="display:flex;gap:12px;align-items:flex-end;flex-wrap:wrap">
        <div class="field" style="margin:0;min-width:170px">
          <label>Start Date</label>
          <input class="input" type="date" id="rep-start" value="${escapeHtml(range.start_date)}" />
        </div>
        <div class="field" style="margin:0;min-width:170px">
          <label>End Date</label>
          <input class="input" type="date" id="rep-end" value="${escapeHtml(range.end_date)}" />
        </div>
        <button class="btn btn-primary" id="rep-generate-btn">Generate Report</button>
        <div style="margin-left:auto;display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn btn-secondary" id="rep-pdf-btn">${escapeHtml(t("actions.export_pdf"))}</button>
          <button class="btn btn-secondary" id="rep-xlsx-btn">${escapeHtml(t("actions.export_excel"))}</button>
          <button class="btn btn-outline" id="rep-csv-btn">${escapeHtml(t("actions.export_csv"))}</button>
        </div>
      </div>
    </div>

    ${
      report
        ? `
      <div class="card" style="margin-bottom:18px">
        <div class="card-header">
          <div>
            <h3 class="card-title">${escapeHtml(report.patient_name)} (${escapeHtml(report.start_date)} → ${escapeHtml(report.end_date)})</h3>
            <div style="font-size:0.86rem;color:var(--text-muted)">${escapeHtml(s.denominator_label)}</div>
          </div>
          <div style="font-size:2rem;font-weight:800;color:var(--primary)">${escapeHtml(adhText)}</div>
        </div>

        <div class="grid grid-4">
          <div class="card" style="background:var(--surface-alt)"><div class="stat-label">Scheduled</div><div class="stat-value">${s.total_scheduled}</div></div>
          <div class="card" style="background:var(--surface-alt)"><div class="stat-label">Taken</div><div class="stat-value" style="color:var(--success)">${s.taken_count}</div></div>
          <div class="card" style="background:var(--surface-alt)"><div class="stat-label">Missed / Skipped</div><div class="stat-value" style="color:var(--danger)">${s.missed_count} / ${s.skipped_count}</div></div>
          <div class="card" style="background:var(--surface-alt)"><div class="stat-label">Overdue / Pending</div><div class="stat-value" style="color:var(--warning)">${s.overdue_count} / ${s.pending_count}</div></div>
        </div>
      </div>

      <div class="grid grid-2" style="margin-bottom:18px">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Medication-Wise Adherence</h3></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Medicine</th><th>Dosage</th><th>Taken</th><th>Missed</th><th>Adherence</th></tr></thead>
              <tbody>
                ${
                  report.medication_wise.length
                    ? report.medication_wise
                        .map(
                          (m) => `<tr><td><strong>${escapeHtml(m.medicine_name)}</strong></td><td>${escapeHtml(m.dosage)}</td><td>${m.taken_count}</td><td>${m.missed_count}</td><td><strong>${m.adherence_percentage !== null ? `${m.adherence_percentage}%` : "N/A"}</strong></td></tr>`
                        )
                        .join("")
                    : `<tr><td colspan="5"><div class="empty-state"><p>No medicine data in range.</p></div></td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Patient Summary & Stock Usage</h3></div>
          <div class="table-wrap" style="margin-bottom:14px">
            <table>
              <thead><tr><th>Patient</th><th>Taken</th><th>Missed</th><th>Adherence</th></tr></thead>
              <tbody>
                ${
                  report.patient_wise.length
                    ? report.patient_wise
                        .map(
                          (p) => `<tr><td><strong>${escapeHtml(p.patient_name)}</strong></td><td>${p.taken_count}</td><td>${p.missed_count}</td><td><strong>${p.adherence_percentage !== null ? `${p.adherence_percentage}%` : "N/A"}</strong></td></tr>`
                        )
                        .join("")
                    : `<tr><td colspan="4"><div class="empty-state"><p>No patient records.</p></div></td></tr>`
                }
              </tbody>
            </table>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Medicine</th><th>Consumed</th><th>Refilled</th></tr></thead>
              <tbody>
                ${
                  report.stock_usage.length
                    ? report.stock_usage
                        .map((u) => `<tr><td>${escapeHtml(u.medicine_name)}</td><td>${u.consumed}</td><td>${u.refilled}</td></tr>`)
                        .join("")
                    : `<tr><td colspan="3"><div class="empty-state"><p>No stock movements in range.</p></div></td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `
        : ""
    }
  `;
}

export function bindReportsEvents(handlers) {
  document.querySelectorAll(".rep-preset").forEach((b) => (b.onclick = () => handlers.onPreset(b.dataset.preset)));
  document.getElementById("rep-generate-btn").onclick = () =>
    handlers.onRangeChange(document.getElementById("rep-start").value, document.getElementById("rep-end").value);
  document.getElementById("rep-pdf-btn").onclick = () => handlers.onExport("pdf");
  document.getElementById("rep-xlsx-btn").onclick = () => handlers.onExport("xlsx");
  document.getElementById("rep-csv-btn").onclick = () => handlers.onExport("csv");
}
