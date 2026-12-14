// Shared UI layout, navigation sidebar, confirmation dialogs, toasts, and reminder popup
import { icons } from "./icons.js";
import { getLang, t } from "../services/i18n.js";

export function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 4200);
}

export function showConfirmDialog({ title, message, confirmText = "Confirm", danger = false, onConfirm }) {
  const root = document.getElementById("modal-root");
  if (!root) return;
  root.innerHTML = `
    <div class="modal-backdrop" id="confirm-backdrop">
      <div class="modal" style="max-width:440px" role="dialog" aria-modal="true">
        <h2 style="margin:0 0 10px">${escapeHtml(title)}</h2>
        <p style="color:var(--text-muted);margin:0 0 22px">${escapeHtml(message)}</p>
        <div style="display:flex;gap:10px;justify-content:flex-end;flex-wrap:wrap">
          <button class="btn btn-outline" id="confirm-cancel-btn">${escapeHtml(t("actions.cancel"))}</button>
          <button class="btn ${danger ? "btn-danger" : "btn-primary"}" id="confirm-ok-btn">${escapeHtml(confirmText)}</button>
        </div>
      </div>
    </div>
  `;
  const close = () => { root.innerHTML = ""; };
  document.getElementById("confirm-cancel-btn").onclick = close;
  document.getElementById("confirm-backdrop").onclick = (e) => {
    if (e.target.id === "confirm-backdrop") close();
  };
  document.getElementById("confirm-ok-btn").onclick = async () => {
    close();
    await onConfirm();
  };
}

export function renderReminderPopup(dose, handlers) {
  const root = document.getElementById("reminder-root");
  if (!root) return;
  if (!dose) {
    root.innerHTML = "";
    return;
  }

  root.innerHTML = `
    <div class="modal-backdrop" role="alertdialog" aria-modal="true" aria-labelledby="rem-title">
      <div class="modal reminder-modal">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px">
          <span class="badge badge-${escapeHtml(dose.status)}">${escapeHtml(t(`status.${dose.status}`, dose.status))}</span>
          <strong style="color:var(--primary)">${escapeHtml(dose.local_time || "")}</strong>
        </div>
        <h2 id="rem-title" style="margin:0 0 6px;font-size:1.5rem">${escapeHtml(t("safety.reminder_headline"))}</h2>
        <p style="margin:0 0 16px;color:var(--text-muted)">
          Patient: <strong>${escapeHtml(dose.patient_name || "Patient")}</strong>
        </p>

        <div class="card" style="background:var(--surface-alt);margin-bottom:16px">
          <div style="font-size:1.35rem;font-weight:800;color:var(--primary);margin-bottom:6px">${escapeHtml(dose.medicine_name)}</div>
          <div><strong>Prescribed Dosage:</strong> ${escapeHtml(dose.dosage)}</div>
          <div><strong>Instructions:</strong> ${escapeHtml(dose.instructions || "As prescribed")}</div>
          <div><strong>Scheduled Time:</strong> ${escapeHtml(dose.local_date)} ${escapeHtml(dose.local_time)}</div>
        </div>

        <div class="alert alert-warning" style="font-size:0.88rem">
          ${icons.alert}
          <span>${escapeHtml(t("safety.no_double_dose"))}</span>
        </div>

        <div style="display:grid;grid-template-columns:1fr;gap:10px;margin-bottom:12px">
          <button class="btn btn-success btn-lg" id="popup-take-btn">${icons.check} ${escapeHtml(t("actions.mark_taken"))}</button>
        </div>

        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:12px">
          <button class="btn btn-secondary btn-sm" id="popup-snz-5">${escapeHtml(t("actions.snooze_5"))}</button>
          <button class="btn btn-secondary btn-sm" id="popup-snz-10">${escapeHtml(t("actions.snooze_10"))}</button>
          <button class="btn btn-secondary btn-sm" id="popup-snz-15">${escapeHtml(t("actions.snooze_15"))}</button>
        </div>

        <div style="display:flex;gap:10px;justify-content:space-between;flex-wrap:wrap">
          <button class="btn btn-outline" id="popup-skip-btn" style="flex:1">${escapeHtml(t("actions.skip"))}</button>
          <button class="btn btn-outline" id="popup-dismiss-btn" style="flex:1">${escapeHtml(t("actions.dismiss"))}</button>
        </div>
      </div>
    </div>
  `;

  document.getElementById("popup-take-btn").onclick = () => handlers.onTake(dose.id);
  document.getElementById("popup-snz-5").onclick = () => handlers.onSnooze(dose.id, 5);
  document.getElementById("popup-snz-10").onclick = () => handlers.onSnooze(dose.id, 10);
  document.getElementById("popup-snz-15").onclick = () => handlers.onSnooze(dose.id, 15);
  document.getElementById("popup-skip-btn").onclick = () => handlers.onSkip(dose.id);
  document.getElementById("popup-dismiss-btn").onclick = () => handlers.onDismiss(dose.id);
}

const NAV_ITEMS = [
  { id: "dashboard", key: "nav.dashboard", icon: icons.dashboard },
  { id: "medicines", key: "nav.medicines", icon: icons.pill },
  { id: "schedule", key: "nav.schedule", icon: icons.calendar },
  { id: "reminders", key: "nav.reminders", icon: icons.bell },
  { id: "history", key: "nav.history", icon: icons.history },
  { id: "stock", key: "nav.stock", icon: icons.stock },
  { id: "health_records", key: "nav.health_records", icon: icons.heart },
  { id: "reports", key: "nav.reports", icon: icons.reports },
  { id: "patients", key: "nav.patients", icon: icons.users },
  { id: "settings", key: "nav.settings", icon: icons.settings },
];

export function renderShell(state, contentHtml, handlers) {
  const app = document.getElementById("app");
  const lang = getLang();
  const user = state.user || {};
  const initials = (user.full_name || "U")
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  const patientOptions = [
    `<option value="" ${!state.activePatientId ? "selected" : ""}>${escapeHtml(t("actions.all_patients"))}</option>`,
    ...(state.patients || []).map(
      (p) =>
        `<option value="${escapeHtml(p.id)}" ${state.activePatientId === p.id ? "selected" : ""}>${escapeHtml(p.name)} (${escapeHtml(p.relationship)})</option>`
    ),
  ].join("");

  const currentNav = NAV_ITEMS.find((n) => n.id === state.route);
  const pageTitle = currentNav ? t(currentNav.key) : t("nav.dashboard");
  const dueBadgeCount = state.dueCount || 0;

  app.innerHTML = `
    <div class="shell">
      <div class="sidebar-overlay ${state.mobileNavOpen ? "open" : ""}" id="sidebar-overlay"></div>
      <aside class="sidebar ${state.sidebarCollapsed ? "collapsed" : ""} ${state.mobileNavOpen ? "open" : ""}" id="sidebar">
        <div class="sidebar-header">
          <div class="brand">
            <div class="brand-logo">${icons.logo}</div>
            <div class="brand-text">
              <h1>${escapeHtml(t("app_name"))}</h1>
              <span>${escapeHtml(t("app_tagline"))}</span>
            </div>
          </div>
          <button class="icon-btn" id="collapse-sidebar-btn" title="Toggle sidebar">${icons.menu}</button>
        </div>

        <nav class="sidebar-nav" aria-label="Main navigation">
          ${NAV_ITEMS.map((item) => {
            const active = state.route === item.id ? "active" : "";
            const badge = item.id === "reminders" && dueBadgeCount > 0 ? `<span class="nav-badge">${dueBadgeCount}</span>` : "";
            return `
              <button class="nav-item ${active}" data-route="${item.id}">
                ${item.icon}
                <span class="nav-label">${escapeHtml(t(item.key))}</span>
                ${badge}
              </button>
            `;
          }).join("")}
          <button class="nav-item danger" id="sidebar-logout-btn">
            ${icons.logout}
            <span class="nav-label">${escapeHtml(t("nav.logout"))}</span>
          </button>
        </nav>

        <div class="sidebar-footer">
          <div class="user-card">
            <div class="avatar">${escapeHtml(initials)}</div>
            <div class="user-meta">
              <strong>${escapeHtml(user.full_name || "User")}</strong>
              <span>${escapeHtml(user.email || "")}</span>
            </div>
          </div>
        </div>
      </aside>

      <div class="main-area">
        <header class="topbar">
          <div class="topbar-left">
            <button class="icon-btn mobile-only" id="mobile-menu-btn" aria-label="Open menu">${icons.menu}</button>
            <h2 class="page-title">${escapeHtml(pageTitle)}</h2>
          </div>

          <div class="topbar-right">
            <select class="select" id="patient-switcher" style="width:auto;min-width:190px;min-height:40px" aria-label="Select patient profile">
              ${patientOptions}
            </select>
            <button class="btn btn-outline btn-sm" id="lang-toggle-btn" title="Switch language">
              ${lang === "en" ? "தமிழ்" : "EN"}
            </button>
            <button class="icon-btn" id="theme-toggle-btn" title="Toggle light/dark mode">
              ${state.theme === "Dark" ? icons.sun : icons.moon}
            </button>
            <button class="icon-btn" id="top-bell-btn" title="Active reminders">
              ${icons.bell}
              ${dueBadgeCount > 0 ? `<span style="position:absolute;top:-4px;right:-4px;background:var(--danger);color:#fff;font-size:11px;font-weight:800;padding:1px 6px;border-radius:999px">${dueBadgeCount}</span>` : ""}
            </button>
          </div>
        </header>

        <main class="content">
          ${state.loading ? `<div class="alert alert-info"><span class="spinner spinner-sm"></span><span>Syncing latest data from MongoDB…</span></div>` : ""}
          ${contentHtml}
        </main>
      </div>
    </div>
  `;

  document.getElementById("collapse-sidebar-btn").onclick = handlers.onToggleCollapse;
  document.getElementById("mobile-menu-btn").onclick = handlers.onToggleMobileNav;
  document.getElementById("sidebar-overlay").onclick = handlers.onCloseMobileNav;
  document.getElementById("sidebar-logout-btn").onclick = handlers.onLogout;
  document.getElementById("patient-switcher").onchange = (e) => handlers.onSelectPatient(e.target.value);
  document.getElementById("lang-toggle-btn").onclick = handlers.onToggleLang;
  document.getElementById("theme-toggle-btn").onclick = handlers.onToggleTheme;
  document.getElementById("top-bell-btn").onclick = () => handlers.onNavigate("reminders");

  document.querySelectorAll(".nav-item[data-route]").forEach((btn) => {
    btn.onclick = () => handlers.onNavigate(btn.dataset.route);
  });
}
