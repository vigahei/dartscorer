// Statistik-Seite: Kennzahlen, Average-Verlauf, Doubles, andere Modi, letzte Matches, Vergleich.
'use strict';
let statName = null, statGegner = null, statTage = 30, statDaten = null, statVergleichWahl = false;
const zahlDe = (v, d = 1) => (v === null || v === undefined) ? '–' : Number(v).toFixed(d).replace('.', ',');

async function statistikLaden() {
  const q = new URLSearchParams({ name: statName || '' });
  if (statTage) q.set('tage', statTage);
  if (statGegner) q.set('gegen', statGegner);
  try { statDaten = await (await fetch('/api/statistik?' + q, { cache: 'no-store' })).json(); } catch (e) { statDaten = null; }
  if (Z && Z.bildschirm === 'statistik') statistikZeichnen();
}
async function statistikRendern() {
  if (!profilListe.length) await profileLaden();
  if (!statName || !profilListe.find((p) => p.name === statName)) statName = profilListe[0] ? profilListe[0].name : null;
  statDaten = null;
  statistikZeichnen();
  if (statName) statistikLaden();
}
function verlaufSvg(a, b) {
  const W = 720, H = 380, L = 44, R = 12, O = 24, U = 30;
  const werte = (a || []).map((x) => x.avg).concat((b || []).map((x) => x.avg));
  if (!werte.length) return '<div style="color:var(--muted);padding:40px 0">Noch keine X01-Matches in diesem Zeitraum.</div>';
  let lo = Math.floor((Math.min(...werte) - 4) / 10) * 10, hi = Math.ceil((Math.max(...werte) + 4) / 10) * 10;
  if (hi - lo < 20) hi = lo + 20;
  const y = (v) => O + (H - O - U) * (1 - (v - lo) / (hi - lo));
  const linie = (liste) => liste.map((x, k) => `${(L + (liste.length === 1 ? (W - L - R) / 2 : k * (W - L - R) / (liste.length - 1))).toFixed(1)},${y(x.avg).toFixed(1)}`).join(' ');
  const raster = [];
  for (let v = lo; v <= hi; v += 10) raster.push(`<line x1="${L}" y1="${y(v)}" x2="${W - R}" y2="${y(v)}" stroke="#24332C"/><text x="0" y="${y(v) + 4}" fill="#5E6E66" font-size="12" font-family="Inter">${v}</text>`);
  const letzter = a && a.length ? a[a.length - 1] : null;
  const lx = a && a.length ? (a.length === 1 ? L + (W - L - R) / 2 : W - R) : 0;
  return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:100%" role="img" aria-label="Average pro Match">${raster.join('')}
    ${b && b.length ? `<polyline fill="none" stroke="#FFB547" stroke-width="2" stroke-dasharray="6 6" points="${linie(b)}"/>` : ''}
    ${a && a.length ? `<polyline fill="none" stroke="#3DFF8A" stroke-width="3" stroke-linejoin="round" points="${linie(a)}"/>` : ''}
    ${letzter ? `<circle cx="${lx}" cy="${y(letzter.avg)}" r="5" fill="#3DFF8A"/><text x="${lx - 6}" y="${y(letzter.avg) - 12}" text-anchor="end" fill="#3DFF8A" font-family="Inter" font-size="13" font-weight="600">${zahlDe(letzter.avg)} zuletzt</text>` : ''}</svg>`;
}
function statistikZeichnen() {
  const d = statDaten, a = d && d.a, b = d && d.b;
  const kopfChips = profilListe.slice(0, 8).map((p) => `<button type="button" class="chip${p.name === statName ? ' an' : ''}" data-sn="${esc(p.name)}">${esc(p.name)}</button>`).join('')
    + (profilListe.length > 1 ? `<button type="button" class="chip${statGegner || statVergleichWahl ? ' an' : ''}" id="st-vgl" style="${statGegner ? 'border-color:var(--amber);color:var(--amber);background:#2A2213' : ''}">${statGegner ? 'vs ' + esc(statGegner) : 'Vergleich'}</button>` : '');
  const vglWahl = statVergleichWahl ? `<div class="chips" style="align-items:center"><span style="font-size:14px;color:var(--muted)">Vergleichen mit:</span>${profilListe.filter((p) => p.name !== statName).map((p) => `<button type="button" class="chip${p.name === statGegner ? ' an' : ''}" data-sg="${esc(p.name)}">${esc(p.name)}</button>`).join('')}<button type="button" class="chip" data-sg="">Keiner</button></div>` : '';
  let inhalt;
  if (!profilListe.length) inhalt = '<div class="card" style="padding:40px;color:var(--muted);font-size:17px;line-height:1.6">Noch keine Statistiken. Sie entstehen automatisch nach jedem Match, in dem ein Spieler mit Namen mitspielt.</div>';
  else if (!a) inhalt = '<div style="color:var(--muted)">Lädt …</div>';
  else {
    const k = a.kennzahlen, kb = b ? b.kennzahlen : null, v = a.vergleich || {};
    const delta = (f, txt = ' zum Zeitraum davor') => v[f] !== undefined ? `<span class="kd" style="color:${v[f] >= 0 ? 'var(--accent)' : '#FF8A80'}">${v[f] >= 0 ? '▲' : '▼'} ${zahlDe(Math.abs(v[f]))}${txt}</span>` : '';
    const gegen = (txt) => kb ? `<span class="kd" style="color:var(--amber)">${esc(statGegner)}: ${txt}</span>` : '';
    const kpi = (lab, wert, extra, farbe) => `<div class="kpi"><span class="kl">${lab}</span><span class="kv"${farbe ? ` style="color:${farbe}"` : ''}>${wert}</span>${extra}</div>`;
    const kpis = [
      kpi('3-Dart-Ø', zahlDe(k.avg), delta('avg') + gegen(zahlDe(kb && kb.avg)), 'var(--accent)'),
      kpi('First 9 Ø', zahlDe(k.f9), delta('f9', '') + gegen(zahlDe(kb && kb.f9))),
      kpi('Checkout-Quote', k.quote === null ? '–' : k.quote + ' %', `<span class="kd">${k.checkouts} von ${k.auf_doppel}</span>` + gegen(kb && kb.quote !== null ? kb.quote + ' %' : '–')),
      kpi('180er', k.n180, `<span class="kd">140+: ${k.n140} · 100+: ${k.n100}</span>` + gegen(kb ? kb.n180 : '')),
      kpi('Bestes Leg', k.bestes_leg || '–', `<span class="kd">${k.bestes_leg ? 'Darts (501)' : 'noch keins'}</span>` + gegen(kb && kb.bestes_leg ? kb.bestes_leg + ' Darts' : '–')),
      kpi('Höchstes Finish', k.finish || '–', `<span class="kd">${(k.finish_weg || []).map(esc).join(' · ')}</span>` + gegen(kb && kb.finish ? kb.finish : '–'), 'var(--amber)'),
    ].join('');
    const dop = a.doppel.length ? a.doppel.map(([z, t, n]) => `<div style="display:grid;grid-template-columns:52px 1fr 48px;align-items:center;gap:10px;font-size:15px"><span>${esc(z)}</span><span style="height:12px;border-radius:3px;background:var(--line);overflow:hidden"><span style="display:block;height:100%;width:${Math.round(100 * t / n)}%;background:var(--accent)"></span></span><span style="color:var(--muted);text-align:right">${Math.round(100 * t / n)} %</span></div>`).join('')
      : '<div style="color:var(--muted);font-size:14px">Noch zu wenige Würfe aufs Doppel.</div>';
    const an = a.andere;
    const zeile = (l, w) => `<div style="display:flex;justify-content:space-between;font-size:15px"><span>${l}</span><span style="font-weight:600">${w}</span></div>`;
    const andere = [an.cricket_mpr !== null ? zeile('Cricket MPR', zahlDe(an.cricket_mpr, 2)) : '', an.bobs27 !== null ? zeile("Bob's 27 Rekord", an.bobs27) : '',
      an.h121 ? zeile('121 höchstes Ziel', an.h121) : '', an.atc ? zeile('Around the Clock bester', an.atc + ' Darts') : '',
      an.shanghai !== null ? zeile('Shanghai Rekord', an.shanghai) : '', an.killer_spiele ? zeile('Killer Siege', an.killer_siege + ' von ' + an.killer_spiele) : ''].join('')
      || '<div style="color:var(--muted);font-size:14px">Noch keine Spiele in anderen Modi.</div>';
    const letzte = a.letzte.length ? a.letzte.map((x) => `<div class="st-m"><span style="color:var(--muted)">${new Date(x.zeit * 1000).toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' })}</span><span style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(x.text)} <span style="color:var(--dim)">· ${esc(x.modus)}</span></span><span style="font-weight:700;color:${x.sieg === null ? 'var(--muted)' : x.sieg ? 'var(--accent)' : '#FF8A80'}">${esc(x.stand || (x.sieg === null ? '' : x.sieg ? 'Sieg' : 'Niederlage'))}</span><span style="text-align:right">${esc(x.wert)}</span></div>`).join('')
      : '<div style="color:var(--muted);font-size:14px">Noch keine Matches in diesem Zeitraum.</div>';
    const bilanz = d.bilanz && d.bilanz.spiele ? `<div style="font-size:15px;color:var(--amber)">Bilanz gegen ${esc(statGegner)} (alle Modi, insgesamt): ${d.bilanz.siege} Siege aus ${d.bilanz.spiele} Spielen</div>` : '';
    inhalt = `<div class="st-kpis">${kpis}</div>${bilanz}
      <div class="st-unten">
        <div class="card" style="padding:18px 22px;display:flex;flex-direction:column;gap:8px;min-height:340px"><div style="display:flex;justify-content:space-between"><span class="kl">Average pro Match</span>${b ? `<span style="font-size:13px;color:var(--amber)">gestrichelt: ${esc(statGegner)}</span>` : `<span style="font-size:13px;color:var(--dim)">${k.matches} Matches · ${k.siege} Siege</span>`}</div><div style="flex:1;min-height:0">${verlaufSvg(a.verlauf, b && b.verlauf)}</div></div>
        <div style="display:flex;flex-direction:column;gap:16px">
          <div class="card" style="padding:18px 22px;display:flex;flex-direction:column;gap:10px"><span class="kl">Lieblings-Doubles <span style="color:var(--dim);letter-spacing:0;text-transform:none">· insgesamt</span></span>${dop}</div>
          <div class="card" style="padding:18px 22px;display:flex;flex-direction:column;gap:8px"><span class="kl">Andere Modi</span>${andere}</div></div>
        <div class="card" style="padding:18px 22px;display:flex;flex-direction:column"><span class="kl" style="padding-bottom:10px">Letzte Matches</span>${letzte}</div>
      </div>`;
  }
  $app.innerHTML = `<div class="seite">
    <div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:12px"><div class="titel">Statistiken</div><div class="chips">${kopfChips}</div>${vglWahl}</div>
      <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><div class="chips">${chip('sttage', 30, statTage || 0, '30 Tage')}${chip('sttage', 365, statTage || 0, '12 Monate')}${chip('sttage', 0, statTage || 0, 'Gesamt')}</div><button type="button" class="knopf" id="st-menue">← Menü</button></div></div>
    ${inhalt}</div>`;
  document.getElementById('st-menue').onclick = () => aktion('menue');
  $app.querySelectorAll('[data-sn]').forEach((el) => el.onclick = () => { statName = el.dataset.sn; if (statGegner === statName) statGegner = null; statDaten = null; statistikZeichnen(); statistikLaden(); });
  $app.querySelectorAll('[data-sg]').forEach((el) => el.onclick = () => { statGegner = el.dataset.sg || null; statVergleichWahl = false; statistikLaden(); });
  $app.querySelectorAll('[data-g="sttage"]').forEach((el) => el.onclick = () => { statTage = +el.dataset.w || null; statistikLaden(); });
  const vg = document.getElementById('st-vgl'); if (vg) vg.onclick = () => { statVergleichWahl = !statVergleichWahl; statistikZeichnen(); };
}
