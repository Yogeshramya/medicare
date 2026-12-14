// Medication History Page with Filters, Search, Sorting & Pagination
import { escapeHtml } from "../components/layout.js";
import { t } from "../services/i18n.js";

const STATUS_OPTS = ["All", "Taken", "Missed", "Skipped", "Overdue", "Due", "Snoozed", "Upcoming", "Cancelled"];

export function renderHistoryView({ historyData, filters, patients = [] }) {
  const items = historyData?.items || [];
  const total = historyData?.total || 0;
  const page = historyData?.page || 1;
  const totalPages = historyData?.total_pages || 1;

  const rows = items.length
    ? items
        .map(
          (item) => `
        <tr>
          <td><strong>${escapeHtml(item.patient_name)}</strong></td>
          <td>${escapeHtml(item.medicine_name)}</td>
          <td>${escapeHtml(item.dosage)}</td>
          <td>${escapeHtml(item.local_date)}</td>
          <td>${escapeHtml(item.local_time)}</td>
          <td>${item.taken_at ? escapeHtml(new Date(item.taken_at).toLocaleString()) : "—"}</td>
          <td><span class="badge badge-${escapeHtml(item.status)}">${escapeHtml(t(`status.${item.status}`, item.status))}</span></td>
          <td>${item.snooze_count || 0}</td>
          <td>${escapeHtml(item.notes || "—")}</td>
        </tr>
      `
        )
        .join("")
    : `<tr><td colspan="9"><div class="empty-state"><h3>No History Records Match</h3><p>Try widening the date range or clearing filters.</p></div></td></tr>`;

  return `
    <div class="card" style="margin-bottom:18px">
      <div class="chip-group" style="margin-bottom:14px">
        <button class="chip ${filters.preset === "today" ? "selected" : ""} hist-preset" data-preset="today">Today</button>
        <button class="chip ${filters.preset === "yesterday" ? "selected" : ""} hist-preset" data-preset="yesterday">Yesterday</button>
        <button class="chip ${filters.preset === "7d" ? "selected" : ""} hist-preset" data-preset="7d">Last 7 Days</button>
        <button class="chip ${filters.preset === "30d" ? "selected" : ""} hist-preset" data-preset="30d">Last 30 Days</button>
        <button class="chip ${filters.preset === "custom" ? "selected" : ""} hist-preset" data-preset="custom">Custom Range</button>
      </div>

      <div class="grid grid-4">
        <div class="field" style="margin:0">
          <label>Search</label>
          <input class="input" id="hist-search" value="${escapeHtml(filters.search || "")}" placeholder="Medicine, dosage, notes…" />
        </div>
        <div class="field" style="margin:0">
          <label>Status</label>
          <select class="select" id="hist-status">
            ${STATUS_OPTS.map((s) => `<option value="${s}" ${(filters.status || "All") === s ? "selected" : ""}>${s}</option>`).join("")}
          </select>
        </div>
        <div class="field" style="margin:0">
          <label>Start Date</label>
          <input class="input" type="date" id="hist-start" value="${escapeHtml(filters.start_date || "")}" />
        </div>
        <div class="field" style="margin:0">
          <label>End Date</label>
          <input class="input" type="date" id="hist-end" value="${escapeHtml(filters.end_date || "")}" />
        </div>
      </div>

      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:12px;flex-wrap:wrap">
        <div style="display:flex;gap:10px;align-items:center">
          <label style="font-size:0.9rem;font-weight:600">Sort:</label>
          <select class="select" id="hist-sort" style="width:auto;min-height:38px">
            <option value="desc" ${filters.sort_order !== "asc" ? "selected" : ""}>Newest First</option>
            <option value="asc" ${filters.sort_order === "asc" ? "selected" : ""}>Oldest First</option>
          </select>
        </div>
        <button class="btn btn-primary btn-sm" id="hist-apply-btn">Apply Filters</button>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">Medication History (${total} records)</h3>
        <div style="display:flex;gap:8px;align-items:center">
          <button class="btn btn-outline btn-sm" id="hist-prev" ${page <= 1 ? "disabled" : ""}>Prev</button>
          <span style="font-size:0.9rem">Page ${page} / ${totalPages}</span>
          <button class="btn btn-outline btn-sm" id="hist-next" ${page >= totalPages ? "disabled" : ""}>Next</button>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Patient</th>
              <th>Medicine</th>
              <th>Dosage</th>
              <th>Scheduled Date</th>
              <th>Scheduled Time</th>
              <th>Confirmed At</th>
              <th>Status</th>
              <th>Snoozes</th>
              <th>Notes</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>
  `;
}

export function bindHistoryEvents(filters, handlers) {
  document.querySelectorAll(".hist-preset").forEach((btn) => {
    btn.onclick = () => handlers.onPreset(btn.dataset.preset);
  });
  document.getElementById("hist-apply-btn").onclick = () => {
    handlers.onFilter({
      preset: "custom",
      search: document.getElementById("hist-search").value.trim(),
      status: document.getElementById("hist-status").value,
      start_date: document.getElementById("hist-start").value,
      end_date: document.getElementById("hist-end").value,
      sort_order: document.getElementById("hist-sort").value,
      page: 1,
    });
  };
  document.getElementById("hist-prev").onclick = () => handlers.onFilter({ page: Math.max(1, (filters.page || 1) - 1) });
  document.getElementById("hist-next").onclick = () => handlers.onFilter({ page: (filters.page || 1) + 1 });
}
