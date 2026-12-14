// Medicine Stock Inventory & Transactions Page
import { icons } from "../components/icons.js";
import { escapeHtml, showToast } from "../components/layout.js";
import { t } from "../services/i18n.js";

export function renderStockView({ items = [], transactions = [] }) {
  const lowOrOut = items.filter((i) => i.is_low_stock || i.is_out_of_stock);

  const alertHtml = lowOrOut.length
    ? `
      <div class="alert alert-danger">
        ${icons.alert}
        <div>
          <strong>Low / Out-of-Stock Refill Alerts:</strong>
          ${lowOrOut
            .map((i) => `${escapeHtml(i.medicine_name)} (${i.stock} ${escapeHtml(i.stock_unit)} remaining)`)
            .join(" • ")}
        </div>
      </div>
    `
    : "";

  const cards = items.length
    ? items
        .map((item) => {
          const badge = item.is_out_of_stock
            ? `<span class="badge badge-Overdue">Out of Stock</span>`
            : item.is_low_stock
            ? `<span class="badge badge-Due">Low Stock</span>`
            : `<span class="badge badge-Taken">Healthy Stock</span>`;
          return `
            <div class="card">
              <div class="card-header" style="margin-bottom:10px">
                <div>
                  <h3 class="card-title">${escapeHtml(item.medicine_name)}</h3>
                  <div style="font-size:0.86rem;color:var(--text-muted)">${escapeHtml(item.medicine_type)} • ${escapeHtml(item.dosage)}</div>
                </div>
                ${badge}
              </div>
              <div style="display:grid;gap:6px;margin-bottom:14px;font-size:0.95rem">
                <div><strong>Available Stock:</strong> ${item.stock} ${escapeHtml(item.stock_unit)}</div>
                <div><strong>Consumed / Dose:</strong> ${item.quantity_per_dose} ${escapeHtml(item.stock_unit)}</div>
                <div><strong>Low-Stock Threshold:</strong> ${item.low_stock_threshold} ${escapeHtml(item.stock_unit)}</div>
                <div><strong>Estimated Remaining Days:</strong> ${item.estimated_remaining_days !== null ? `~${item.estimated_remaining_days} days` : "N/A"}</div>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <button class="btn btn-primary btn-sm stk-refill-btn" data-id="${escapeHtml(item.medicine_id)}" data-name="${escapeHtml(item.medicine_name)}" data-unit="${escapeHtml(item.stock_unit)}">
                  ${icons.plus} ${escapeHtml(t("actions.refill"))}
                </button>
                <button class="btn btn-outline btn-sm stk-adjust-btn" data-id="${escapeHtml(item.medicine_id)}" data-name="${escapeHtml(item.medicine_name)}" data-stock="${item.stock}">
                  ${escapeHtml(t("actions.adjust"))}
                </button>
              </div>
            </div>
          `;
        })
        .join("")
    : `<div class="card"><div class="empty-state"><h3>No Active Medicine Inventory</h3><p>Add medicines to begin automatic stock tracking.</p></div></div>`;

  const txRows = transactions.length
    ? transactions
        .map(
          (tx) => `
        <tr>
          <td>${escapeHtml(new Date(tx.created_at).toLocaleString())}</td>
          <td><strong>${escapeHtml(tx.medicine_name)}</strong></td>
          <td><span class="badge badge-${tx.transaction_type === "Consumption" ? "Due" : tx.transaction_type === "Refill" ? "Taken" : "Upcoming"}">${escapeHtml(tx.transaction_type)}</span></td>
          <td>${tx.quantity}</td>
          <td>${tx.previous_stock} → <strong>${tx.remaining_stock}</strong></td>
          <td>${escapeHtml(tx.notes || "—")}</td>
        </tr>
      `
        )
        .join("")
    : `<tr><td colspan="6"><div class="empty-state"><p>No stock transactions recorded yet.</p></div></td></tr>`;

  return `
    ${alertHtml}
    <div class="grid grid-3" style="margin-bottom:20px">${cards}</div>
    <div class="card">
      <div class="card-header"><h3 class="card-title">Stock Transaction History</h3></div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Medicine</th>
              <th>Type</th>
              <th>Quantity</th>
              <th>Stock Change</th>
              <th>Notes</th>
            </tr>
          </thead>
          <tbody>${txRows}</tbody>
        </table>
      </div>
    </div>
  `;
}

export function bindStockEvents(handlers) {
  const root = document.getElementById("modal-root");

  document.querySelectorAll(".stk-refill-btn").forEach((btn) => {
    btn.onclick = () => {
      const { id, name, unit } = btn.dataset;
      root.innerHTML = `
        <div class="modal-backdrop">
          <div class="modal" style="max-width:440px">
            <h2 style="margin:0 0 12px">Add Refill – ${escapeHtml(name)}</h2>
            <form id="refill-form">
              <div class="field">
                <label>Quantity to Add (${escapeHtml(unit)}) *</label>
                <input class="input" type="number" id="rf-qty" step="0.5" min="0.5" required value="30" />
              </div>
              <div class="field">
                <label>Notes</label>
                <input class="input" id="rf-notes" value="Pharmacy refill" />
              </div>
              <div style="display:flex;gap:10px;justify-content:flex-end">
                <button type="button" class="btn btn-outline" id="rf-cancel">Cancel</button>
                <button type="submit" class="btn btn-primary">Save Refill</button>
              </div>
            </form>
          </div>
        </div>
      `;
      document.getElementById("rf-cancel").onclick = () => (root.innerHTML = "");
      document.getElementById("refill-form").onsubmit = async (e) => {
        e.preventDefault();
        try {
          await handlers.onRefill(id, Number(document.getElementById("rf-qty").value), document.getElementById("rf-notes").value);
          root.innerHTML = "";
        } catch (err) {
          showToast(err.message, "danger");
        }
      };
    };
  });

  document.querySelectorAll(".stk-adjust-btn").forEach((btn) => {
    btn.onclick = () => {
      const { id, name, stock } = btn.dataset;
      root.innerHTML = `
        <div class="modal-backdrop">
          <div class="modal" style="max-width:440px">
            <h2 style="margin:0 0 12px">Adjust Stock – ${escapeHtml(name)}</h2>
            <form id="adjust-form">
              <div class="field">
                <label>New Stock Count (>= 0) *</label>
                <input class="input" type="number" id="adj-val" step="0.5" min="0" required value="${escapeHtml(stock)}" />
              </div>
              <div class="field">
                <label>Reason</label>
                <input class="input" id="adj-reason" value="Physical count adjustment" />
              </div>
              <div style="display:flex;gap:10px;justify-content:flex-end">
                <button type="button" class="btn btn-outline" id="adj-cancel">Cancel</button>
                <button type="submit" class="btn btn-primary">Update Stock</button>
              </div>
            </form>
          </div>
        </div>
      `;
      document.getElementById("adj-cancel").onclick = () => (root.innerHTML = "");
      document.getElementById("adjust-form").onsubmit = async (e) => {
        e.preventDefault();
        try {
          await handlers.onAdjust(id, Number(document.getElementById("adj-val").value), document.getElementById("adj-reason").value);
          root.innerHTML = "";
        } catch (err) {
          showToast(err.message, "danger");
        }
      };
    };
  });
}
