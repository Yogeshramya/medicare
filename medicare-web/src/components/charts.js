// Interactive SVG Charts for Dashboard & Health Records
export function renderWeeklyBarChart(points = []) {
  if (!points.length) {
    return `<div class="empty-state"><p>No adherence history recorded yet.</p></div>`;
  }
  const w = 460;
  const h = 210;
  const padL = 36;
  const padB = 30;
  const padT = 16;
  const chartH = h - padT - padB;
  const slotW = (w - padL - 12) / points.length;
  const barW = Math.min(34, slotW * 0.56);

  const gridLines = [0, 25, 50, 75, 100]
    .map((pct) => {
      const y = padT + chartH - (pct / 100) * chartH;
      return `
        <line x1="${padL}" y1="${y}" x2="${w - 8}" y2="${y}" stroke="var(--border)" stroke-dasharray="3 3" />
        <text x="${padL - 6}" y="${y + 4}" text-anchor="end" font-size="10" fill="var(--text-muted)">${pct}%</text>
      `;
    })
    .join("");

  const bars = points
    .map((pt, idx) => {
      const pct = pt.adherence_percentage === null ? 0 : pt.adherence_percentage;
      const barH = (pct / 100) * chartH;
      const x = padL + idx * slotW + (slotW - barW) / 2;
      const y = padT + chartH - barH;
      const fill = pt.adherence_percentage === null
        ? "var(--border)"
        : pct >= 80
        ? "#0D9488"
        : pct >= 50
        ? "#F59E0B"
        : "#EF4444";
      const displayVal = pt.adherence_percentage === null ? "N/A" : `${pct}%`;

      return `
        <g>
          <title>${pt.date}: ${displayVal} (${pt.taken}/${pt.completed} completed)</title>
          <rect x="${x}" y="${pt.adherence_percentage === null ? padT + chartH - 4 : y}" width="${barW}" height="${pt.adherence_percentage === null ? 4 : Math.max(4, barH)}" rx="6" fill="${fill}" />
          <text x="${x + barW / 2}" y="${h - 10}" text-anchor="middle" font-size="11" fill="var(--text-muted)">${pt.label}</text>
        </g>
      `;
    })
    .join("");

  return `<svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto;display:block" role="img" aria-label="Weekly adherence chart">${gridLines}${bars}</svg>`;
}

export function renderMonthlyLineChart(points = []) {
  const valid = points.map((p, idx) => ({ ...p, idx })).filter((p) => p.adherence_percentage !== null);
  if (!valid.length) {
    return `<div class="empty-state"><p>Not enough completed doses in the last 30 days to plot a trend.</p></div>`;
  }
  const w = 520;
  const h = 210;
  const padL = 38;
  const padR = 14;
  const padT = 18;
  const padB = 30;
  const chartW = w - padL - padR;
  const chartH = h - padT - padB;
  const denom = Math.max(1, points.length - 1);

  const coords = valid.map((pt) => {
    const x = padL + (pt.idx / denom) * chartW;
    const y = padT + chartH - (pt.adherence_percentage / 100) * chartH;
    return { ...pt, x, y };
  });

  const pathD = coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(" ");
  const areaD = `${pathD} L ${coords[coords.length - 1].x.toFixed(1)} ${(padT + chartH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(padT + chartH).toFixed(1)} Z`;

  const gridLines = [0, 50, 100]
    .map((pct) => {
      const y = padT + chartH - (pct / 100) * chartH;
      return `
        <line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="var(--border)" stroke-dasharray="3 3" />
        <text x="${padL - 6}" y="${y + 4}" text-anchor="end" font-size="10" fill="var(--text-muted)">${pct}%</text>
      `;
    })
    .join("");

  const dots = coords
    .map(
      (c) => `<circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="4" fill="#0D9488" stroke="var(--card)" stroke-width="2"><title>${c.date}: ${c.adherence_percentage}% (${c.taken}/${c.completed})</title></circle>`
    )
    .join("");

  const startLabel = points[0]?.label || "";
  const midLabel = points[Math.floor(points.length / 2)]?.label || "";
  const endLabel = points[points.length - 1]?.label || "";

  return `
    <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto;display:block" role="img" aria-label="Monthly adherence trend">
      <defs>
        <linearGradient id="medicareArea" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#14B8A6" stop-opacity="0.32" />
          <stop offset="100%" stop-color="#14B8A6" stop-opacity="0.02" />
        </linearGradient>
      </defs>
      ${gridLines}
      <path d="${areaD}" fill="url(#medicareArea)" />
      <path d="${pathD}" fill="none" stroke="#0D9488" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" />
      ${dots}
      <text x="${padL}" y="${h - 8}" font-size="10" fill="var(--text-muted)">${startLabel}</text>
      <text x="${padL + chartW / 2}" y="${h - 8}" text-anchor="middle" font-size="10" fill="var(--text-muted)">${midLabel}</text>
      <text x="${w - padR}" y="${h - 8}" text-anchor="end" font-size="10" fill="var(--text-muted)">${endLabel}</text>
    </svg>
  `;
}

export function renderDoughnutChart(data = { taken: 0, missed: 0, skipped: 0, pending: 0 }) {
  const segments = [
    { key: "Taken", value: data.taken || 0, color: "#16A34A" },
    { key: "Missed", value: data.missed || 0, color: "#EF4444" },
    { key: "Skipped", value: data.skipped || 0, color: "#64748B" },
    { key: "Pending", value: data.pending || 0, color: "#F59E0B" },
  ];
  const total = segments.reduce((acc, s) => acc + s.value, 0);
  if (total === 0) {
    return `<div class="empty-state"><p>No scheduled doses in the last 7 days.</p></div>`;
  }

  const r = 60;
  const c = 2 * Math.PI * r;
  let offset = 0;

  const circles = segments
    .filter((s) => s.value > 0)
    .map((s) => {
      const len = (s.value / total) * c;
      const el = `<circle cx="90" cy="90" r="${r}" fill="transparent" stroke="${s.color}" stroke-width="22" stroke-dasharray="${len.toFixed(2)} ${(c - len).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 90 90)"><title>${s.key}: ${s.value}</title></circle>`;
      offset += len;
      return el;
    })
    .join("");

  const legend = segments
    .map(
      (s) => `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:0.9rem;margin-bottom:6px">
        <span style="display:flex;align-items:center;gap:8px">
          <span style="width:12px;height:12px;border-radius:4px;background:${s.color};display:inline-block"></span>
          ${s.key}
        </span>
        <strong>${s.value}</strong>
      </div>
    `
    )
    .join("");

  return `
    <div style="display:flex;align-items:center;justify-content:center;gap:24px;flex-wrap:wrap">
      <svg width="180" height="180" viewBox="0 0 180 180" role="img" aria-label="Taken vs missed doughnut">
        <circle cx="90" cy="90" r="${r}" fill="transparent" stroke="var(--border)" stroke-width="22" />
        ${circles}
        <text x="90" y="86" text-anchor="middle" font-size="22" font-weight="800" fill="var(--text)">${total}</text>
        <text x="90" y="106" text-anchor="middle" font-size="11" fill="var(--text-muted)">Total Doses</text>
      </svg>
      <div style="min-width:140px;flex:1;max-width:210px">${legend}</div>
    </div>
  `;
}

export function renderHealthTrendChart(records = [], recordType = "Blood Pressure") {
  const ordered = [...records].reverse();
  if (ordered.length < 2) {
    return `<div class="empty-state"><p>Add at least 2 ${recordType} entries to view a trend chart.</p></div>`;
  }

  const w = 540;
  const h = 210;
  const padL = 44;
  const padR = 16;
  const padT = 18;
  const padB = 30;
  const chartW = w - padL - padR;
  const chartH = h - padT - padB;

  const isBP = recordType === "Blood Pressure";
  const seriesA = ordered.map((r) => Number(isBP ? r.values?.systolic : r.values?.value));
  const seriesB = isBP ? ordered.map((r) => Number(r.values?.diastolic)) : [];
  const allVals = [...seriesA, ...seriesB].filter((n) => Number.isFinite(n));
  const minV = Math.floor(Math.min(...allVals) * 0.92);
  const maxV = Math.ceil(Math.max(...allVals) * 1.06) || minV + 10;
  const span = Math.max(1, maxV - minV);

  const plot = (vals, color, label) => {
    const pts = vals.map((v, idx) => {
      const x = padL + (idx / Math.max(1, vals.length - 1)) * chartW;
      const y = padT + chartH - ((v - minV) / span) * chartH;
      return { x, y, v, date: ordered[idx].recorded_at?.slice(0, 10) || "" };
    });
    const d = pts.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");
    const dots = pts
      .map((p) => `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="4" fill="${color}"><title>${label} (${p.date}): ${p.v}</title></circle>`)
      .join("");
    return `<path d="${d}" fill="none" stroke="${color}" stroke-width="2.6" stroke-linecap="round" />${dots}`;
  };

  return `
    <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto;display:block">
      <line x1="${padL}" y1="${padT}" x2="${w - padR}" y2="${padT}" stroke="var(--border)" stroke-dasharray="3 3" />
      <line x1="${padL}" y1="${padT + chartH}" x2="${w - padR}" y2="${padT + chartH}" stroke="var(--border)" />
      <text x="${padL - 6}" y="${padT + 4}" text-anchor="end" font-size="10" fill="var(--text-muted)">${maxV}</text>
      <text x="${padL - 6}" y="${padT + chartH + 4}" text-anchor="end" font-size="10" fill="var(--text-muted)">${minV}</text>
      ${plot(seriesA, "#0D9488", isBP ? "Systolic" : recordType)}
      ${isBP ? plot(seriesB, "#F59E0B", "Diastolic") : ""}
    </svg>
  `;
}
