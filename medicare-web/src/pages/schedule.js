// Today's Schedule Page
import { icons } from "../components/icons.js";
import { escapeHtml } from "../components/layout.js";
import { t } from "../services/i18n.js";

export function renderScheduleView(logs = []) {
  const rows = logs.length
    ? logs
        .map((dose) => {
          const canAct = !["Taken", "Skipped", "Missed", "Cancelled"].includes(dose.status);
          return `
            <div class="timeline-item">
              <div style="display:flex;align-items:center;gap:14px;flex:1;min-width:220px">
                <div style="font-size:1.25rem;font-weight:800;color:var(--primary);min-width:70px">${escapeHtml(dose.local_time)}</div>
                <div>
                  <div style="font-weight:700;font-size:1.08rem">${escapeHtml(dose.medicine_name)}</div>
                  <div style="color:var(--text-muted);font-size:0.9rem">
                    ${escapeHtml(dose.dosage)} • ${escapeHtml(dose.instructions)} • Patient: <strong>${escapeHtml(dose.patient_name)}</strong>
                  </div>
                  ${dose.snoozed_until ? `<div style="font-size:0.82rem;color:var(--warning)">Snoozed (${dose.snooze_count}x)</div>` : ""}
                </div>
              </div>
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                <span class="badge badge-${escapeHtml(dose.status)}">${escapeHtml(t(`status.${dose.status}`, dose.status))}</span>
                ${
                  canAct
                    ? `
                  <button class="btn btn-success btn-sm sch-take-btn" data-id="${escapeHtml(dose.id)}">${icons.check} ${escapeHtml(t("actions.mark_taken"))}</button>
                  <button class="btn btn-secondary btn-sm sch-snz-btn" data-id="${escapeHtml(dose.id)}" data-mins="5">5m</button>
                  <button class="btn btn-secondary btn-sm sch-snz-btn" data-id="${escapeHtml(dose.id)}" data-mins="10">10m</button>
                  <button class="btn btn-secondary btn-sm sch-snz-btn" data-id="${escapeHtml(dose.id)}" data-mins="15">15m</button>
                  <button class="btn btn-outline btn-sm sch-skip-btn" data-id="${escapeHtml(dose.id)}">${escapeHtml(t("actions.skip"))}</button>
                `
                    : ""
                }
              </div>
            </div>
          `;
        })
        .join("")
    : `<div class="empty-state"><h3>No Doses Scheduled Today</h3><p>Add active medicines to populate today's schedule.</p></div>`;

  return `
    <div class="card">
      <div class="card-header">
        <h3 class="card-title">${escapeHtml(t("nav.schedule"))}</h3>
        <button class="btn btn-outline btn-sm" id="sch-refresh-btn">Refresh</button>
      </div>
      ${rows}
    </div>
  `;
}

export function bindScheduleEvents(handlers) {
  document.getElementById("sch-refresh-btn").onclick = handlers.onRefresh;
  document.querySelectorAll(".sch-take-btn").forEach((b) => (b.onclick = () => handlers.onTakeDose(b.dataset.id)));
  document.querySelectorAll(".sch-snz-btn").forEach((b) => (b.onclick = () => handlers.onSnoozeDose(b.dataset.id, Number(b.dataset.mins))));
  document.querySelectorAll(".sch-skip-btn").forEach((b) => (b.onclick = () => handlers.onSkipDose(b.dataset.id)));
}
