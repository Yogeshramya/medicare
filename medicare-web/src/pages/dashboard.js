// Real-time Dashboard Page
import { renderDoughnutChart, renderMonthlyLineChart, renderWeeklyBarChart } from "../components/charts.js";
import { icons } from "../components/icons.js";
import { escapeHtml } from "../components/layout.js";
import { t } from "../services/i18n.js";

export function formatCountdown(totalSeconds) {
  if (totalSeconds === null || totalSeconds === undefined) return "--:--:--";
  const sec = Math.max(0, Math.floor(totalSeconds));
  const h = String(Math.floor(sec / 3600)).padStart(2, "0");
  const m = String(Math.floor((sec % 3600) / 60)).padStart(2, "0");
  const s = String(sec % 60).padStart(2, "0");
  return `${h}:${m}:${s}`;
}

export function renderDashboardView(data, { countdownSeconds }) {
  if (!data) {
    return `<div class="card"><div class="empty-state"><div class="spinner" style="margin:0 auto 12px"></div><p>Loading dashboard…</p></div></div>`;
  }

  const nextMed = data.next_medicine;
  const adhText = data.adherence_percentage !== null && data.adherence_percentage !== undefined
    ? `${data.adherence_percentage}%`
    : "N/A";

  const stats = [
    { label: t("dashboard.active_medicines"), val: data.total_active_medicines, color: "#0D9488", bg: "var(--primary-soft)", icon: icons.pill },
    { label: t("dashboard.scheduled_today"), val: data.today_scheduled_doses, color: "#0284C7", bg: "var(--info-soft)", icon: icons.calendar },
    { label: t("dashboard.taken_today"), val: data.medicines_taken_today, color: "#16A34A", bg: "var(--success-soft)", icon: icons.check },
    { label: t("dashboard.pending_doses"), val: data.pending_doses, color: "#F59E0B", bg: "var(--warning-soft)", icon: icons.clock },
    { label: t("dashboard.overdue_doses"), val: data.overdue_doses, color: "#EF4444", bg: "var(--danger-soft)", icon: icons.alert },
    { label: t("dashboard.low_stock"), val: data.low_stock_medicines, color: "#D97706", bg: "var(--warning-soft)", icon: icons.stock },
    { label: t("dashboard.adherence"), val: adhText, color: "#0D9488", bg: "var(--primary-soft)", icon: icons.reports, sub: data.adherence_denominator_label },
  ];

  const timelineRows = (data.today_timeline || []).length
    ? data.today_timeline
        .map((dose) => {
          const canAct = !["Taken", "Skipped", "Missed", "Cancelled"].includes(dose.status);
          return `
            <div class="timeline-item">
              <div style="display:flex;align-items:center;gap:14px;min-width:220px;flex:1">
                <div style="font-size:1.15rem;font-weight:800;color:var(--primary);min-width:64px">${escapeHtml(dose.local_time)}</div>
                <div>
                  <div style="font-weight:700;font-size:1.05rem">${escapeHtml(dose.medicine_name)}</div>
                  <div style="color:var(--text-muted);font-size:0.9rem">
                    ${escapeHtml(dose.dosage)} • ${escapeHtml(dose.instructions)} • <strong>${escapeHtml(dose.patient_name)}</strong>
                  </div>
                </div>
              </div>
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                <span class="badge badge-${escapeHtml(dose.status)}">${escapeHtml(t(`status.${dose.status}`, dose.status))}</span>
                ${
                  canAct
                    ? `
                  <button class="btn btn-success btn-sm dose-take-btn" data-id="${escapeHtml(dose.id)}">${icons.check} ${escapeHtml(t("actions.mark_taken"))}</button>
                  <button class="btn btn-secondary btn-sm dose-snooze-btn" data-id="${escapeHtml(dose.id)}">${escapeHtml(t("actions.snooze_5"))}</button>
                  <button class="btn btn-outline btn-sm dose-skip-btn" data-id="${escapeHtml(dose.id)}">${escapeHtml(t("actions.skip"))}</button>
                `
                    : ""
                }
              </div>
            </div>
          `;
        })
        .join("")
    : `<div class="empty-state"><h3>No Medicines Scheduled Today</h3><p>Add a medicine or switch patient profile to view today's timeline.</p></div>`;

  return `
    <div class="hero-banner">
      <div style="flex:1;min-width:240px">
        <div style="font-size:0.88rem;opacity:0.9;margin-bottom:4px" id="live-clock-line">
          Local Time (${escapeHtml(data.timezone || "Asia/Kolkata")}): <strong id="live-clock-val">--</strong>
        </div>
        <div style="font-size:0.85rem;text-transform:uppercase;letter-spacing:0.06em;opacity:0.85">${escapeHtml(t("dashboard.next_medicine"))}</div>
        ${
          nextMed
            ? `
          <h3 style="margin:6px 0 4px;font-size:1.55rem">${escapeHtml(nextMed.medicine_name)} — ${escapeHtml(nextMed.dosage)}</h3>
          <div style="opacity:0.92">${escapeHtml(nextMed.local_date)} at <strong>${escapeHtml(nextMed.local_time)}</strong> • ${escapeHtml(nextMed.instructions)} (${escapeHtml(nextMed.patient_name)})</div>
        `
            : `<h3 style="margin:6px 0 4px;font-size:1.4rem">${escapeHtml(t("dashboard.no_upcoming"))}</h3>`
        }
      </div>
      <div class="countdown-box">
        <div style="font-size:0.8rem;opacity:0.88">${escapeHtml(t("dashboard.countdown"))}</div>
        <div class="countdown-time" id="next-countdown-val">${nextMed ? formatCountdown(countdownSeconds) : "00:00:00"}</div>
      </div>
    </div>

    ${
      (data.low_stock_items || []).length > 0
        ? `
      <div class="alert alert-warning">
        ${icons.alert}
        <div>
          <strong>Refill Needed:</strong> ${data.low_stock_items.map((i) => `${escapeHtml(i.medicine_name)} (${i.stock} ${escapeHtml(i.stock_unit)} left)`).join(" • ")}
        </div>
      </div>
    `
        : ""
    }

    <div class="grid grid-4" style="margin-bottom:20px">
      ${stats
        .map(
          (st) => `
        <div class="card stat-card" title="${escapeHtml(st.sub || "")}">
          <div>
            <div class="stat-label">${escapeHtml(st.label)}</div>
            <div class="stat-value" style="color:${st.color}">${escapeHtml(st.val)}</div>
            ${st.sub ? `<div style="font-size:0.75rem;color:var(--text-muted)">${escapeHtml(st.sub)}</div>` : ""}
          </div>
          <div class="stat-icon" style="background:${st.bg};color:${st.color}">${st.icon}</div>
        </div>
      `
        )
        .join("")}
    </div>

    <div class="grid grid-3" style="margin-bottom:20px">
      <div class="card">
        <div class="card-header"><h3 class="card-title">${escapeHtml(t("dashboard.weekly_chart"))}</h3></div>
        ${renderWeeklyBarChart(data.weekly_adherence_chart)}
      </div>
      <div class="card">
        <div class="card-header"><h3 class="card-title">${escapeHtml(t("dashboard.monthly_chart"))}</h3></div>
        ${renderMonthlyLineChart(data.monthly_adherence_chart)}
      </div>
      <div class="card">
        <div class="card-header"><h3 class="card-title">${escapeHtml(t("dashboard.doughnut_chart"))}</h3></div>
        ${renderDoughnutChart(data.doughnut_chart)}
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">${escapeHtml(t("dashboard.today_timeline"))}</h3>
        <button class="btn btn-primary btn-sm" id="dash-add-med-btn">${icons.plus} ${escapeHtml(t("actions.add_medicine"))}</button>
      </div>
      ${timelineRows}
    </div>
  `;
}

export function bindDashboardEvents(handlers) {
  const addBtn = document.getElementById("dash-add-med-btn");
  if (addBtn) addBtn.onclick = handlers.onAddMedicine;

  document.querySelectorAll(".dose-take-btn").forEach((b) => {
    b.onclick = () => handlers.onTakeDose(b.dataset.id);
  });
  document.querySelectorAll(".dose-snooze-btn").forEach((b) => {
    b.onclick = () => handlers.onSnoozeDose(b.dataset.id, 5);
  });
  document.querySelectorAll(".dose-skip-btn").forEach((b) => {
    b.onclick = () => handlers.onSkipDose(b.dataset.id);
  });
}
