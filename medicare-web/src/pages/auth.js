// Login & Registration Screens
import { icons } from "../components/icons.js";
import { escapeHtml, showToast } from "../components/layout.js";
import { api, getRememberedEmail, setRememberedEmail } from "../services/api.js";
import { getLang, t } from "../services/i18n.js";

export function renderAuthPage(mode, handlers) {
  const app = document.getElementById("app");
  const isRegister = mode === "register";
  const remembered = getRememberedEmail();
  const lang = getLang();

  app.innerHTML = `
    <div class="auth-page">
      <section class="auth-hero">
        <div>
          <div style="display:flex;align-items:center;gap:12px">
            <div class="brand-logo" style="background:rgba(255,255,255,0.2)">${icons.logo}</div>
            <div>
              <strong style="font-size:1.3rem">${escapeHtml(t("app_name"))}</strong>
              <div style="font-size:0.85rem;opacity:0.85">${escapeHtml(t("app_tagline"))}</div>
            </div>
          </div>
          <h2>Smart Medication Care for Every Family</h2>
          <p style="font-size:1.05rem;opacity:0.9;max-width:460px">
            Track daily prescriptions, receive timely voice and visual reminders in English or Tamil, manage family profiles, monitor medicine stock, and export adherence reports.
          </p>
        </div>

        <div style="display:grid;gap:12px;max-width:440px;font-size:0.95rem;opacity:0.92">
          <div>✓ Real-time MongoDB persistence & family isolation</div>
          <div>✓ Accessible elderly-friendly large buttons & voice alerts</div>
          <div>✓ Automatic stock deduction & low-stock refill warnings</div>
          <div>✓ Daily, weekly & monthly PDF, Excel & CSV reports</div>
        </div>
      </section>

      <section class="auth-panel">
        <div class="auth-card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
            <div style="display:flex;align-items:center;gap:8px">
              <div class="brand-logo" style="width:36px;height:36px">${icons.logo}</div>
              <strong>${escapeHtml(t("app_name"))}</strong>
            </div>
            <button type="button" class="btn btn-outline btn-sm" id="auth-lang-btn">${lang === "en" ? "தமிழ்" : "English"}</button>
          </div>

          <h2 style="margin:0 0 6px">${escapeHtml(t(isRegister ? "auth.register_title" : "auth.login_title"))}</h2>
          <p style="color:var(--text-muted);margin:0 0 20px">${escapeHtml(t(isRegister ? "auth.register_sub" : "auth.login_sub"))}</p>

          <div id="auth-error-box"></div>

          <form id="auth-form">
            ${
              isRegister
                ? `
              <div class="field">
                <label for="auth-name">${escapeHtml(t("auth.full_name"))} *</label>
                <input class="input" id="auth-name" required minlength="2" placeholder="e.g., Arjun Kumar" />
              </div>
            `
                : ""
            }

            <div class="field">
              <label for="auth-email">${escapeHtml(t("auth.email"))} *</label>
              <input class="input" id="auth-email" type="email" required value="${!isRegister ? escapeHtml(remembered) : ""}" placeholder="name@example.com" />
            </div>

            ${
              isRegister
                ? `
              <div class="field">
                <label for="auth-phone">${escapeHtml(t("auth.phone"))} *</label>
                <input class="input" id="auth-phone" type="tel" required placeholder="+91 98765 43210" />
              </div>
            `
                : ""
            }

            <div class="field">
              <label for="auth-password">${escapeHtml(t("auth.password"))} *</label>
              <div class="input-group">
                <input class="input" id="auth-password" type="password" required minlength="${isRegister ? 8 : 1}" placeholder="${isRegister ? "Min 8 chars (letter + number)" : "Enter your password"}" />
                <button type="button" class="input-addon" id="toggle-pw-btn" aria-label="Show password">${icons.eye}</button>
              </div>
            </div>

            ${
              isRegister
                ? `
              <div class="field">
                <label for="auth-confirm-password">${escapeHtml(t("auth.confirm_password"))} *</label>
                <div class="input-group">
                  <input class="input" id="auth-confirm-password" type="password" required minlength="8" placeholder="Re-enter password" />
                  <button type="button" class="input-addon" id="toggle-cpw-btn" aria-label="Show confirm password">${icons.eye}</button>
                </div>
              </div>
            `
                : `
              <label style="display:flex;align-items:center;gap:8px;margin-bottom:16px;cursor:pointer;font-size:0.92rem">
                <input type="checkbox" id="remember-email-chk" ${remembered ? "checked" : ""} />
                <span>${escapeHtml(t("auth.remember_email"))}</span>
              </label>
            `
            }

            <button type="submit" class="btn btn-primary btn-lg" id="auth-submit-btn" style="width:100%">
              ${escapeHtml(t(isRegister ? "auth.create_account" : "auth.sign_in"))}
            </button>
          </form>

          <p style="text-align:center;margin:16px 0 10px">
            <a href="#" id="auth-switch-link" style="font-weight:700">
              ${escapeHtml(t(isRegister ? "auth.switch_to_login" : "auth.switch_to_register"))}
            </a>
          </p>

          <p style="font-size:0.82rem;color:var(--text-muted);text-align:center;margin:0">
            ${escapeHtml(t("auth.no_reset_note"))}
          </p>
        </div>
      </section>
    </div>
  `;

  document.getElementById("auth-lang-btn").onclick = handlers.onToggleLang;
  document.getElementById("auth-switch-link").onclick = (e) => {
    e.preventDefault();
    handlers.onSwitchMode(isRegister ? "login" : "register");
  };

  const wirePwToggle = (btnId, inputId) => {
    const btn = document.getElementById(btnId);
    const inp = document.getElementById(inputId);
    if (!btn || !inp) return;
    btn.onclick = () => {
      const show = inp.type === "password";
      inp.type = show ? "text" : "password";
      btn.innerHTML = show ? icons.eyeOff : icons.eye;
    };
  };
  wirePwToggle("toggle-pw-btn", "auth-password");
  wirePwToggle("toggle-cpw-btn", "auth-confirm-password");

  document.getElementById("auth-form").onsubmit = async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("auth-error-box");
    const submitBtn = document.getElementById("auth-submit-btn");
    errBox.innerHTML = "";

    const email = document.getElementById("auth-email").value.trim();
    const password = document.getElementById("auth-password").value;

    submitBtn.disabled = true;
    try {
      let res;
      if (isRegister) {
        const full_name = document.getElementById("auth-name").value.trim();
        const phone = document.getElementById("auth-phone").value.trim();
        const confirm_password = document.getElementById("auth-confirm-password").value;
        if (password !== confirm_password) {
          throw new Error("Password and confirm password do not match.");
        }
        res = await api.register({ full_name, email, phone, password, confirm_password });
        showToast("Welcome to MediCare!", "success");
      } else {
        const remember = document.getElementById("remember-email-chk").checked;
        setRememberedEmail(remember ? email : "");
        res = await api.login({ email, password });
        showToast("Signed in successfully.", "success");
      }
      await handlers.onAuthSuccess(res);
    } catch (err) {
      errBox.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message)}</div>`;
      submitBtn.disabled = false;
    }
  };
}
