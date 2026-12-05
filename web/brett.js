// Gezeichnete Dartscheibe in echten Massen (mm) fuer Trefferbild und Online-Duell.
// Koordinaten wie bei der Erkennung: x nach rechts, y nach unten, Bull = (0, 0).
const BRETT_ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5];
function brettSvg(groesse, opt = {}) {
  const S = 200, k = groesse / (2 * S), c = groesse / 2;             // 200 mm Rand inkl. Zahlenring
  const p = (r, a) => [c + r * k * Math.sin(a * Math.PI / 180), c - r * k * Math.cos(a * Math.PI / 180)];
  const seg = (r0, r1, a0, a1, f) => { const [x0, y0] = p(r1, a0), [x1, y1] = p(r1, a1), [x2, y2] = p(r0, a1), [x3, y3] = p(r0, a0);
    return `<path d="M${x0.toFixed(1)} ${y0.toFixed(1)} A${r1 * k} ${r1 * k} 0 0 1 ${x1.toFixed(1)} ${y1.toFixed(1)} L${x2.toFixed(1)} ${y2.toFixed(1)} A${r0 * k} ${r0 * k} 0 0 0 ${x3.toFixed(1)} ${y3.toFixed(1)} Z" fill="${f}"/>`; };
  const g = opt.gedimmt;
  let s = `<circle cx="${c}" cy="${c}" r="${S * k}" fill="#0B0F0D"/>`;
  BRETT_ORDER.forEach((z, i) => {
    const a0 = i * 18 - 9, a1 = a0 + 18, dk = i % 2 === 0;
    const f1 = g ? (dk ? '#121614' : '#1C211E') : (dk ? '#1A1F1C' : '#3A3F37');
    const f2 = g ? (dk ? '#2A2E2C' : '#232927') : (dk ? '#7A2E2E' : '#2E6B45');
    s += seg(15.9, 170, a0, a1, f1) + seg(162, 170, a0, a1, f2) + seg(99, 107, a0, a1, f2);
    const [tx, ty] = p(185, i * 18);
    s += `<text x="${tx.toFixed(0)}" y="${ty.toFixed(0)}" text-anchor="middle" dominant-baseline="central" font-family="Barlow Condensed, sans-serif" font-weight="700" font-size="${(22 * k).toFixed(0)}" fill="#C9D3CE">${z}</text>`;
  });
  s += `<circle cx="${c}" cy="${c}" r="${15.9 * k}" fill="${g ? '#2A2E2C' : '#2E6B45'}"/><circle cx="${c}" cy="${c}" r="${6.35 * k}" fill="${g ? '#333' : '#7A2E2E'}"/>`;
  return { svg: s, xy: (x, y) => [c + x * k, c + y * k], k };
}
// Heatmap: viele weiche Kreise uebereinander
function heatmapSvg(groesse, punkte) {
  const b = brettSvg(groesse, { gedimmt: true });
  const r = Math.max(7, 11 * b.k);
  const op = Math.min(0.75, 9 / Math.sqrt(Math.max(1, punkte.length)));
  const kreise = punkte.map(([x, y]) => { const [px, py] = b.xy(x, y); return `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="${r.toFixed(1)}" fill="url(#heiss)"/>`; }).join('');
  return `<svg role="img" aria-label="Trefferbild" width="${groesse}" height="${groesse}" viewBox="0 0 ${groesse} ${groesse}">
    <defs><radialGradient id="heiss"><stop offset="0" stop-color="#FF5A3C" stop-opacity="${op}"/><stop offset=".6" stop-color="#FFB547" stop-opacity="${op / 3}"/><stop offset="1" stop-color="#FFB547" stop-opacity="0"/></radialGradient></defs>
    ${b.svg}${kreise}</svg>`;
}
