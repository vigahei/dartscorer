// Statistik-Seite: Kennzahlen, Average-Verlauf, Doubles, andere Modi, letzte Matches, Vergleich.
'use strict';
let statName = null, statGegner = null, statTage = 30, statDaten = null, statVergleichWahl = false, statReiter = 'uebersicht', statProfil = null, statTreffer = null, statTrFilter = 'alle';
const zahlDe = (v, d = 1) => (v === null || v === undefined) ? '–' : Number(v).toFixed(d).replace('.', ',');

async function statistikLaden() {
  const q = new URLSearchParams({ name: statName || '' });
  if (statTage) q.set('tage', statTage);
  if (statGegner) q.set('gegen', statGegner);
  try { statDaten = await (await fetch('/api/statistik?' + q, { cache: 'no-store' })).json(); } catch (e) { statDaten = null; }
  try { const tq = new URLSearchParams({ name: statName || '', filter: statTrFilter }); if (statTage) tq.set('tage', statTage); statTreffer = await (await fetch('/api/treffer?' + tq, { cache: 'no-store' })).json(); } catch (e) { statTreffer = null; }
  try { statProfil = statName ? await (await fetch('/api/profil/' + encodeURIComponent(statName), { cache: 'no-store' })).json() : null; } catch (e) { statProfil = null; }
  if (Z && (Z.bildschirm === 'statistik' || Z.bildschirm === 'profile')) statistikZeichnen();
}
async function statistikRendern() {
  await profileLaden();
  if (typeof profilAuswahl !== 'undefined' && profilAuswahl) { statName = profilAuswahl; profilAuswahl = null; }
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
  const P = statProfil && statProfil.name === statName ? statProfil : null;
  const spieler = profilListe.slice(0, 10).map((p) => `<button type="button" class="sp-wahl${p.name === statName ? ' an' : ''}" data-sn="${esc(p.name)}" aria-label="${esc(p.name)}"><span class="num">${esc((p.name || '?').slice(0, 1).toUpperCase())}</span><small>${esc(p.name)}</small></button>`).join('');
  const reiter = [['uebersicht', 'Übersicht'], ['treffer', 'Trefferbild'], ['erfolge', 'Erfolge & Rekorde'], ['vergleich', 'Duell-Vergleich']]
    .map(([k, t]) => `<button type="button" class="chip${statReiter === k ? ' an' : ''}" data-sr="${k}">${t}</button>`).join('');
  if (statReiter !== 'vergleich' && statGegner) { statGegner = null; }
  const vglWahl = statReiter === 'vergleich' && profilListe.length > 1 ? `<div class="chips" style="align-items:center"><span style="font-size:14px;color:var(--muted)">Vergleichen mit:</span>${profilListe.filter((p) => p.name !== statName).map((p) => `<button type="button" class="chip${p.name === statGegner ? ' an' : ''}" data-sg="${esc(p.name)}">${esc(p.name)}</button>`).join('')}</div>` : '';
  let inhalt;
  if (!profilListe.length) inhalt = '<div class="card" style="padding:40px;color:var(--muted);font-size:17px;line-height:1.6">Noch keine Statistiken. Sie entstehen automatisch nach jedem Match, in dem ein Spieler mit Namen mitspielt.</div>';
  else if (!a) inhalt = '<div style="color:var(--muted)">Lädt …</div>';
  else if (statReiter === 'treffer') inhalt = trefferHtml(statTreffer);
  else if (statReiter === 'erfolge') inhalt = P ? erfolgeHtml(P) : '<div style="color:var(--muted)">Lädt …</div>';
  else if (statReiter === 'vergleich' && !statGegner) inhalt = `<div class="card" style="padding:32px;color:var(--muted);font-size:17px;line-height:1.6">${profilListe.length > 1 ? 'Wähle oben, mit wem du ' + esc(statName) + ' vergleichen willst. Dann siehst du beide Averages übereinander und die Bilanz gegeneinander.' : 'Für einen Vergleich braucht es mindestens zwei Spieler mit Profil.'}</div>`;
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
  const titel = P && P.titel && P.titel.length ? ' · ' + P.titel.map((t) => t.art === 'weltmeister' ? '🏆 Weltmeister' : '🏅 Ligameister').join(' · ') : '';
  $app.innerHTML = `<div class="seite">
    <div class="seitenkopf"><div style="display:flex;align-items:center;gap:18px">${P ? flagge(P.land, 54, 36) : ''}<div style="display:flex;flex-direction:column;gap:4px">
        ${P && P.spitzname ? `<div class="lab" style="color:var(--amber)">„${esc(P.spitzname)}“</div>` : '<div class="lab">Spieler &amp; Statistik</div>'}<div class="titel">${esc(statName || 'Noch keine Spieler')}</div>
        ${P ? `<div style="font-size:14px;color:var(--muted)">${P.matches} Matches${P.walkon ? ' · Walk-on: ' + esc(P.walkon.titel) : ''}${titel}</div>` : ''}</div></div>
      <div style="display:flex;gap:14px;align-items:center;flex-wrap:wrap"><div class="sp-leiste">${spieler}</div>${P ? '<button type="button" class="knopf" id="st-bearb">Bearbeiten</button>' : ''}<button type="button" class="knopf" id="st-menue">← Menü</button></div></div>
    ${profilListe.length ? `<div class="sp-reiter"><div class="chips">${reiter}</div>${statReiter === 'erfolge' ? '' : `<div class="chips" style="align-items:center"><span style="font-size:13px;color:var(--muted)">Zeitraum</span>${chip('sttage', 30, statTage || 0, '30 Tage')}${chip('sttage', 365, statTage || 0, '12 Monate')}${chip('sttage', 0, statTage || 0, 'Gesamt')}</div>`}</div>${vglWahl}` : ''}
    ${inhalt}</div>`;
  $app.querySelectorAll('[data-sr]').forEach((el) => el.onclick = () => { statReiter = el.dataset.sr; if (statReiter !== 'vergleich' && statGegner) { statGegner = null; statistikLaden(); } statistikZeichnen(); });
  $app.querySelectorAll('[data-trf]').forEach((el) => el.onclick = () => { statTrFilter = el.dataset.trf; statistikLaden(); });
  const bb = document.getElementById('st-bearb'); if (bb) bb.onclick = () => profilBearbeiten(P, () => { profileLaden().then(statistikLaden); });
  document.getElementById('st-menue').onclick = () => aktion('menue');
  $app.querySelectorAll('[data-sn]').forEach((el) => el.onclick = () => { statName = el.dataset.sn; if (statGegner === statName) statGegner = null; statDaten = null; statistikZeichnen(); statistikLaden(); });
  $app.querySelectorAll('[data-sg]').forEach((el) => el.onclick = () => { statGegner = el.dataset.sg || null; statVergleichWahl = false; statistikLaden(); });
  $app.querySelectorAll('[data-g="sttage"]').forEach((el) => el.onclick = () => { statTage = +el.dataset.w || null; statistikLaden(); });
}

// Erfolge und Rekorde aus dem Spielerprofil
function erfolgeHtml(d) {
  const erreicht = d.erfolge.filter((e) => e.erreicht).length;
  const kpi = (lab, wert, sub, farbe) => `<div class="kpi"><span class="kl">${lab}</span><span class="kv"${farbe ? ` style="color:${farbe}"` : ''}>${wert}</span><span class="kd">${sub || ''}</span></div>`;
  return `<div class="st-kpis">${kpi('Karriere-Ø', d.avg.toFixed(2).replace('.', ','), 'alle Matches', 'var(--accent)')}${kpi('Siegquote', d.matches ? Math.round(100 * d.siege / d.matches) + ' %' : '–', d.siege + ' von ' + d.matches)}
      ${kpi('Bestes Match-Ø', d.bestes_match ? d.bestes_match.avg.toFixed(2).replace('.', ',') : '–', d.bestes_match ? 'gegen ' + esc(d.bestes_match.gegner) : 'ab 30 Darts')}
      ${kpi('Höchstes Finish', d.finish ? d.finish.wert : '–', d.finish ? d.finish.weg.map(esc).join(' · ') : '', 'var(--amber)')}${kpi('Bestes Leg', d.bestes_leg || '–', d.bestes_leg ? 'Darts (501)' : 'noch keins')}${kpi('180er gesamt', d.n180, '')}</div>
    <div class="card" style="padding:20px 24px;display:flex;flex-direction:column;gap:12px"><span class="kl">Erfolge · ${erreicht} von ${d.erfolge.length}</span>
      <div class="pf-erfolge">${d.erfolge.map((e) => `<span class="pf-erfolg${e.erreicht ? ' an' : ''}">${e.erreicht ? '★' : '☆'} ${esc(e.name)}</span>`).join('')}</div></div>
    ${hallOfFameHtml()}`;
}
function hallOfFameHtml() {
  const h = ((Z && Z.rekorde && Z.rekorde.hall_of_fame) || []).slice().reverse();
  return `<div class="card" style="padding:20px 24px;display:flex;flex-direction:column;gap:12px;border-color:#6B5320"><span class="kl" style="color:#F2C14E">Hall of Fame · Neun-Darter</span>
    ${h.length ? h.map((x) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:16px;padding-top:10px;border-top:1px solid var(--line);flex-wrap:wrap">
      <div><b style="font-size:18px">${esc(x.name)}</b>${x.cpu ? ' <span style="color:var(--muted);font-size:13px">CPU</span>' : ''}<div style="font-size:13px;color:var(--muted)">${esc(x.datum)} · gegen ${esc(x.gegner)}${x.anlass ? ' · ' + esc(x.anlass) : ''}</div></div>
      <div style="display:flex;gap:6px;flex-wrap:wrap">${(x.darts || []).map((d) => `<span class="hof-d">${esc(d)}</span>`).join('')}</div></div>`).join('')
      : '<div style="color:var(--muted);font-size:15px">Noch kein Neun-Darter. Wer schafft den ersten?</div>'}</div>`;
}

// Trefferbild: wo die Darts landen (aus der Kamera-Erkennung)
function trefferHtml(t) {
  if (!t) return '<div style="color:var(--muted)">Lädt …</div>';
  const fchip = (k, txt) => `<button type="button" class="chip${statTrFilter === k ? ' an' : ''}" data-trf="${k}">${txt}</button>`;
  const leer = !t.punkte.length;
  const balken = (txt, p, f) => `<div class="tr-b"><span>${txt}</span><div><i style="width:${p}%;background:${f || 'var(--accent)'}"></i></div><b>${p} %</b></div>`;
  const t20 = t.t20;
  const rechts = !t20 ? `<div class="card" style="padding:20px 22px;color:var(--muted);font-size:15px;line-height:1.6">${t.gesamt
      ? 'Für die Auswertung auf die T20 braucht es mindestens 15 Würfe beim Punkten (X01, Rest über 100).'
      : 'Noch keine Treffer gespeichert. Das Trefferbild zählt jeden Dart, den die Kameras erkennen – ab dem ersten Spiel mit Kamera füllt es sich.'}</div>`
    : `<div class="card" style="padding:20px 22px;display:flex;flex-direction:column;gap:12px"><span class="kl">Wenn du auf T20 zielst, landet der Dart …</span>
        ${balken('in der T20', t20.anteile.T20)}${balken('in der 20', t20.anteile['20'])}${balken('links (5, 12)', t20.anteile['5'], 'var(--amber)')}${balken('rechts (1, 18)', t20.anteile['1'], 'var(--amber)')}${balken('woanders', t20.anteile.rest, '#5E6E66')}
        <div style="font-size:13px;color:var(--dim)">aus ${t20.anzahl} Würfen beim Punkten</div></div>
      <div class="card" style="padding:20px 22px;display:flex;flex-direction:column;gap:8px"><span class="kl">Streuung</span><div style="font-size:16px;line-height:1.5">${t20.richtung.length
        ? 'Deine Darts streuen eher ' + t20.richtung.map((r) => `<b style="color:var(--amber)">${r}</b>`).join(' und ') + '.' : 'Deine Darts liegen schön mittig um die T20.'} Im Schnitt ${t20.abstand} mm neben der T20-Mitte.</div></div>`;
  return `<div class="tr-raster"><div style="display:flex;flex-direction:column;align-items:center;gap:12px">
      ${leer ? `<div style="opacity:.5">${heatmapSvg(520, [])}</div>` : heatmapSvg(520, t.punkte)}
      <div class="chips">${fchip('alle', 'Alle Würfe')}${fchip('t20', 'Beim Punkten (T20)')}${fchip('doppel', 'Aufs Doppel')}</div>
      <div style="font-size:13px;color:var(--muted)">${t.anzahl} ${t.anzahl === 1 ? 'Dart' : 'Darts'} im Bild</div></div>
    <div style="display:flex;flex-direction:column;gap:16px">${rechts}
      <div style="font-size:13px;line-height:1.5;color:var(--muted)">Zählt jeden Dart, den die Kameras erkennen. Würfe per Hand-Eingabe und ältere Spiele haben keine genaue Position. „Beim Punkten“ heißt: X01 mit mehr als 100 Rest, „Aufs Doppel“: gerader Rest bis 40.</div></div></div>`;
}
