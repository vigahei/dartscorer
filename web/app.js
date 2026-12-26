// Fehler sichtbar machen statt schwarzem Bildschirm
window.addEventListener('error', (e) => {
  let box = document.getElementById('fehlerbox');
  if (!box) { box = document.createElement('div'); box.id = 'fehlerbox'; box.setAttribute('role', 'alert'); document.body.appendChild(box); }
  box.textContent = 'Fehler in der Anzeige: ' + (e.message || e) + (e.lineno ? ' (Zeile ' + e.lineno + ')' : '') + ' – bitte Screenshot an Claude schicken.';
});
'use strict';
const REMOTE = location.pathname.startsWith('/remote');
// TV-Fenster (eigenes Fenster nur zum Anzeigen, per AirPlay als zweiter Bildschirm auf dem TV)
const TVMODUS = !REMOTE && new URLSearchParams(location.search).has('tv');
const $app = document.getElementById('app');
const $ov = document.getElementById('overlay');
const $modal = document.getElementById('modal');
let Z = null, gezeigt = null, letzteVersion = -1;
let letzterEffekt = null, fxTimer = null;
let letzteEinbl = null, einblBis = 0;
let setup = null, songs = null, songFehler = null;
let rSel = null, rMult = 1, heatSpieler = 0;

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5];
const LEVEL = [null, ['Anfänger', 25], ['Hobby', 35], ['Kneipe', 45], ['Vereinsspieler', 55], ['Ligaspieler', 65],
  ['Starker Ligaspieler', 75], ['Regionale Spitze', 85], ['Halbprofi', 95], ['Profi', 105], ['Weltklasse', 112]];
const zeit = (s) => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
const LOGO = '<svg aria-hidden="true" width="28" height="28" viewBox="0 0 30 30"><circle cx="15" cy="15" r="13" fill="none" stroke="#3DFF8A" stroke-width="2.5"/><circle cx="15" cy="15" r="7" fill="none" stroke="#3DFF8A" stroke-width="2.5"/><circle cx="15" cy="15" r="2.5" fill="#3DFF8A"/></svg>';
const PFEIL = '<svg aria-hidden="true" width="30" height="30" viewBox="0 0 30 30"><path d="M4 15 H22 M16 8 L23 15 L16 22" fill="none" stroke="#3DFF8A" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const POKAL = (gr, gefuellt) => `<svg aria-hidden="true" width="${gr}" height="${gr}" viewBox="0 0 150 150"><path d="M45 20 H105 V55 C105 78 92 92 75 92 C58 92 45 78 45 55 Z" fill="#FFB547" fill-opacity="${gefuellt ? .15 : 0}" stroke="#FFB547" stroke-width="5" stroke-linejoin="round"/><path d="M45 30 H25 C25 52 35 62 48 64 M105 30 H125 C125 52 115 62 102 64" fill="none" stroke="#FFB547" stroke-width="5" stroke-linecap="round"/><path d="M75 92 V112 M55 128 H95 M60 112 H90 V128" fill="none" stroke="#FFB547" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/></svg>`;

// ------------------------------------------------------------ Flaggen
const LAENDER = [['GER', 'Deutschland'], ['AUT', 'Österreich'], ['SUI', 'Schweiz'], ['NED', 'Niederlande'], ['BEL', 'Belgien'], ['ENG', 'England'],
  ['SCO', 'Schottland'], ['WAL', 'Wales'], ['NIR', 'Nordirland'], ['IRL', 'Irland'], ['POL', 'Polen'], ['AUS', 'Australien'],
  ['CZE', 'Tschechien'], ['SWE', 'Schweden'], ['LAT', 'Lettland'], ['JPN', 'Japan']];
function flagge(code, w = 44, h = 30) {
  const t = h / 3, v = w / 3;
  const f = {
    GER: `<rect width="${w}" height="${t}" fill="#000"/><rect y="${t}" width="${w}" height="${t}" fill="#DD0000"/><rect y="${2 * t}" width="${w}" height="${t}" fill="#FFCE00"/>`,
    AUT: `<rect width="${w}" height="${h}" fill="#ED2939"/><rect y="${t}" width="${w}" height="${t}" fill="#fff"/>`,
    SUI: `<rect width="${w}" height="${h}" fill="#D52B1E"/><rect x="${w / 2 - h * .1}" y="${h * .2}" width="${h * .2}" height="${h * .6}" fill="#fff"/><rect x="${w / 2 - h * .3}" y="${h * .4}" width="${h * .6}" height="${h * .2}" fill="#fff"/>`,
    NED: `<rect width="${w}" height="${t}" fill="#AE1C28"/><rect y="${t}" width="${w}" height="${t}" fill="#fff"/><rect y="${2 * t}" width="${w}" height="${t}" fill="#21468B"/>`,
    BEL: `<rect width="${v}" height="${h}" fill="#000"/><rect x="${v}" width="${v}" height="${h}" fill="#FAE042"/><rect x="${2 * v}" width="${v}" height="${h}" fill="#ED2939"/>`,
    IRL: `<rect width="${v}" height="${h}" fill="#169B62"/><rect x="${v}" width="${v}" height="${h}" fill="#fff"/><rect x="${2 * v}" width="${v}" height="${h}" fill="#FF883E"/>`,
    POL: `<rect width="${w}" height="${h / 2}" fill="#fff"/><rect y="${h / 2}" width="${w}" height="${h / 2}" fill="#DC143C"/>`,
    ENG: `<rect width="${w}" height="${h}" fill="#fff"/><rect x="${w / 2 - h * .1}" width="${h * .2}" height="${h}" fill="#CE1124"/><rect y="${h * .4}" width="${w}" height="${h * .2}" fill="#CE1124"/>`,
    SCO: `<rect width="${w}" height="${h}" fill="#005EB8"/><path d="M0 0 L${w} ${h} M${w} 0 L0 ${h}" stroke="#fff" stroke-width="${h * .2}"/>`,
    WAL: `<rect width="${w}" height="${h / 2}" fill="#fff"/><rect y="${h / 2}" width="${w}" height="${h / 2}" fill="#00AB39"/><path d="M${w * .25} ${h * .62} Q${w * .35} ${h * .2} ${w * .55} ${h * .35} L${w * .75} ${h * .25} L${w * .68} ${h * .5} Q${w * .6} ${h * .8} ${w * .3} ${h * .75} Z" fill="#D30731"/>`,
    NIR: `<rect width="${w}" height="${h}" fill="#fff"/><rect x="${w / 2 - h * .1}" width="${h * .2}" height="${h}" fill="#CE1124"/><rect y="${h * .4}" width="${w}" height="${h * .2}" fill="#CE1124"/><circle cx="${w / 2}" cy="${h / 2}" r="${h * .17}" fill="#fff"/><circle cx="${w / 2}" cy="${h / 2}" r="${h * .08}" fill="#CE1124"/>`,
    CZE: `<rect width="${w}" height="${h / 2}" fill="#fff"/><rect y="${h / 2}" width="${w}" height="${h / 2}" fill="#D7141A"/><path d="M0 0 L${w / 2} ${h / 2} L0 ${h} Z" fill="#11457E"/>`,
    SWE: `<rect width="${w}" height="${h}" fill="#006AA7"/><rect x="${w * .31}" width="${h * .2}" height="${h}" fill="#FECC00"/><rect y="${h * .4}" width="${w}" height="${h * .2}" fill="#FECC00"/>`,
    LAT: `<rect width="${w}" height="${h}" fill="#9E3039"/><rect y="${h * .4}" width="${w}" height="${h * .2}" fill="#fff"/>`,
    JPN: `<rect width="${w}" height="${h}" fill="#fff"/><circle cx="${w / 2}" cy="${h / 2}" r="${h * .3}" fill="#BC002D"/>`,
    AUS: `<rect width="${w}" height="${h}" fill="#012169"/><path d="M0 0 L${w / 2} ${h / 2} M${w / 2} 0 L0 ${h / 2}" stroke="#fff" stroke-width="${h * .08}"/><path d="M${w / 4} 0 V${h / 2} M0 ${h / 4} H${w / 2}" stroke="#C8102E" stroke-width="${h * .1}"/>${[[.75, .25], [.68, .62], [.85, .5], [.78, .82], [.25, .78]].map(([x, y]) => `<circle cx="${w * x}" cy="${h * y}" r="${h * .06}" fill="#fff"/>`).join('')}`,
  }[code];
  if (!f) return code ? `<span class="pill" style="padding:2px 6px;font-size:11px">${esc(code)}</span>` : '';
  return `<svg role="img" aria-label="${esc((LAENDER.find((l) => l[0] === code) || [code, code])[1])}" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="border-radius:3px;flex-shrink:0">${f}</svg>`;
}
function zielPos(label) {
  const t = String(label || '').toUpperCase();
  if (t === 'BULL') return [0, 0];
  if (t === '25') return [0, -11];
  if (t === '0' || !t) return null;
  let r = 134, s = t;
  if (t[0] === 'T') { r = 103; s = t.slice(1); } else if (t[0] === 'D') { r = 166; s = t.slice(1); }
  const a = ORDER.indexOf(+s) * 18 * Math.PI / 180;
  return [r * Math.sin(a), -r * Math.cos(a)];
}
function miniBoard(labels, positionen, gr = 220) {
  const bogen = (r1, r2, i) => {
    const a1 = (i * 18 - 9 - 90) * Math.PI / 180, a2 = (i * 18 + 9 - 90) * Math.PI / 180;
    const p = (r, a) => (r * Math.cos(a)).toFixed(1) + ' ' + (r * Math.sin(a)).toFixed(1);
    return `M${p(r2, a1)} A${r2} ${r2} 0 0 1 ${p(r2, a2)} L${p(r1, a2)} A${r1} ${r1} 0 0 0 ${p(r1, a1)} Z`;
  };
  let s = '';
  ORDER.forEach((seg, i) => {
    const dunkel = i % 2 === 0;
    [[15.9, 99, 's'], [99, 107, 'r'], [107, 162, 's'], [162, 170, 'r']].forEach(([r1, r2, ring]) => {
      const f = ring === 's' ? (dunkel ? '#1A1F1C' : '#D8D2BE') : (dunkel ? '#C8343A' : '#2E9E5B');
      s += `<path d="${bogen(r1, r2, i)}" fill="${f}" stroke="#0A0F0D" stroke-width=".6"/>`;
    });
  });
  s += '<circle r="15.9" fill="#2E9E5B" stroke="#0A0F0D" stroke-width=".6"/><circle r="6.35" fill="#C8343A"/>';
  (labels || []).forEach((l, k) => {
    const p = (positionen && positionen[k]) || zielPos(l);
    if (!p) return;
    s += `<circle cx="${p[0]}" cy="${p[1]}" r="10" fill="#FFB547" stroke="#0A0F0D" stroke-width="2.5"/><text x="${p[0]}" y="${p[1] + 4.5}" text-anchor="middle" font-family="Inter, sans-serif" font-weight="800" font-size="12" fill="#1A1206">${k + 1}</text>`;
  });
  return `<svg role="img" aria-label="Treffer der aktuellen Aufnahme" width="${gr}" height="${gr}" viewBox="-185 -185 370 370"><circle r="182" fill="#111" stroke="#24332C" stroke-width="2"/>${s}</svg>`;
}

// ------------------------------------------------------------ Server
async function laden() {
  try { uebernehmen(await (await fetch('/api/zustand' + (REMOTE ? '?r=1' : ''), { cache: 'no-store' })).json()); } catch (e) { /* weiter versuchen */ }
}
async function aktion(typ, daten = {}) {
  const r = await fetch('/api/aktion', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ typ, ...daten }) });
  uebernehmen(await r.json());
}
// ------------------------------------------------------------ Farbthemen
const THEMEN = { klassik: 'Klassik', gold: 'WM Gold', lila: 'Liga Lila', eis: 'Eis Blau' };
function themaAnwenden() {
  if (!Z) return;
  const e = Z.einstellungen || {};
  let t = e.thema || 'klassik';
  if (e.auto_thema !== false) {
    const b = Z.bildschirm;
    if (Z.wm_match || Z.pairs_match || b === 'wm' || b === 'wm_setup' || b === 'pairs' || b === 'pairs_setup') t = 'gold';
    else if (Z.liga_match || b === 'liga' || b === 'liga_setup') t = 'lila';
  }
  if (document.documentElement.dataset.thema !== t) document.documentElement.dataset.thema = t;
  // Turnier-Design (WM, Pairs-WM, Karriere-Turniere) auf TV und Handy
  const d = window.tafelDesign && document.getElementById('tafel') ? window.tafelDesign
    : Z.design && TURNIERE[Z.design] && (!REMOTE || Z.bildschirm === 'spiel') ? Z.design : '';
  if ((document.documentElement.dataset.turnier || '') !== d) {
    if (d) document.documentElement.dataset.turnier = d; else delete document.documentElement.dataset.turnier;
  }
}
// Titel und Kopf-Stil der Turnier-Designs
const TURNIERE = {
  pl: ['Premier League', 'band'], wm: ['Weltmeisterschaft', 'zwei'], mp: ['World Matchplay', 'balken'], qs: ['Q-School', 'block'],
  pw: ['World Cup of Darts', 'zwei'], pc: ['Players Championship', 'balken'], et: ['European Tour', 'band'], uko: ['UK Open', 'block'],
  wgp: ['World Grand Prix', 'zwei'], gs: ['Grand Slam', 'band'], pcf: ['Players Championship Finals', 'balken'],
  xmas: ['Beat Rapid Ricky', 'band'],
};
function turnierMarke(sub, d = Z && Z.design) {
  const t = TURNIERE[d];
  if (!t || REMOTE) return '';
  const [titel, stil] = t;
  return ['band', 'block'].includes(stil)
    ? `<div class="t-marke tm-${stil}"><div class="t-titel">${esc(titel)}</div><span class="t-sub">${esc(sub || '')}</span></div>`
    : `<div class="t-marke tm-${stil}"><div><div class="t-titel">${esc(titel)}</div><span class="t-sub">${esc(sub || '')}</span></div></div>`;
}
function turnierSub() {
  if (Z.wm_match) return 'Darts-WM · ' + Z.wm_match.rundenname;
  if (Z.pairs_match) return 'Pairs-WM · ' + Z.pairs_match.rundenname + ' · ' + Z.pairs_match.art;
  if (Z.karriere_match) return Z.karriere_match.titel.replace(/^Premier League · /, '');
  if (Z.ricky_match) return rickySub();
  return '';
}

let letzteTvStat = null, letzterStatwert = null, statwertBis = 0, letzterReplay = null, letzteMeldung = null;
// Statistik-Tafel wie im TV: fliegt von links rein, 12 Sekunden, Taste oder Klick schliesst
function tvStatZeigen(t) {
  if (!t || !Z || Z.bildschirm !== 'spiel') return;
  const wert = (x) => (typeof x === 'number' ? x : 0);
  const zeilen = t.zeilen.map((r) => {
    const a = wert(r.roh[0]), b = wert(r.roh[1]), sum = a + b, pa = sum ? Math.round(100 * a / sum) : 0, pb = sum ? 100 - pa : 0;
    return `<div class="tvs-z"><div class="tvs-w" style="text-align:right;color:${a > b ? 'var(--accent)' : 'var(--text)'}">${esc(r.werte[0])}</div>
      <div class="tvs-bar l"><i style="width:${pa}%;background:${a >= b ? 'var(--accent)' : 'var(--t-verl, #3B5A48)'}"></i></div><div class="tvs-lab">${esc(r.label)}</div>
      <div class="tvs-bar"><i style="width:${pb}%;background:${b >= a ? 'var(--amber)' : 'var(--t-verl, #6B5320)'}"></i></div><div class="tvs-w" style="color:${b > a ? 'var(--amber)' : 'var(--text)'}">${esc(r.werte[1])}</div></div>`;
  }).join('');
  let el = document.getElementById('tvstat');
  if (!el) { el = document.createElement('div'); el.id = 'tvstat'; document.body.appendChild(el); }
  el.innerHTML = `<div class="tvs-dunkel"></div><div class="tvs-tafel" role="dialog" aria-label="Match-Statistik">
    <div class="tvs-kopf"><span class="tvs-tab">MATCH-STATISTIK</span><span>NACH ${esc(t.nach.toUpperCase())} · STAND ${esc(t.stand)}</span></div>
    <div class="tvs-namen"><div style="justify-content:flex-end;border-color:var(--accent)"><span class="num">${esc(t.namen[0])}</span>${flagge(t.laender[0], 48, 32)}</div><div></div>
      <div style="border-color:var(--amber)">${flagge(t.laender[1], 48, 32)}<span class="num">${esc(t.namen[1])}</span></div></div>
    <div class="tvs-zeilen">${zeilen}</div></div>`;
  el.className = 'an';
  const weg = () => { el.className = 'weg'; document.removeEventListener('keydown', weg, true); setTimeout(() => { if (el.className === 'weg') el.className = ''; }, 500); };
  el.onclick = weg;
  document.addEventListener('keydown', weg, true);
  clearTimeout(el._t); el._t = setTimeout(weg, 12000);
}

let serverId = null;
function uebernehmen(z) {
  if (!z || z.fehler) return;
  if (z.server_id) {
    if (serverId && z.server_id !== serverId) { location.reload(); return; }   // App wurde neu gestartet (Update)
    serverId = z.server_id;
  }
  const erst = Z === null;
  Z = z;
  if (erst) { letzterEffekt = z.effekt && z.effekt.id; letzteEinbl = z.einblendung && z.einblendung.id; letzteTvStat = z.tv_stat && z.tv_stat.id; letzterStatwert = z.statwert && z.statwert.id; letzterReplay = z.replay && z.replay.id; letzteMeldung = z.meldung && z.meldung.id; }
  if (z.tv_stat && z.tv_stat.id !== letzteTvStat) { letzteTvStat = z.tv_stat.id; if (!REMOTE) setTimeout(() => tvStatZeigen(z.tv_stat), 5800); }
  if (z.statwert && z.statwert.id !== letzterStatwert) { letzterStatwert = z.statwert.id; statwertBis = Date.now() + 5000; setTimeout(rendern, 5100); }
  if (z.effekt && z.effekt.id !== letzterEffekt) { letzterEffekt = z.effekt.id; if (!REMOTE) effektZeigen(z.effekt); }
  if (z.meldung && z.meldung.id !== letzteMeldung) { letzteMeldung = z.meldung.id; meldungZeigen(z.meldung); }
  if (z.replay && z.replay.id !== letzterReplay) {
    letzterReplay = z.replay.id;
    const r = z.replay;
    if (!REMOTE && r.bild && (z.einstellungen || {}).replay !== false) replayStarten(r);
    if (REMOTE && r.mensch && r.einsehen) setTimeout(() => { if (Z && Z.replay && Z.replay.id === r.id) siegdartKarte(r); }, 1800);
  }
  if (!z.replay && !$modal.hidden && document.getElementById('sd-ok')) $modal.hidden = true;
  if (z.einblendung && z.einblendung.id !== letzteEinbl) {
    letzteEinbl = z.einblendung.id;
    setTimeout(() => { einblBis = Date.now() + 4500; rendern(); setTimeout(rendern, 4600); }, 1200);
  }
  if (z.version !== letzteVersion || z.bildschirm !== gezeigt) { letzteVersion = z.version; rendern(); }
  if (!REMOTE && z.online) reaktionZeigen();
}
setInterval(laden, 300);
laden();

function skalieren() {
  document.querySelectorAll('.sb, .buehne2, #tafel .tf, .rp-buehne').forEach((b) => {
    const s = Math.min(innerWidth / 1600, innerHeight / 900);
    b.style.transform = `translate(${(innerWidth - 1600 * s) / 2}px, ${(innerHeight - 900 * s) / 2}px) scale(${s})`;
  });
}
addEventListener('resize', skalieren);

let restAlt = {}, dranAlt = null;
function restAnimieren() {
  // Restpunkte zaehlen sichtbar herunter statt zu springen
  document.querySelectorAll('[data-rest]').forEach((el) => {
    const k = el.dataset.rest, neu = +el.dataset.wert, alt = restAlt[k];
    restAlt[k] = neu;
    if (alt === undefined || alt === neu || BEWEGUNG_AUS) return;
    const start = performance.now(), dauer = 650;
    const knoten = el.firstChild;
    const schritt = (t) => {
      const f = Math.min(1, (t - start) / dauer), e = 1 - Math.pow(1 - f, 3);
      if (knoten) knoten.nodeValue = Math.round(alt + (neu - alt) * e);
      if (f < 1) requestAnimationFrame(schritt);
    };
    requestAnimationFrame(schritt);
  });
}
const BEWEGUNG_AUS = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function rendern() {
  if (!Z) return;
  const b = Z.bildschirm;
  if (b === 'menue') {
    menueRendern();
    if (!REMOTE) {
      if (tutSchritt >= 0) tutorialNachRendern();
      else if (!tutorialGesehen()) setTimeout(() => { if (Z && Z.bildschirm === 'menue' && tutSchritt < 0 && !tutorialGesehen()) tutorialStart(); }, 900);
    }
  } else if (tutSchritt >= 0) tutorialEnde();
  else if (b === 'setup') { if (gezeigt !== 'setup') { setupStart(); setupRendern(); } }
  else if (b === 'spiel') { REMOTE ? remoteRendern() : tvRendern(); }
  else if (b === 'ende') { endeRendern(); }
  else if (b === 'wm_setup') { if (gezeigt !== 'wm_setup') { wmSetupStart(); wmSetupRendern(); } }
  else if (b === 'wm') { REMOTE ? wmRemoteRendern() : wmRendern(); }
  else if (b === 'liga_setup') { if (gezeigt !== 'liga_setup') { ligaSetupStart(); ligaSetupRendern(); } }
  else if (b === 'liga') { ligaRendern(); }
  else if (b === 'pairs_setup') { if (gezeigt !== 'pairs_setup') { pairsSetupStart(); pairsSetupRendern(); } }
  else if (b === 'pairs') { if ($modal.hidden) pairsRendern(); }
  else if (b === 'profile') { if (gezeigt !== 'profile') statistikRendern(); }
  else if (b === 'statistik') { if (gezeigt !== 'statistik') statistikRendern(); }
  else if (b === 'karriere_setup') { if (gezeigt !== 'karriere_setup') { karriereSetupStart(); karriereSetupRendern(); } }
  else if (b === 'karriere') { if ($modal.hidden) karriereRendern(); }
  else if (b === 'online') { if (gezeigt !== 'online') onlineLobbyStart(); if (Z.online || gezeigt !== 'online') onlineLobbyRendern(); }
  else if (b === 'kameras') { kamerasRendern(gezeigt !== 'kameras'); }
  else if (b === 'spielstaende') { if ($modal.hidden) spielstaendeRendern(); }
  else if (b.startsWith('ricky')) { if ($modal.hidden) rickyRendern(); }
  if (b !== 'karriere' || REMOTE) tafelZu();
  if (b !== 'spiel' || REMOTE) { const pe = document.getElementById('pause'); if (pe) pe.remove(); }
  if (b !== gezeigt && !BEWEGUNG_AUS) {
    $app.classList.remove('wechsel'); void $app.offsetWidth; $app.classList.add('wechsel');
    $app.addEventListener('animationend', () => $app.classList.remove('wechsel'), { once: true });
  }
  themaAnwenden();
  if (b !== gezeigt) schonerReset();
  gezeigt = b;
}

// ============================================================ Setup
const musikName = () => (Z && Z.musik_quelle === 'spotify') ? 'Spotify' : 'Apple Music';

async function songsLaden() {
  try { const r = await (await fetch('/api/walkons', { cache: 'no-store' })).json(); songs = r.songs || []; songFehler = r.fehler; }
  catch (e) { songs = []; songFehler = 'Songliste nicht erreichbar.'; }
  if (Z && Z.bildschirm === 'setup' && $modal.hidden) setupRendern();
}
let setupVorlage = null;
function setupStart() {
  songsLaden();
  profileLaden().then(() => { if (Z && Z.bildschirm === 'setup' && $modal.hidden) setupRendern(); });
  if (setupVorlage === 'training') {
    setupVorlage = null;
    setup = { modus: 'bobs27', optionen: {}, start: 501, fmt: 'best', einheit: 'legs', anzahl: 1, lps: 3, walkons_an: false,
      spieler: [{ name: (profilListe[0] && profilListe[0].name) || '', spitzname: '', land: 'GER', inn: 'straight', out: 'double' }] };
    return;
  }
  if (setupVorlage === 'cpu') {
    setupVorlage = null;
    setup = { start: 501, fmt: 'best', einheit: 'legs', anzahl: 5, lps: 3, walkons_an: true,
      beginn: 'ausbullen', spieler: [{ name: '', spitzname: '', land: 'GER', inn: 'straight', out: 'double' }, { name: 'Computer', spitzname: '', inn: 'straight', out: 'double', bot: 5 }] };
    return;
  }
  setup = Z.config ? JSON.parse(JSON.stringify(Z.config)) : {
    start: 501, fmt: 'best', einheit: 'legs', anzahl: 5, lps: 3, walkons_an: true,
    spieler: [{ name: '', spitzname: '', land: 'GER', inn: 'straight', out: 'double' }, { name: '', spitzname: '', land: 'GER', inn: 'straight', out: 'double' }],
  };
}
function chip(gruppe, wert, aktuell, text, gross = false) {
  return `<button type="button" class="chip${gross ? ' gross' : ''}${String(wert) === String(aktuell) ? ' an' : ''}" data-g="${gruppe}" data-w="${esc(wert)}">${esc(text)}</button>`;
}
function setupRendern() {
  const s = setup;
  const mo = s.modus || 'x01', x01 = mo === 'x01', mitLegs = x01 || MODI[mo].legs;
  const fmtText = (s.fmt === 'best' ? 'Best of ' : 'First to ') + s.anzahl + (s.einheit === 'sets' ? ' Sets · ' + s.lps + ' Legs pro Set' : ' Legs');
  const kopfText = x01 ? s.start + ' · ' + fmtText : MODI[mo].titel + (mitLegs && s.anzahl > 1 ? ' · ' + fmtText : '');
  const io = [['straight', 'Straight'], ['double', 'Double'], ['master', 'Master']];
  const woZeile = (p, i) => {
    if (p.bot) return '';
    if (!songs || songFehler) return '';
    if (p.walkon) return `<button type="button" class="wo-zeile" data-walk="${i}"><span class="mini"><i style="height:10px"></i><i style="height:18px"></i><i style="height:13px"></i></span><b style="font-weight:600">${esc(p.walkon.titel)}</b><span style="color:var(--muted)">${esc(p.walkon.artist)} · ab ${zeit(p.walkon.start || 0)} · ${p.walkon.dauer || 22} s</span><span style="margin-left:auto;color:var(--muted)">Ändern</span></button>`;
    return `<button type="button" class="wo-zeile leer" data-walk="${i}">♪ Walk-on wählen</button>`;
  };
  const landKnopf = (p, i) => `<button type="button" class="land-knopf" data-landwahl="${i}" aria-label="Land wählen">${p.land ? flagge(p.land, 30, 20) : '<span style="color:var(--dim)">–</span>'}<span>${esc((LAENDER.find((l) => l[0] === p.land) || ['', 'Kein Land'])[1])}</span><span style="color:var(--dim)">▾</span></button>`;
  const profiKarte = (p, i) => `
    <div class="sp-karte profi">
      <div class="nr">${i + 1}</div>
      <div style="display:flex;align-items:center;gap:12px;min-width:0;grid-column:2 / 4">${flagge(p.land, 36, 24)}<div style="min-width:0"><div class="num" style="font-weight:800;font-size:28px;text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(p.name)}</div><div style="font-size:13px;color:var(--amber)">${esc(p.spitzname || '')} · Profi</div></div></div>
      <label>STÄRKE<span class="hc"><button type="button" data-pavg="${i}" data-d="-5" aria-label="schwächer">−</button><span class="num">Ø ${Math.round(p.bot_avg)}</span><button type="button" data-pavg="${i}" data-d="5" aria-label="stärker">+</button></span></label>
      <button type="button" class="x" data-weg="${i}" aria-label="${esc(p.name)} entfernen">✕</button>
      <div class="sp-zeile2" style="color:var(--muted);font-size:13px">${p.bot_avg !== p.orig_avg ? `Originalstärke Ø ${p.orig_avg} · ` : ''}Walk-on, MC-Vorstellung und Spielstil kommen automatisch mit.</div>
    </div>`;
  const schattenKarte = (p, i) => {
    const l = p._liste;
    const best = l && l.length ? l.reduce((a, b) => (b.avg > a.avg ? b : a)) : null;
    const letzt = l && l.length ? l[0] : null;
    const vier = l ? l.find((e) => Date.now() / 1000 - e.zeit > 24 * 86400) : null;
    const gewaehlt = !l ? null : p.schatten_art === 'bestes' ? best : p.schatten_art === 'letztes' ? letzt : l.find((e) => e.id === p.schatten_art);
    const chip = (art, text) => `<button type="button" class="chip${p.schatten_art === art ? ' an sch' : ''}" data-schart="${i}" data-w="${esc(art)}">${text}</button>`;
    const ø = (e) => 'Ø ' + e.avg.toFixed(1).replace('.', ',');
    const inhalt = !p.schatten_von ? '<div style="font-size:15px;color:var(--muted)">Trag zuerst oben deinen Namen ein.</div>'
      : !l ? '<div style="font-size:15px;color:var(--muted)">Lade gespeicherte Matches …</div>'
      : !l.length ? `<div style="font-size:15px;color:var(--muted)">Von ${esc(p.schatten_von)} ist noch kein X01-Match gespeichert. Ab jetzt wird jedes Match aufgezeichnet – spiel ein paar, dann gibt es deinen Schatten.</div>`
      : `<div class="chips">${chip('bestes', 'Bester Abend · ' + ø(best))}${letzt.id !== best.id ? chip('letztes', 'Letztes Match · ' + ø(letzt)) : ''}${vier && vier.id !== best.id && vier.id !== letzt.id ? chip(vier.id, 'Vor ' + Math.round((Date.now() / 1000 - vier.zeit) / 604800) + ' Wochen · ' + ø(vier)) : ''}<button type="button" class="chip${gewaehlt && ![best.id, letzt.id, vier && vier.id].includes(gewaehlt.id) ? ' an sch' : ''}" data-schliste="${i}">Liste …</button></div>
        <div style="font-size:15px;color:var(--muted)">Spielt exakt deine Würfe von damals nach – Aufnahme für Aufnahme.${gewaehlt ? ' ' + gewaehlt.legs + ' Legs gespeichert.' : ''}</div>`;
    return `
    <div class="sp-karte schatten-karte">
      <div class="nr">${i + 1}</div>
      <div style="grid-column:2/-1;display:flex;flex-direction:column;gap:12px;min-width:0;padding-right:56px">
        <div style="display:flex;align-items:center;gap:14px;min-width:0"><span class="sch-tag">SCHATTEN</span><span class="num sch-name">${esc((p.schatten_von || '?').toUpperCase())}${gewaehlt ? ' · ' + esc(gewaehlt.datum.slice(0, 6)) : ''}</span></div>
        ${inhalt}
      </div>
      <button type="button" class="x" data-weg="${i}" aria-label="Schatten entfernen" style="position:absolute;right:16px;top:16px">✕</button>
    </div>`;
  };
  const team = x01 && s.team;
  const vergeben = new Set(s.spieler.map((p) => (p.name || '').trim().toLowerCase()));
  const freieProfile = profilListe.map((p) => p.name).filter((n) => n && !vergeben.has(n.toLowerCase()));
  const teamKopf = (i) => team && (i === 0 || i === 2) ? `<div class="team-kopf"><span class="lab" style="color:${i ? 'var(--amber)' : 'var(--accent)'}">Team ${i / 2 + 1}</span><input type="text" data-teamname="${i / 2}" value="${esc((s.teamnamen || [])[i / 2] || '')}" placeholder="Teamname (optional)" maxlength="22" autocomplete="off"></div>` : '';
  const spielerHtml = s.spieler.map((p, i) => teamKopf(i) + (p.schatten ? schattenKarte(p, i) : p.profi ? profiKarte(p, i) : `
    <div class="sp-karte">
      <div class="nr">${i + 1}</div>
      <label>${p.bot ? 'COMPUTER' : 'NAME'}<input type="text" data-name="${i}" value="${esc(p.name)}" placeholder="${p.bot ? 'Computer' : 'Spieler ' + (i + 1)}" maxlength="16" autocomplete="off" ${p.bot ? '' : 'list="profilnamen"'}></label>
      <label>SPITZNAME<input type="text" data-spitz="${i}" value="${esc(p.spitzname || '')}" placeholder="optional" maxlength="20" autocomplete="off" class="klein"></label>
      <label>LAND${landKnopf(p, i)}</label>
      <button type="button" class="x" data-weg="${i}" aria-label="Spieler ${i + 1} entfernen">✕</button>
      <div class="sp-zeile2">
        ${!p.bot && !(p.name || '').trim() && freieProfile.length ? `<div class="sp-profile"><span class="lab">Gespeicherte Spieler</span><div class="chips">${freieProfile.slice(0, 12).map((n) => `<button type="button" class="chip" data-profilwahl="${i}" data-n="${esc(n)}">${esc(n)}</button>`).join('')}</div></div>` : ''}
        ${p.bot ? `<label>STÄRKE<select data-level="${i}" class="auswahl">${LEVEL.slice(1).map((l, k) => `<option value="${k + 1}" ${p.bot === k + 1 ? 'selected' : ''}>Level ${k + 1} · Ø ${l[1]} · ${l[0]}</option>`).join('')}</select></label>` : ''}
        ${x01 ? `<label>STARTPUNKTE<span class="hc">${(p.start || s.start) < s.start ? `<b class="hc-tag">HANDICAP −${s.start - (p.start || s.start)}</b>` : ''}<button type="button" data-hc="${i}" data-d="-50" aria-label="weniger Startpunkte">−</button><span class="num">${p.start || s.start}</span><button type="button" data-hc="${i}" data-d="50" aria-label="mehr Startpunkte">+</button></span></label>
        <label>REIN<span class="chips eng">${io.map(([w, t]) => chip('inn' + i, w, p.inn, t)).join('')}</span></label>
        <label>RAUS<span class="chips eng">${io.map(([w, t]) => chip('out' + i, w, p.out, t)).join('')}</span></label>` : ''}
        ${woZeile(p, i)}
      </div>
    </div>`)).join('');
  const maxSp = team ? 4 : 8;
  const woInfo = songs === null ? `<div style="font-size:14px;color:var(--muted)">Songs aus ${musikName()} werden geladen …</div>`
    : songFehler ? `<div style="font-size:14px;color:var(--amber)">${esc(songFehler)} Lege in ${musikName()} eine Playlist „Walk-ons“ mit euren Songs an.</div>`
      : `<div class="chips">${chip('walkons', 'an', s.walkons_an === false ? 'aus' : 'an', 'Walk-ons an')}${chip('walkons', 'aus', s.walkons_an === false ? 'aus' : 'an', 'Aus')}</div>`;
  $app.innerHTML = `
  <div class="seite">
    <div class="seitenkopf">
      <div style="display:flex;flex-direction:column;gap:6px"><div class="lab">Neues Spiel</div><div class="titel">${esc(kopfText)}</div></div>
      <div style="display:flex;gap:12px;flex-wrap:wrap"><button type="button" class="knopf" id="zummenue" style="min-height:60px">← Menü</button><button type="button" class="knopf" id="zurwm" style="min-height:60px;border-color:var(--amber);color:var(--amber);font-family:var(--num);font-weight:800;font-size:24px;letter-spacing:2px;text-transform:uppercase">🏆 Darts-WM</button>
      <button type="button" class="knopf haupt" id="start">Spiel starten →</button></div>
    </div>
    <div class="zwei" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,480px),1fr))">
      <div class="card block">
        ${modusSetupHtml(s)}
        ${x01 ? `<div class="gruppe"><div class="lab">Spielart</div><div class="chips">${chip('team', 'einzel', s.team ? 'doppel' : 'einzel', 'Einzel')}${chip('team', 'doppel', s.team ? 'doppel' : 'einzel', 'Doppel · 2 gegen 2')}</div>
          ${s.team ? '<div style="font-size:14px;color:var(--muted);line-height:1.5">Ein gemeinsamer Rest pro Team. Abwechselnd wirft je ein Spieler eine Aufnahme: Team 1 Spieler 1 → Team 2 Spieler 1 → Team 1 Spieler 2 → Team 2 Spieler 2.</div>' : ''}</div>` : ''}
        ${x01 ? `<div class="gruppe"><div class="lab">Startpunktzahl</div><div class="chips">
          ${[101, 201, 301, 401, 501, 701, 901, 1001].map((d) => chip('start', d, s.start, d, true)).join('')}</div></div>` : ''}
        ${mitLegs ? `<div class="gruppe"><div class="lab">Format</div><div class="chips">
          ${chip('fmt', 'first', s.fmt, 'First to')}${chip('fmt', 'best', s.fmt, 'Best of')}<span style="width:12px"></span>
          ${chip('einheit', 'legs', s.einheit, 'Legs')}${x01 ? chip('einheit', 'sets', s.einheit, 'Sets') : ''}</div>
          <div class="zwei" style="gap:10px;grid-template-columns:repeat(auto-fit,minmax(240px,1fr))">
            <div class="stepper"><span>Anzahl ${s.einheit === 'sets' ? 'Sets' : 'Legs'}</span><span style="display:flex;align-items:center;gap:14px"><button type="button" data-step="anzahl" data-d="-1" aria-label="weniger">−</button><span class="wert">${s.anzahl}</span><button type="button" data-step="anzahl" data-d="1" aria-label="mehr">+</button></span></div>
            ${s.einheit === 'sets' ? `<div class="stepper"><span>Legs pro Set (First to)</span><span style="display:flex;align-items:center;gap:14px"><button type="button" data-step="lps" data-d="-1" aria-label="weniger">−</button><span class="wert">${s.lps}</span><button type="button" data-step="lps" data-d="1" aria-label="mehr">+</button></span></div>` : ''}
          </div></div>` : ''}
        ${mitLegs && x01 ? `<div class="gruppe"><div class="lab">Tiebreak (2 Legs Vorsprung)</div><div class="chips">
          ${chip('tiebreak', 'aus', s.tiebreak || 'aus', 'Aus')}${s.einheit === 'sets' ? chip('tiebreak', 'letzter', s.tiebreak || 'aus', 'Im letzten Satz') + chip('tiebreak', 'match', s.tiebreak || 'aus', 'In jedem Satz') : chip('tiebreak', 'match', s.tiebreak || 'aus', 'An')}</div>
          ${s.tiebreak && s.tiebreak !== 'aus' ? `<div class="chips" style="align-items:center"><span style="font-size:14px;color:var(--muted)">Nach 2 Extra-Legs Gleichstand:</span>${chip('tbsd', 'ja', s.tb_sudden === false ? 'nein' : 'ja', 'Nächstes Leg entscheidet')}${chip('tbsd', 'nein', s.tb_sudden === false ? 'nein' : 'ja', 'Weiter bis 2 vorne')}</div>` : ''}
          <div style="font-size:14px;color:var(--muted);line-height:1.5">Wie im World Matchplay: gewonnen ist erst mit zwei Legs Vorsprung.</div></div>` : ''}
        ${team ? '' : `<div class="gruppe"><div class="lab">Wer beginnt</div><div class="chips">${chip('beginn', 'reihenfolge', s.beginn || 'reihenfolge', 'Reihenfolge')}${chip('beginn', 'ausbullen', s.beginn || 'reihenfolge', 'Ausbullen')}</div></div>`}
        <div class="gruppe"><div class="lab">Walk-ons</div>${woInfo}</div>
      </div>
      <div class="card block" style="gap:12px">
        <div style="display:flex;justify-content:space-between;align-items:center"><div class="lab">Spieler</div><div style="font-size:14px;color:var(--muted)">${team ? 'Spieler 1+2 = Team 1, Spieler 3+4 = Team 2' : 'Reihenfolge = Wurfreihenfolge im 1. Leg'}</div></div>
        ${spielerHtml}
        ${s.spieler.length >= maxSp ? '<div style="display:none"><button id="plus"></button><button id="plusbot"></button><button id="plusprofi"></button></div>' : `<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px"><button type="button" class="knopf" id="plus" style="border-style:dashed">+ Spieler hinzufügen</button><button type="button" class="knopf" id="plusbot" style="border-style:dashed">+ Computer hinzufügen</button></div>
        <button type="button" class="knopf" id="plusprofi" style="border-style:dashed;border-color:var(--amber);color:var(--amber)">+ Profi als Gegner (Littler, Wright …)</button>
        ${x01 && !s.team && !s.spieler.some((p) => p.schatten) ? '<button type="button" class="knopf" id="plusschatten" style="border-style:dashed;border-color:var(--schatten);color:var(--schatten)">+ Schatten: gegen dich selbst von früher</button>' : ''}`}
      </div>
    </div>
  </div>`;
  $app.querySelectorAll('[data-g]').forEach((el) => el.onclick = () => {
    const g = el.dataset.g, w = el.dataset.w;
    if (modusSetupKlick(s, g, w)) { setupRendern(); return; }
    if (g === 'start') { s.start = +w; s.spieler.forEach((p) => delete p.start); } else if (g === 'fmt') s.fmt = w; else if (g === 'einheit') s.einheit = w;
    else if (g === 'walkons') s.walkons_an = w === 'an';
    else if (g === 'beginn') s.beginn = w;
    else if (g === 'team') {
      s.team = w === 'doppel';
      if (s.team) {
        s.spieler = s.spieler.slice(0, 4);
        while (s.spieler.length < 4) s.spieler.push({ name: '', spitzname: '', land: 'GER', inn: 'straight', out: 'double' });
        s.teamnamen = s.teamnamen || ['', ''];
      }
    }
    else if (g === 'tiebreak') s.tiebreak = w === 'aus' ? null : w;
    else if (g === 'tbsd') s.tb_sudden = w === 'ja';
    else if (g.startsWith('inn')) s.spieler[+g.slice(3)].inn = w; else if (g.startsWith('out')) s.spieler[+g.slice(3)].out = w;
    setupRendern();
  });
  $app.querySelectorAll('[data-step]').forEach((el) => el.onclick = () => {
    const k = el.dataset.step, max = k === 'lps' ? 9 : 21;
    s[k] = Math.max(1, Math.min(max, s[k] + +el.dataset.d)); setupRendern();
  });
  $app.querySelectorAll('[data-name]').forEach((el) => el.oninput = () => { s.spieler[+el.dataset.name].name = el.value; });
  $app.querySelectorAll('[data-teamname]').forEach((el) => el.oninput = () => { s.teamnamen = s.teamnamen || ['', '']; s.teamnamen[+el.dataset.teamname] = el.value; });
  $app.querySelectorAll('[data-spitz]').forEach((el) => el.oninput = () => { s.spieler[+el.dataset.spitz].spitzname = el.value; });
  $app.querySelectorAll('[data-hc]').forEach((el) => el.onclick = () => {
    const p = s.spieler[+el.dataset.hc];
    const neu = Math.max(101, Math.min(s.start, (p.start || s.start) + +el.dataset.d));
    if (neu >= s.start) delete p.start; else p.start = neu;
    setupRendern();
  });
  if (!document.getElementById('profilnamen')) { const dl = document.createElement('datalist'); dl.id = 'profilnamen'; document.body.appendChild(dl); }
  document.getElementById('profilnamen').innerHTML = profilListe.map((p) => `<option value="${esc(p.name)}">`).join('');
  $app.querySelectorAll('[data-name]').forEach((el) => el.addEventListener('change', () => { const p = s.spieler[+el.dataset.name]; if (!p.bot && profilUebernehmen(p)) setupRendern(); }));
  $app.querySelectorAll('[data-profilwahl]').forEach((el) => el.onclick = () => { const p = s.spieler[+el.dataset.profilwahl]; p.name = el.dataset.n; profilUebernehmen(p); setupRendern(); });
  $app.querySelectorAll('[data-landwahl]').forEach((el) => el.onclick = () => landWaehlen(s.spieler[+el.dataset.landwahl], setupRendern));
  $app.querySelectorAll('[data-level]').forEach((el) => el.onchange = () => { s.spieler[+el.dataset.level].bot = +el.value; });
  $app.querySelectorAll('[data-walk]').forEach((el) => el.onclick = () => pickerOeffnen(setup.spieler[+el.dataset.walk], setupRendern));
  $app.querySelectorAll('[data-weg]').forEach((el) => el.onclick = () => { if (s.spieler.length > 1) { s.spieler.splice(+el.dataset.weg, 1); setupRendern(); } });
  document.getElementById('plus').onclick = () => { if (s.spieler.length < maxSp) { s.spieler.push({ name: '', spitzname: '', land: 'GER', inn: 'straight', out: 'double' }); setupRendern(); } };
  document.getElementById('plusbot').onclick = () => {
    if (s.spieler.length >= maxSp) return;
    const n = s.spieler.filter((p) => p.bot).length;
    s.spieler.push({ name: n ? 'Computer ' + (n + 1) : 'Computer', spitzname: '', inn: 'straight', out: 'double', bot: 5 }); setupRendern();
  };
  document.getElementById('plusprofi').onclick = () => {
    if (s.spieler.length >= maxSp) return;
    const weiter = () => profiWaehlen(s.spieler.filter((p) => p.profi).map((p) => p.name), 'Profi als Gegner wählen', (n) => {
      const pr = alleProfis().find((x) => x.name === n);
      if (!pr) return;
      s.spieler.push({ name: pr.name, spitzname: pr.spitzname || '', land: pr.land || '', inn: 'straight', out: 'double', profi: true, bot_avg: pr.avg, orig_avg: pr.avg });
      setupRendern();
    });
    if (wmProfis) weiter(); else wmProfisLaden().then(weiter);
  };
  const schattenLaden = async (p) => {
    try { p._liste = await (await fetch('/api/schatten?name=' + encodeURIComponent(p.schatten_von), { cache: 'no-store' })).json(); } catch (e) { p._liste = []; }
    setupRendern();
  };
  const ps = document.getElementById('plusschatten');
  if (ps) ps.onclick = () => {
    if (s.spieler.length >= maxSp) return;
    const mensch = s.spieler.find((p) => !p.bot && !p.profi && !p.schatten && (p.name || '').trim());
    s.spieler.push({ schatten: true, schatten_von: mensch ? mensch.name.trim() : '', schatten_art: 'bestes', name: mensch ? mensch.name.trim() : 'Schatten', inn: 'straight', out: 'double' });
    setupRendern();
  };
  $app.querySelectorAll('[data-schart]').forEach((el) => el.onclick = () => { s.spieler[+el.dataset.schart].schatten_art = el.dataset.w; setupRendern(); });
  $app.querySelectorAll('[data-schliste]').forEach((el) => el.onclick = () => {
    const p = s.spieler[+el.dataset.schliste];
    $modal.innerHTML = `<div class="card box" style="width:min(640px,94vw);max-height:84vh;display:flex;flex-direction:column;gap:12px"><div class="lab">Schatten wählen · ${esc(p.schatten_von)}</div>
      <div style="overflow:auto;display:flex;flex-direction:column;gap:6px">${(p._liste || []).map((e) => `<button type="button" class="knopf" data-schid="${esc(e.id)}" style="display:flex;justify-content:space-between;gap:16px;text-align:left${p.schatten_art === e.id ? ';border-color:var(--schatten);color:var(--schatten)' : ''}"><span>${esc(e.datum)} · ${esc(e.modus || 'Spiel')}</span><span>Ø ${e.avg.toFixed(2)} · ${e.legs} Legs</span></button>`).join('')}</div>
      <button type="button" class="knopf klein" id="sch-zu">Abbrechen</button></div>`;
    $modal.hidden = false;
    $modal.querySelectorAll('[data-schid]').forEach((b) => b.onclick = () => { p.schatten_art = b.dataset.schid; $modal.hidden = true; setupRendern(); });
    document.getElementById('sch-zu').onclick = () => { $modal.hidden = true; };
  });
  const schattenAbgleich = () => s.spieler.forEach((p) => {
    if (!p.schatten) return;
    // Der Schatten gehoert immer zum ersten echten Spieler (Name kann sich im Setup noch aendern)
    const m = s.spieler.find((q) => !q.bot && !q.profi && !q.schatten && (q.name || '').trim());
    const n = m ? m.name.trim() : '';
    if (n !== p.schatten_von) { p.schatten_von = n; p.name = n || 'Schatten'; p._liste = undefined; }
    if (p.schatten_von && p._liste === undefined) { p._liste = null; schattenLaden(p); }
  });
  schattenAbgleich();
  $app.querySelectorAll('[data-name]').forEach((el) => el.addEventListener('change', () => { if (s.spieler.some((p) => p.schatten)) { schattenAbgleich(); setupRendern(); } }));
  $app.querySelectorAll('[data-pavg]').forEach((el) => el.onclick = () => { const p = s.spieler[+el.dataset.pavg]; p.bot_avg = Math.max(20, Math.min(112, p.bot_avg + +el.dataset.d)); setupRendern(); });
  document.getElementById('zurwm').onclick = () => aktion('wm_oeffnen');
  document.getElementById('zummenue').onclick = () => aktion('menue');
  document.getElementById('start').onclick = () => {
    if (!x01 && MODI[mo].min && s.spieler.length < MODI[mo].min) return;
    if (team && s.spieler.length !== 4) return;
    if (s.spieler.some((p) => p.schatten && (!p.schatten_von || !p._liste || !p._liste.length))) return;
    if (!x01 || !s.team) delete s.team;
    s.spieler.forEach((p, i) => { p.name = (p.name || '').trim() || (p.bot ? 'Computer' : 'Spieler ' + (i + 1)); p.spitzname = (p.spitzname || '').trim(); });
    aktion('setup', { config: { ...s, spieler: s.spieler.map(({ _liste, ...p }) => p) } });
  };
}

// ------------------------------------------------------------ Land-Auswahl
function landWaehlen(p, fertig) {
  $modal.innerHTML = `<div class="card box" style="width:min(640px,94vw)"><div class="lab">Land wählen · ${esc(p.name || 'Spieler')}</div>
    <div class="land-raster">${LAENDER.map(([k, n]) => `<button type="button" class="land-wahl${p.land === k ? ' an' : ''}" data-l="${k}">${flagge(k, 44, 30)}<span>${n}</span></button>`).join('')}
      <button type="button" class="land-wahl${!p.land ? ' an' : ''}" data-l=""><span style="width:44px;text-align:center;color:var(--dim)">–</span><span>Kein Land</span></button></div>
    <button type="button" class="knopf klein" id="land-zu">Abbrechen</button></div>`;
  $modal.hidden = false;
  $modal.querySelectorAll('[data-l]').forEach((el) => el.onclick = () => { p.land = el.dataset.l; $modal.hidden = true; fertig(); });
  document.getElementById('land-zu').onclick = () => { $modal.hidden = true; };
}

// ------------------------------------------------------------ Walk-on-Auswahl
function welle(id, n, von, bis) {
  let h = 0; for (const ch of String(id)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  let out = '';
  for (let i = 0; i < n; i++) {
    h = (h * 1103515245 + 12345) >>> 0;
    const hoehe = 18 + Math.abs(Math.sin(i * 0.21)) * 34 + (h % 30);
    out += `<i class="${i >= von && i <= bis ? 'an' : ''}" style="height:${hoehe}px"></i>`;
  }
  return out;
}
// ------------------------------------------------------------ Walk-on: Songauswahl und Editor
// Songliste (Playlist „Walk-ons“): Klick auf einen Song -> weiter(song)
function songWahl(titel, aktuell, weiter, zurueck, lab = 'Walk-on-Song wählen') {
  const st = { suche: '', treffer: [], gesucht: '' };
  const spotify = () => Z && Z.musik_quelle === 'spotify';
  let timer = null;
  const zeichnen = () => {
    const liste = (songs || []).filter((so) => (so.titel + ' ' + so.artist).toLowerCase().includes(st.suche.toLowerCase()));
    modalSetzen(`<div class="picker" role="dialog" aria-label="${esc(lab)}" style="grid-template-rows:auto minmax(0,1fr)">
      <div class="pk-kopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab">${esc(lab)}</div><div class="titel" style="font-size:40px">${esc(titel || 'Spieler')}</div></div>
        <button type="button" class="x" id="sw-zu" aria-label="Zurück" style="width:44px;height:44px;border-radius:8px;border:1px solid var(--line);background:transparent;color:var(--muted)">✕</button></div>
      <div class="pk-liste" style="border-right:0">
        <label class="suche"><span aria-hidden="true" style="color:var(--muted)">⌕</span><input id="sw-suche" placeholder="Song oder Interpret suchen" value="${esc(st.suche)}" autocomplete="off"></label>
        <div style="font-size:13px;color:var(--muted)">${(songs || []).length} Songs aus deiner Playlist „Walk-ons“ · ▶ hört kurz rein, ein Klick auf den Song wählt ihn</div>
        ${liste.map((so) => `<div class="sz${so.id === aktuell ? ' an' : ''}" data-sel="${so.id}" role="button" tabindex="0">
          <button type="button" class="play" data-hoer="${so.id}" aria-label="${esc(so.titel)} vorhören"><svg aria-hidden="true" width="14" height="14" viewBox="0 0 14 14"><path d="M3 1.5 L12 7 L3 12.5 Z" fill="#F2F5F3"/></svg></button>
          <div style="min-width:0"><div class="t">${esc(so.titel)}</div><div class="a">${esc(so.artist)}</div></div>
          <div style="font-size:14px;color:var(--muted);text-align:right">${zeit(so.dauer)}</div><div></div></div>`).join('') || (spotify() && st.suche.length >= 3 ? '' : '<div style="color:var(--muted)">Kein Song gefunden.</div>')}
        ${spotify() && st.suche.length >= 3 ? `<div class="lab" style="margin-top:8px">Weitere Treffer bei Spotify</div>
          ${st.gesucht !== st.suche ? '<div style="color:var(--muted)">Suche …</div>' : st.treffer.filter((t) => !(songs || []).some((x) => x.id === t.id)).map((so) => `<div class="sz" data-neu="${esc(so.id)}" role="button" tabindex="0">
            <button type="button" class="play" data-hoer="${esc(so.id)}" aria-label="${esc(so.titel)} vorhören"><svg aria-hidden="true" width="14" height="14" viewBox="0 0 14 14"><path d="M3 1.5 L12 7 L3 12.5 Z" fill="#F2F5F3"/></svg></button>
            <div style="min-width:0"><div class="t">${esc(so.titel)}</div><div class="a">${esc(so.artist)}</div></div>
            <div style="font-size:14px;color:var(--muted);text-align:right">${zeit(so.dauer)}</div><div style="font-size:13px;color:var(--accent);white-space:nowrap">+ Playlist</div></div>`).join('') || '<div style="color:var(--muted)">Nichts gefunden.</div>'}` : ''}
      </div></div>`);
    document.getElementById('sw-zu').onclick = () => { aktion('vorhoeren_stopp'); zurueck(); };
    const su = document.getElementById('sw-suche');
    su.oninput = () => {
      st.suche = su.value;
      clearTimeout(timer);
      if (spotify() && st.suche.length >= 3) timer = setTimeout(async () => {
        const q = st.suche;
        try { st.treffer = await (await fetch('/api/spotify_suche?q=' + encodeURIComponent(q), { cache: 'no-store' })).json(); } catch (e) { st.treffer = []; }
        st.gesucht = q;
        if (q === st.suche) { zeichnen(); const s3 = document.getElementById('sw-suche'); s3.focus(); s3.setSelectionRange(s3.value.length, s3.value.length); }
      }, 400);
      zeichnen(); const s2 = document.getElementById('sw-suche'); s2.focus(); s2.setSelectionRange(s2.value.length, s2.value.length); };
    $modal.querySelectorAll('[data-hoer]').forEach((el) => el.onclick = (e) => { e.stopPropagation(); aktion('vorhoeren', { id: el.dataset.hoer, start: 0, dauer: 15 }); });
    $modal.querySelectorAll('[data-sel]').forEach((el) => el.onclick = () => {
      aktion('vorhoeren_stopp');
      weiter((songs || []).find((x) => x.id === el.dataset.sel));
    });
    $modal.querySelectorAll('[data-neu]').forEach((el) => el.onclick = (e) => {
      if (e.target.closest('[data-hoer]')) return;
      aktion('vorhoeren_stopp');
      const so = st.treffer.find((x) => x.id === el.dataset.neu);
      if (!so) return;
      aktion('spotify_hinzufuegen', { id: so.id });
      if (songs) songs.push(so);
      weiter(so);
    });
  };
  $modal.hidden = false;
  zeichnen();
}

const PHASE_TEXT = { laden: 'MC-Ansage wird vorbereitet …', intro: 'Intro · MC spricht …', refrain: 'Refrain läuft' };

// Editor für einen Walk-on (eigene Spieler und Profis)
// o: { name, spitz, profi, w: {id,titel,artist,start,dauer,intro_modus,intro_start,schleife,intro_id,intro_titel,intro_artist},
//      songLaenge, introSongs, kannSong, onOk(w), onKein, onZu }

// Sicherung: exportieren, importieren, automatische Sicherungen zurueckholen
async function sicherungDialog() {
  let liste = [];
  try { liste = await (await fetch('/api/sicherungen', { cache: 'no-store' })).json(); } catch (e) { liste = []; }
  let frage = null, meldung = '';
  const datum = (t) => new Date(t * 1000).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  const anlass = (n) => /_match\.zip$/.test(n) ? 'nach einem Match' : /_start\.zip$/.test(n) ? 'beim Start' : /_hand\.zip$/.test(n) ? 'von Hand' : /_vor_wiederherstellen/.test(n) ? 'vor dem Zurückholen' : '';
  const zeichnen = () => {
    modalSetzen(`<div class="card box" style="width:min(680px,94vw);max-height:88vh;overflow:auto"><div class="lab">Sicherung</div>
      <div style="font-size:15px;color:#C9D3CE;line-height:1.5">Profile, Statistiken, Trefferbild, WM, Liga, Karriere, Einstellungen und Kalibrierung. Die App sichert automatisch beim Start und nach jedem Match (die letzten 20 bleiben). Zum Mitnehmen auf einen anderen Rechner oder als Schutz, falls der PC kaputtgeht: exportieren und die Datei z. B. in die Cloud legen.</div>
      ${meldung ? `<div style="padding:10px 14px;border-radius:8px;background:var(--tint);color:var(--accent);font-size:15px">${meldung}</div>` : ''}
      <div style="display:flex;gap:10px;flex-wrap:wrap"><a class="knopf klein" href="/api/export" download style="text-decoration:none;background:var(--accent);border-color:var(--accent);color:var(--ink);font-weight:700">Exportieren (ZIP)</a>
        <label class="knopf klein" style="cursor:pointer">Importieren …<input type="file" id="si-datei" accept=".zip" hidden></label>
        <button type="button" class="knopf klein" id="si-jetzt">Jetzt sichern</button></div>
      <div class="lab" style="margin-top:6px">Automatische Sicherungen</div>
      ${liste.length ? liste.map((x) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;padding:8px 0;border-top:1px solid var(--line)"><span>${datum(x.zeit)} <span style="color:var(--muted);font-size:14px">${anlass(x.name)}</span></span>
        ${frage === x.name ? `<span style="display:flex;gap:8px"><button type="button" class="knopf klein" data-nein="1">Abbrechen</button><button type="button" class="knopf klein" data-ja="${esc(x.name)}" style="background:#E0474C;border-color:#E0474C;color:#fff">Ja, zurückholen</button></span>`
          : `<button type="button" class="knopf klein" data-hol="${esc(x.name)}">Zurückholen</button>`}</div>`).join('') : '<div style="color:var(--muted);font-size:14px">Noch keine Sicherung vorhanden.</div>'}
      <div style="font-size:13px;color:var(--muted)">Beim Zurückholen wird der jetzige Stand vorher selbst noch gesichert. Danach die App einmal neu starten.</div>
      <button type="button" class="knopf klein" id="si-zu">Schließen</button></div>`);
    $modal.hidden = false;
    document.getElementById('si-zu').onclick = () => { $modal.hidden = true; };
    document.getElementById('si-jetzt').onclick = async () => { await aktion('sicherung_jetzt'); liste = await (await fetch('/api/sicherungen', { cache: 'no-store' })).json(); meldung = 'Gesichert.'; zeichnen(); };
    document.getElementById('si-datei').onchange = async (e) => {
      const f = e.target.files[0]; if (!f) return;
      try {
        const r = await fetch('/api/import', { method: 'POST', body: await f.arrayBuffer(), headers: { 'Content-Type': 'application/zip' } });
        const d = await r.json();
        meldung = d.ok ? `Importiert (${d.dateien} Dateien). Bitte die App jetzt einmal neu starten.` : 'Import fehlgeschlagen: ' + esc(d.fehler || '');
      } catch (err) { meldung = 'Import fehlgeschlagen.'; }
      zeichnen();
    };
    $modal.querySelectorAll('[data-hol]').forEach((el) => el.onclick = () => { frage = el.dataset.hol; zeichnen(); });
    $modal.querySelectorAll('[data-nein]').forEach((el) => el.onclick = () => { frage = null; zeichnen(); });
    $modal.querySelectorAll('[data-ja]').forEach((el) => el.onclick = async () => { await aktion('sicherung_wiederherstellen', { name: el.dataset.ja }); frage = null; meldung = 'Zurückgeholt. Bitte die App jetzt einmal neu starten.'; zeichnen(); });
  };
  zeichnen();
}

// Modal neu zeichnen, ohne dass die Ansicht nach oben springt (z. B. im Walk-on-Editor)
function modalSetzen(html) {
  const pfad = (el) => { const p = []; while (el && el !== $modal) { p.unshift([...el.parentNode.children].indexOf(el)); el = el.parentNode; } return p; };
  const finden = (p) => p.reduce((el, i) => (el && el.children[i]) || null, $modal);
  const typ = $modal.firstElementChild ? $modal.firstElementChild.className : null;
  const merken = [[[], $modal.scrollTop]].concat([...$modal.querySelectorAll('*')].filter((e) => e.scrollTop > 0).map((e) => [pfad(e), e.scrollTop]));
  $modal.innerHTML = html;
  if ($modal.firstElementChild && $modal.firstElementChild.className === typ) {
    for (const [p, t] of merken) { const el = p.length ? finden(p) : $modal; if (el) el.scrollTop = t; }
  }
}
function walkonEditor(o) {
  const w = Object.assign({ start: 45, dauer: 22, intro_modus: 'laufen', intro_start: 0, schleife: 8 }, o.w);
  const st = { ziel: 'refrain', mc: 9, mcEcht: false };
  const lang = () => Math.max(30, o.songLaenge || ((songs || []).find((x) => x.id === w.id) || {}).dauer || 240);
  fetch(`/api/mc_dauer?name=${encodeURIComponent(o.name)}&spitz=${encodeURIComponent(o.spitz || '')}&profi=${o.ricky ? 'ricky' : o.profi ? 1 : 0}`, { cache: 'no-store' })
    .then((r) => r.json()).then((d) => { if (d && d.dauer) { st.mc = d.dauer; st.mcEcht = true; zeichnen(); } }).catch(() => {});
  const probeW = () => ({ id: w.id, titel: w.titel, artist: w.artist, start: w.start, dauer: w.dauer, intro_modus: w.intro_modus,
    intro_start: w.intro_start, schleife: w.schleife, intro_id: w.intro_modus === 'lied' ? w.intro_id : null });
  const testen = (bis) => aktion('walkon_testen', { name: o.name, spitzname: o.spitz || '', profi: o.ricky ? 'ricky' : !!o.profi, walkon: probeW(), bis });
  const stopp = () => aktion('vorhoeren_stopp');
  let uhr = null;
  const zu = (f) => { clearInterval(uhr); stopp(); f && f(); };
  const zeichnen = () => {
    const L = lang(), lied = w.intro_modus === 'lied', durch = w.intro_modus === 'durch';
    w.start = Math.max(0, Math.min(L - 5, w.start));
    w.intro_start = Math.max(0, w.intro_start || 0);
    const introLaenge = w.intro_modus === 'schleife' ? w.schleife : st.mc;
    const iA = w.intro_start, iE = w.intro_start + introLaenge;
    const n = 100;
    let bars = '';
    for (let i = 0; i < n; i++) {
      const t = (i + 0.5) / n * L;
      const h = Math.round(16 + Math.abs(Math.sin(i * 0.37 + (w.id || '').length)) * 40 + ((i * 7) % 13));
      const kl = durch ? (t >= iA && t <= iE ? 'intro' : (t > iE && t <= iE + w.dauer) ? 'ref' : '') : (!lied && t >= iA && t <= iE) ? 'intro' : (t >= w.start && t <= w.start + w.dauer) ? 'ref' : '';
      bars += `<i class="${kl}" data-t="${Math.round(t)}" style="height:${h}px"></i>`;
    }
    const skala = []; for (let s = 0; s < L - 20; s += 60) skala.push(zeit(s)); skala.push(zeit(L));
    const pct = (s) => Math.max(0, Math.min(92, s / L * 100)).toFixed(1);
    const introQuelle = lied ? (w.intro_titel ? `Intro-Lied „${esc(w.intro_titel)}“` : 'Intro-Lied (noch keins gewählt)') : 'Intro';
    const schritt1 = durch ? `Song ab ${zeit(w.intro_start)}` : lied ? `${introQuelle} ab ${zeit(w.intro_start)}` : w.intro_modus === 'schleife'
      ? `ab ${zeit(w.intro_start)} · ${w.schleife} s in Schleife, bis der MC fertig ist` : `ab ${zeit(w.intro_start)} · solange der MC spricht`;
    const stepper = (art, wert, farbe) => `<div class="wo-step">${[-5, -1].map((d) => `<button type="button" data-${art}="${d}" aria-label="${-d} s früher">${d}</button>`).join('')}
      <div class="w" style="color:${farbe}">${zeit(wert)}</div>${[1, 5].map((d) => `<button type="button" data-${art}="${d}" aria-label="${d} s später">+${d}</button>`).join('')}</div>`;
    modalSetzen(`<div class="woed" role="dialog" aria-label="Walk-on bearbeiten">
      <div class="kopf2"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab">Walk-on bearbeiten</div><div class="gross">${esc(o.name)}</div></div>
        <div style="display:flex;gap:12px;align-items:center">
          <div style="display:flex;flex-direction:column;align-items:flex-end;gap:2px"><div class="num" style="font-weight:700;font-size:26px;line-height:1.05">${esc(w.titel || '')}</div><div style="font-size:14px;color:var(--muted)">${esc(w.artist || '')} · ${zeit(L)}</div></div>
          ${o.kannSong ? '<button type="button" class="knopf klein" id="we-song">Song ändern</button>' : ''}
          <button type="button" id="we-zu" aria-label="Schließen" style="width:44px;height:44px;border-radius:8px;border:1px solid var(--line);background:transparent;color:var(--muted);font-size:18px">✕</button></div></div>
      <div class="wo-zeit">
        <div style="display:flex;justify-content:space-between;align-items:baseline;gap:10px;flex-wrap:wrap"><div class="lab">Ablauf beim Walk-on</div>
          <div style="font-size:14px;color:var(--muted)">Klick auf den Balken setzt ${durch ? '<b style="color:var(--amber)">den Song-Start</b>' : st.ziel === 'intro' && !lied ? '<b style="color:var(--amber)">den Intro-Start</b>' : '<b style="color:var(--accent)">den Refrain</b>'}</div></div>
        <div class="wo-marker">${durch ? `<span style="left:${pct(iA)}%;color:var(--amber)">▼ Start ${zeit(iA)}</span>` : (lied ? '' : `<span style="left:${pct(iA)}%;color:var(--amber)">▼ Intro ${zeit(iA)}</span>`) + `<span style="left:${pct(w.start)}%;color:var(--accent)">▼ Refrain ${zeit(w.start)}</span>`}</div>
        <div class="wo-balken" id="we-balken">${bars}</div>
        <div class="wo-skala">${skala.map((x) => `<span>${x}</span>`).join('')}</div>
        <div class="wo-schritte">
          <div class="wo-schritt s1"><div class="nr">1</div><div><div style="font-weight:600">${durch ? 'Song läuft, MC stellt vor' : 'Intro läuft, MC stellt vor'}</div><div class="u" style="color:#C9B48A">${schritt1} (Ansage ${st.mcEcht ? '' : 'ca. '}${String(st.mc).replace('.', ',')} s)</div></div></div>
          <div class="wo-schritt s2"><div class="nr">2</div><div><div style="font-weight:600">${durch ? 'Kein Sprung' : 'Sprung'}</div><div class="u">${durch ? 'der Song läuft einfach weiter' : 'genau mit dem Namen'}</div></div></div>
          <div class="wo-schritt s3"><div class="nr">3</div><div><div style="font-weight:600">${durch ? 'Weiterlaufen zum Einlaufen' : 'Refrain zum Einlaufen'}</div><div class="u" style="color:#8FC9A8">${durch ? `nach dem Namen noch ${w.dauer} s, dann ausblenden` : `${zeit(w.start)} – ${zeit(w.start + w.dauer)} · ${w.dauer} s, dann ausblenden`}</div></div></div>
        </div></div>
      <div class="wo-spalten">
        <div class="wo-karte${st.ziel === 'intro' ? ' ziel-intro' : ''}" id="we-k-intro">
          <div class="lab" style="color:var(--amber)">1 · Intro</div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">${[['laufen', 'Anfang des Songs'], ['schleife', 'Anfang in Schleife'], ['lied', 'Eigenes Intro-Lied'], ['durch', 'Song durchlaufen lassen']].map(([k, t]) => `<button type="button" class="wo-rund${w.intro_modus === k ? ' an-i' : ''}" data-im="${k}">${t}</button>`).join('')}</div>
          ${lied ? `<div class="we-zeile"><div><div style="font-weight:600">Intro-Lied</div><div class="u">${w.intro_titel ? esc(w.intro_titel) + (w.intro_artist ? ' – ' + esc(w.intro_artist) : '') : 'noch keins gewählt'}</div></div><button type="button" class="knopf klein" id="we-il">${w.intro_id ? 'Ändern' : 'Lied wählen'}</button></div>` : ''}
          <div class="we-zeile"><div><div style="font-weight:600">${durch ? 'Song startet bei' : lied ? 'Intro-Lied startet bei' : 'Intro startet bei'}</div><div class="u">${durch ? 'ab hier läuft der Song ohne Sprung durch' : 'z. B. Stille am Anfang überspringen'}</div></div>${stepper('is', w.intro_start, 'var(--amber)')}</div>
          ${w.intro_modus === 'schleife' ? `<div class="we-zeile"><div><div style="font-weight:600">Länge der Schleife</div><div class="u">dieser Teil wiederholt sich, bis der MC fertig ist</div></div><div class="wo-step"><button type="button" data-sl="-1" aria-label="kürzer">−1</button><div class="w" style="color:var(--amber)">${w.schleife} s</div><button type="button" data-sl="1" aria-label="länger">+1</button></div></div>` : ''}
          <div style="margin-top:auto;display:flex;gap:10px;flex-wrap:wrap"><button type="button" class="wo-k i" id="we-ih" ${lied && !w.intro_id ? 'disabled' : ''}>▶ Intro anhören</button><button type="button" class="wo-k" id="we-imc">▶ Intro mit MC-Ansage</button></div>
        </div>
        <div class="wo-karte${st.ziel === 'refrain' ? ' ziel-ref' : ''}" id="we-k-ref">
          <div class="lab" style="color:var(--accent)">${durch ? '3 · Nach der Ansage' : '3 · Refrain'}</div>
          ${durch ? '' : `<div class="we-zeile" style="border-top:0"><div><div style="font-weight:600">Refrain ab</div><div class="u">die Stelle, zu der die Musik springt</div></div>${stepper('rs', w.start, 'var(--accent)')}</div>`}
          <div class="we-zeile"${durch ? ' style="border-top:0"' : ''}><div style="font-weight:600">${durch ? 'Weiterlaufen nach dem Namen' : 'Länge'}</div><div style="display:flex;gap:8px">${[...new Set([15, 22, 30, w.dauer])].sort((a, b) => a - b).map((d) => `<button type="button" class="wo-rund${w.dauer === d ? ' an-r' : ''}" data-dauer="${d}">${d} s</button>`).join('')}</div></div>
          <div style="margin-top:auto;display:flex;gap:10px">${durch ? '' : '<button type="button" class="wo-k r" id="we-rh">▶ Refrain anhören</button>'}</div>
        </div>
      </div>
      <div class="wo-fuss">
        <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><button type="button" class="wo-k hell" id="we-test">▶ Kompletten Walk-on testen</button><button type="button" class="wo-k" id="we-stopp" style="height:52px">■ Stopp</button><span class="wo-status" id="we-status"></span></div>
        <div style="display:flex;gap:10px">${o.onKein ? '<button type="button" class="wo-k" id="we-kein" style="height:52px;color:var(--muted)">Kein Walk-on</button>' : ''}<button type="button" class="wo-k ok" id="we-ok">Übernehmen</button></div>
      </div></div>`);
    const q = (id) => document.getElementById(id);
    q('we-zu').onclick = () => zu(o.onZu);
    if (q('we-song')) q('we-song').onclick = () => { clearInterval(uhr); stopp(); songWahl(o.name, w.id, (so) => {
      if (so) Object.assign(w, { id: so.id, titel: so.titel, artist: so.artist }); o.songLaenge = so ? so.dauer : o.songLaenge; offen();
    }, offen); };
    q('we-k-intro').onclick = (e) => { if (st.ziel !== 'intro' && !e.target.closest('button,select')) { st.ziel = 'intro'; zeichnen(); } };
    q('we-k-ref').onclick = (e) => { if (st.ziel !== 'refrain' && !e.target.closest('button,select')) { st.ziel = 'refrain'; zeichnen(); } };
    q('we-balken').onclick = (e) => {
      const el = e.target.closest('[data-t]'); if (!el) return;
      const t = +el.dataset.t;
      if (durch) w.intro_start = Math.max(0, Math.min(t, L - 10));
      else if (st.ziel === 'intro' && !lied) w.intro_start = Math.max(0, Math.min(t, w.start - 4)); else w.start = t;
      zeichnen();
    };
    $modal.querySelectorAll('[data-im]').forEach((el) => el.onclick = () => { w.intro_modus = el.dataset.im; st.ziel = 'intro'; zeichnen(); });
    $modal.querySelectorAll('[data-is]').forEach((el) => el.onclick = () => { w.intro_start = Math.max(0, w.intro_start + +el.dataset.is); st.ziel = 'intro'; zeichnen(); });
    $modal.querySelectorAll('[data-sl]').forEach((el) => el.onclick = () => { w.schleife = Math.max(4, Math.min(30, w.schleife + +el.dataset.sl)); zeichnen(); });
    $modal.querySelectorAll('[data-rs]').forEach((el) => el.onclick = () => { w.start = Math.max(0, w.start + +el.dataset.rs); st.ziel = 'refrain'; zeichnen(); });
    $modal.querySelectorAll('[data-dauer]').forEach((el) => el.onclick = () => { w.dauer = +el.dataset.dauer; zeichnen(); });
    const il = q('we-il');
    if (il) il.onclick = () => { clearInterval(uhr); stopp(); songWahl(o.name, w.intro_id, (so) => {
      if (so) Object.assign(w, { intro_id: so.id, intro_titel: so.titel, intro_artist: so.artist });
      st.ziel = 'intro'; offen();
    }, offen, 'Intro-Lied wählen'); };
    q('we-ih').onclick = () => aktion('vorhoeren', { id: lied ? w.intro_id : w.id, start: w.intro_start, dauer: Math.max(8, Math.ceil(introLaenge)) });
    q('we-imc').onclick = () => testen('intro');
    if (q('we-rh')) q('we-rh').onclick = () => aktion('vorhoeren', { id: w.id, start: w.start, dauer: w.dauer });
    q('we-test').onclick = () => testen(null);
    q('we-stopp').onclick = stopp;
    if (q('we-kein')) q('we-kein').onclick = () => zu(o.onKein);
    q('we-ok').onclick = () => zu(() => o.onOk(Object.assign({}, w, durch ? { start: w.intro_start } : {}, { intro_id: lied ? w.intro_id : (w.intro_id || null) })));
  };
  const offen = () => {
    $modal.hidden = false; zeichnen();
    clearInterval(uhr);
    uhr = setInterval(() => {   // Status der Probe anzeigen (kommt über den normalen Zustand)
      const s = document.getElementById('we-status');
      if (!s) { clearInterval(uhr); return; }
      const t = Z && Z.walkon_test && Z.walkon_test.name === o.name ? PHASE_TEXT[Z.walkon_test.phase] || '' : '';
      if (s.textContent !== t) s.textContent = t;
    }, 300);
  };
  offen();
}

// Walk-on eines eigenen Spielers wählen/bearbeiten (Setup, WM, Liga, Profil)
function pickerOeffnen(p, fertig) {
  const editor = (so) => {
    const alt = p.walkon || {};
    walkonEditor({
      name: p.name || 'Spieler', spitz: p.spitzname || '', profi: false, kannSong: true,
      songLaenge: so ? so.dauer : null,
      w: Object.assign({}, alt, so ? { id: so.id, titel: so.titel, artist: so.artist } : {}),
      onOk: (w) => { p.walkon = w; $modal.hidden = true; fertig(); },
      onKein: () => { p.walkon = null; $modal.hidden = true; fertig(); },
      onZu: () => { $modal.hidden = true; fertig(); },
    });
  };
  if (p.walkon && p.walkon.id) editor(null);
  else songWahl(p.name, null, editor, () => { $modal.hidden = true; fertig(); });
}

// Einstellungen › Walk-ons: alle anhören und bearbeiten
async function walkonListe() {
  $modal.innerHTML = '<div class="card box"><div class="lab">Walk-ons</div><div style="color:var(--muted)">Lade Playlist …</div></div>';
  $modal.hidden = false;
  if (songs === null) await songsLaden();
  let profis = { spieler: [], songs: [] }, eigene = [];
  try { profis = await (await fetch('/api/profi_walkons', { cache: 'no-store' })).json(); } catch (e) { profis = { spieler: [], fehler: 'Server nicht erreichbar', songs: [] }; }
  try { eigene = await (await fetch('/api/profile', { cache: 'no-store' })).json(); } catch (e) { eigene = []; }
  let tab = 'eigene', zuletzt = '', uhr = null;
  const introText = (m, s) => ({ laufen: 'Anfang', schleife: 'Schleife', lied: 'Intro-Lied', durch: 'Durchlaufen' }[m || 'laufen'] || 'Anfang') + ((m || 'laufen') !== 'lied' && s ? ' ab ' + zeit(s) : '');
  const profiW = (p) => ({ id: p.id, titel: p.song, artist: p.artist, start: p.refrain, dauer: p.walkon_dauer || 24, intro_modus: p.intro_modus,
    intro_start: p.intro_start || 0, schleife: p.schleife || 8, intro_id: p.intro_id, intro_titel: p.intro_song, intro_artist: p.intro_artist });
  const reihen = () => tab === 'eigene'
    ? eigene.map((p) => ({ name: p.name, spitz: p.spitzname, song: p.walkon ? p.walkon.titel : 'kein Walk-on', artist: p.walkon ? p.walkon.artist : '',
        intro: p.walkon ? introText(p.walkon.intro_modus, p.walkon.intro_start) : '–', refrain: p.walkon ? zeit(p.walkon.start || 45) : '–', w: p.walkon, profi: false, p }))
    : (profis.spieler || []).map((p) => ({ name: p.name, spitz: p.spitzname, song: p.song || 'kein Song hinterlegt', artist: p.gefunden ? p.artist : (p.song ? 'fehlt in der Playlist' : ''),
        intro: p.gefunden ? introText(p.intro_modus, p.intro_start) : '–', refrain: p.gefunden ? zeit(p.refrain) : '–', w: p.gefunden ? profiW(p) : null, profi: true, p }));
  const zeichnen = () => {
    const t = Z && Z.walkon_test;
    zuletzt = JSON.stringify(t || null);
    const rs = reihen();
    modalSetzen(`<div class="wol" role="dialog" aria-label="Walk-ons">
      <div style="display:flex;justify-content:space-between;align-items:center"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab">Einstellungen</div><div class="num" style="font-weight:800;font-size:44px;line-height:1;letter-spacing:1px;text-transform:uppercase">Walk-ons</div></div>
        <button type="button" id="wl-zu" aria-label="Schließen" style="width:44px;height:44px;border-radius:8px;border:1px solid var(--line);background:transparent;color:var(--muted);font-size:18px">✕</button></div>
      <div style="display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap">
        <div style="display:flex;gap:8px"><button type="button" class="wo-rund${tab === 'eigene' ? ' an-r' : ''}" data-tab="eigene">Eigene Spieler · ${eigene.length}</button><button type="button" class="wo-rund${tab === 'profis' ? ' an-r' : ''}" data-tab="profis">Profis · ${(profis.spieler || []).length}</button></div>
        <div style="font-size:14px;color:var(--muted)">${profis.fehler && tab === 'profis' ? esc(profis.fehler) : '▶ spielt den Walk-on komplett ab: Intro, MC-Ansage, Sprung zum Refrain'}</div></div>
      <div class="wol-raster wol-kopf"><span>Spieler</span><span>Song</span><span>Intro</span><span>Refrain</span><span></span></div>
      <div style="display:flex;flex-direction:column;gap:10px">
      ${rs.map((r, k) => { const spielt = t && t.name === r.name; const ph = spielt ? t.phase : '';
        return `<div class="wol-reihe${spielt ? ' spielt' : ''}"><div class="wol-raster">
          <div style="min-width:0"><div class="n">${esc(r.name)}</div>${r.spitz ? `<div style="font-size:13px;color:var(--amber);margin-top:4px">${esc(r.spitz)}</div>` : ''}</div>
          <div style="min-width:0"><div style="font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(r.song)}</div><div style="font-size:13px;color:${r.w || !r.profi ? 'var(--muted)' : 'var(--amber)'}">${esc(r.artist)}</div></div>
          <div style="font-size:14px;color:#C9D3CE">${esc(r.intro)}</div>
          <div class="num" style="font-weight:700;font-size:26px;color:var(--accent)">${r.refrain}</div>
          <div style="display:flex;gap:8px;justify-content:flex-end">${spielt ? '<button type="button" class="wo-k" data-stopp="1" style="height:44px;border-color:var(--text);color:var(--text);font-weight:600">■ Stopp</button>'
            : `<button type="button" class="wo-k hell" data-test="${k}" style="height:44px;padding:0 16px" ${r.w ? '' : 'disabled'}>▶ Testen</button>`}
            <button type="button" class="knopf klein" data-bearb="${k}" ${r.profi && !r.w ? 'disabled' : ''}>Bearbeiten</button></div></div>
          ${spielt ? `<div class="wol-fort"><div style="flex:0 0 34%;background:${ph === 'laden' ? 'var(--line)' : 'var(--amber)'}"></div><div style="flex:0 0 4%;background:${ph === 'refrain' ? 'var(--text)' : 'var(--line)'}"></div><div style="flex:1 1 0;background:${ph === 'refrain' ? 'var(--accent)' : 'var(--line)'}"></div><span style="color:${ph === 'refrain' ? 'var(--accent)' : 'var(--amber)'};font-weight:600;white-space:nowrap">${PHASE_TEXT[ph] || ''}</span></div>` : ''}
        </div>`; }).join('') || `<div style="color:var(--muted)">${tab === 'eigene' ? 'Noch keine Spielerprofile. Profile entstehen, sobald du ein Spiel mit deinem Namen spielst, oder unter „Spielerprofile“.' : 'Keine Profis gefunden.'}</div>`}
      </div>
      <div style="margin-top:auto;display:flex;justify-content:space-between;align-items:center;gap:12px;padding-top:12px;border-top:1px solid var(--line);flex-wrap:wrap">
        <div style="font-size:14px;color:var(--muted);line-height:1.5">Eigene Spieler kommen aus den Spielerprofilen. Songs kommen aus der Playlist „Walk-ons“ in ${musikName()}.</div>
        <button type="button" class="wo-k" id="wl-zu2">Schließen</button></div></div>`);
    const ende = () => { clearInterval(uhr); aktion('vorhoeren_stopp'); $modal.hidden = true; };
    document.getElementById('wl-zu').onclick = ende;
    document.getElementById('wl-zu2').onclick = ende;
    $modal.querySelectorAll('[data-tab]').forEach((el) => el.onclick = () => { tab = el.dataset.tab; zeichnen(); });
    $modal.querySelectorAll('[data-stopp]').forEach((el) => el.onclick = () => aktion('vorhoeren_stopp'));
    $modal.querySelectorAll('[data-test]').forEach((el) => el.onclick = () => {
      const r = rs[+el.dataset.test];
      aktion('walkon_testen', { name: r.name, spitzname: r.spitz || '', profi: r.profi, walkon: r.w });
    });
    $modal.querySelectorAll('[data-bearb]').forEach((el) => el.onclick = () => {
      const r = rs[+el.dataset.bearb];
      clearInterval(uhr);
      const zurueck = () => offen();
      if (r.profi) {
        walkonEditor({ name: r.name, spitz: r.spitz, profi: true, kannSong: false, songLaenge: r.p.dauer, w: r.w,
          introSongs: profis.songs, onZu: zurueck,
          onOk: (w) => {
            aktion('profi_intro', { name: r.name, felder: { intro_modus: w.intro_modus, intro_start: w.intro_start, schleife: w.schleife,
              intro_song: w.intro_titel || '', intro_artist: w.intro_artist || '', walkon_dauer: w.dauer } });
            aktion('profi_refrain', { name: r.name, sekunde: w.start });
            Object.assign(r.p, { refrain: w.start, intro_modus: w.intro_modus, intro_start: w.intro_start, schleife: w.schleife,
              intro_song: w.intro_titel, intro_artist: w.intro_artist, intro_id: w.intro_id, walkon_dauer: w.dauer });
            zurueck();
          } });
      } else {
        const p = { name: r.p.name, spitzname: r.p.spitzname, walkon: r.p.walkon };
        pickerOeffnen(p, () => {
          if (JSON.stringify(p.walkon) !== JSON.stringify(r.p.walkon)) {
            r.p.walkon = p.walkon;
            aktion('profil_aendern', { name: r.p.name, felder: { walkon: p.walkon } });
          }
          zurueck();
        });
      }
    });
  };
  const offen = () => {
    $modal.hidden = false; zeichnen();
    clearInterval(uhr);
    uhr = setInterval(() => {
      if ($modal.hidden || !$modal.querySelector('.wol')) { clearInterval(uhr); return; }
      if (JSON.stringify((Z && Z.walkon_test) || null) !== zuletzt) zeichnen();
    }, 300);
  };
  offen();
}

// ============================================================ Spiel verlassen
function verlassenDialog() {
  if (!Z || Z.bildschirm !== 'spiel') return;
  const wmText = Z.ricky_match ? 'Dieses Leg zählt nicht. Du machst später an deinem letzten Speicherpunkt weiter.' : Z.online ? `Das Online-Duell wird beendet. ${esc((Z.online.gegner || {}).name || 'Dein Gegner')} bekommt Bescheid.` : Z.karriere_match ? 'Das Karriere-Match wird abgebrochen und zählt nicht. Du kannst es gleich neu starten.' : Z.liga_match ? 'Das Liga-Match wird abgebrochen und zählt nicht. Du kannst es später neu starten.' : Z.pairs_match ? 'Das Pairs-WM-Match wird abgebrochen und zählt nicht. Du kannst es gleich neu starten.' : Z.wm_match ? 'Das WM-Match wird abgebrochen und zählt nicht. Du kannst es im Turnierbaum später neu starten.'
    : 'Das laufende Spiel wird beendet und nicht gespeichert.';
  $modal.innerHTML = `<div class="card box"><div class="lab">Spiel verlassen?</div>
    <div style="font-size:15px;color:#C9D3CE;line-height:1.5">${wmText}</div>
    <div style="display:flex;gap:10px;justify-content:flex-end;flex-wrap:wrap"><button type="button" class="knopf klein" id="v-nein">Weiterspielen</button>
      <button type="button" class="knopf klein" id="v-ja" style="background:#E0474C;border-color:#E0474C;color:#fff;font-weight:700">${Z.ricky_match ? 'Zurück zu Beat Ricky' : Z.online ? 'Duell beenden' : Z.karriere_match ? 'Zurück zur Karriere' : Z.liga_match ? 'Zurück zur Liga' : Z.pairs_match ? 'Zurück zur Pairs-WM' : Z.wm_match ? 'Zurück zur WM' : 'Zurück zum Menü'}</button></div></div>`;
  $modal.hidden = false;
  document.getElementById('v-nein').onclick = () => { $modal.hidden = true; };
  document.getElementById('v-ja').onclick = () => { $modal.hidden = true; aktion('abbrechen'); };
}

// ============================================================ Pause
function pauseZeigen() {
  let el = document.getElementById('pause');
  if (!Z || !Z.pause || Z.bildschirm !== 'spiel') { if (el) el.remove(); return; }
  if (!el) { el = document.createElement('div'); el.id = 'pause'; document.body.appendChild(el); }
  const g = Z.spiel, a = g.spieler[0], b = g.spieler[1];
  const seite = (p, rechts) => p ? `<div style="display:flex;flex-direction:column;gap:6px;${rechts ? 'align-items:flex-end' : ''}"><div style="display:flex;align-items:center;gap:10px">${rechts ? '' : flagge(p.land, 30, 20)}<span class="num" style="font-weight:800;font-size:36px;text-transform:uppercase">${esc(p.name)}</span>${rechts ? flagge(p.land, 30, 20) : ''}</div><span style="font-size:14px;color:var(--muted)">Rest ${p.rest} · Ø ${p.avg.toFixed(2)}</span></div>` : '<div></div>';
  el.className = 'pause-ebene';
  el.innerHTML = `<div class="pause-karte" role="dialog" aria-label="Pause">
    <div style="display:flex;align-items:center;gap:18px"><svg aria-hidden="true" width="56" height="56" viewBox="0 0 56 56"><circle cx="28" cy="28" r="26" fill="none" stroke="#3DFF8A" stroke-width="3"/><rect x="19" y="16" width="6" height="24" rx="2" fill="#3DFF8A"/><rect x="31" y="16" width="6" height="24" rx="2" fill="#3DFF8A"/></svg>
      <div><div class="num" style="font-weight:800;font-size:72px;line-height:.9;letter-spacing:4px">PAUSE</div><div style="font-size:15px;color:var(--muted)">Kamera und Computergegner warten, bis es weitergeht.</div></div></div>
    <div class="pause-stand">${seite(a, false)}<div class="num" style="font-weight:800;font-size:56px;line-height:1">${esc(g.stand)}</div>${seite(b, true)}</div>
    ${Z.wm_match || Z.pairs_match ? '' : '<div style="display:flex;align-items:center;gap:10px;font-size:14px;color:var(--accent)"><span style="width:8px;height:8px;border-radius:50%;background:var(--accent)"></span>Spielstand wird nach jeder Aufnahme automatisch gespeichert</div>'}
    <div class="pause-knoepfe"><button type="button" class="knopf" id="p-weiter" style="background:var(--accent);border-color:var(--accent);color:var(--ink);font-weight:700">▶ Weiterspielen</button>
      <button type="button" class="knopf" id="p-kal">Kameras kalibrieren</button>${Z.wm_match || Z.pairs_match ? '' : '<button type="button" class="knopf" id="p-speichern">Speichern &amp; später</button>'}<button type="button" class="knopf" id="p-menue">Zum Menü</button></div>
    <div style="font-size:13px;color:var(--dim)">P = Pause · Leertaste = weiter · Esc = Menü</div></div>`;
  el.querySelector('#p-weiter').onclick = () => aktion('pause', { an: false });
  el.querySelector('#p-kal').onclick = () => aktion('kameras_aus_spiel');
  const sp = el.querySelector('#p-speichern'); if (sp) sp.onclick = () => aktion('speichern_verlassen');
  el.querySelector('#p-menue').onclick = verlassenDialog;
}

// ============================================================ Verlauf & Korrigieren (einzelne Darts)
function dartWert(l) {
  l = String(l || '').toUpperCase();
  if (l === 'BULL') return 50; if (l === '25') return 25;
  const n = parseInt(l.replace(/^[TD]/, ''), 10) || 0;
  return l[0] === 'T' ? 3 * n : l[0] === 'D' ? 2 * n : n;
}
const istDoppel = (l) => /^D/.test(l) || l === 'BULL';
const dartbildUrl = (id, k, art) => `/api/dartbild/${id}/${k}_${art}.jpg`;
const _bildInfo = {};
function bildInfo(id) {
  if (!id) return Promise.resolve(null);
  if (!_bildInfo[id]) _bildInfo[id] = fetch(`/api/dartbild/${id}/info`, { cache: 'no-store' }).then((r) => r.ok ? r.json() : null).catch(() => null);
  return _bildInfo[id];
}
// Quadratischer Ausschnitt um die Spitze (Bild ist 16:9)
function ausschnitt(el, id, kam, zoom = 4) {
  const W = zoom, H = zoom * 9 / 16;
  const px = Math.max(0, Math.min(100, (kam.x * W - 0.5) / (W - 1) * 100)), py = Math.max(0, Math.min(100, (kam.y * H - 0.5) / (H - 1) * 100));
  el.style.backgroundImage = `url(${dartbildUrl(id, kam.k, 'nachher')})`;
  el.style.backgroundSize = `${W * 100}% auto`;
  el.style.backgroundPosition = `${px.toFixed(1)}% ${py.toFixed(1)}%`;
  el.classList.add('da');
}
function thumbsFuellen(root) {
  root.querySelectorAll('[data-bildid]').forEach(async (el) => {
    const info = await bildInfo(el.dataset.bildid);
    const kam = info && info.kams[+(el.dataset.kam || 0)];
    if (kam) ausschnitt(el, el.dataset.bildid, kam); else el.remove();
  });
}
function legEintraege() {
  const sp = Z.spiel, imSpiel = Z.bildschirm === 'spiel';
  const gruppen = [];
  if (imSpiel) gruppen.push({ vor: false, titel: `Leg ${sp.leg_nr}`, sieger: null, v: sp.leg_verlauf || [] });
  if (sp.vorleg) gruppen.push({ vor: true, titel: `Leg ${sp.vorleg.leg_nr}`, sieger: sp.vorleg.sieger, v: sp.vorleg.verlauf });
  return gruppen;
}
function verlaufDialog(startTab, nurBearbeiten) {
  if (!Z || !Z.spiel || (Z.bildschirm !== 'spiel' && Z.bildschirm !== 'ende' && Z.bildschirm !== 'ricky_verloren')) return;
  if (nurBearbeiten && Z.spiel.vorleg) {
    const v = Z.spiel.vorleg.verlauf, e = v[v.length - 1];
    return dartAendern(e, e.darts.length - 1, true, null);
  }
  const liste = () => {
    const gruppen = legEintraege();
    const zeile = (e, g, letzte) => {
      const sieg = g.vor && letzte;
      const chips = [0, 1, 2].map((k) => {
        const w = e.darts[k];
        if (w === undefined) return `<button type="button" class="vl-chip leer" ${sieg ? 'disabled' : `data-vi="${e.index}" data-vk="${k}" data-vv="${g.vor ? 1 : 0}"`} aria-label="Dart ${k + 1} nachtragen">${sieg ? '' : '+'}</button>`;
        const u = e.unsicher && e.unsicher[k];
        return `<button type="button" class="vl-chip${istDoppel(w) ? ' d' : ''}${u ? ' u' : ''}${sieg && k === e.darts.length - 1 ? ' gew' : ''}" data-vi="${e.index}" data-vk="${k}" data-vv="${g.vor ? 1 : 0}">${esc(w)}${u ? '?' : ''}</button>`;
      }).join('');
      return `<div class="vl-auf${sieg ? ' sieg' : ''}"><div class="vl-w">${esc(e.name)}<small>Aufn. ${Math.floor(e.index / Math.max(1, Z.spiel.spieler.length)) + 1}</small></div><div class="vl-chips">${chips}</div><div class="vl-sum">${e.bust ? '<span style="color:#FF8A80">BUST</span>' : e.punkte}<small>Rest ${e.rest}</small></div></div>`;
    };
    const html = gruppen.map((g) => `<div class="vl-leg"><span class="lab">${esc(g.titel)}${g.vor ? '' : ' · läuft'}</span>${g.sieger ? `<span class="vl-sieg">🏆 ${esc(g.sieger)}</span>` : ''}</div>` +
      (g.v.length ? g.v.slice().reverse().map((e) => zeile(e, g, e.index === g.v.length - 1)).join('') : '<div class="vl-leer">Noch keine abgeschlossene Aufnahme</div>')).join('');
    $modal.innerHTML = `<div class="card box vl-box"><div style="display:flex;justify-content:space-between;align-items:center"><div class="lab">Verlauf</div><button type="button" class="knopf klein" id="v-zu">Schließen</button></div>
      <div class="vl-liste">${html}</div>
      <div class="vl-hint">Dart antippen zum Ändern${gruppen.some((g) => g.v.some((e) => (e.unsicher || []).some(Boolean))) ? ' · <span style="color:var(--amber)">gelb = Kamera war unsicher</span>' : ''}</div></div>`;
    $modal.hidden = false;
    document.getElementById('v-zu').onclick = () => { $modal.hidden = true; };
    $modal.querySelectorAll('[data-vi]').forEach((el) => el.onclick = () => {
      const g = gruppen.find((x) => x.vor === (el.dataset.vv === '1'));
      const e = g && g.v.find((x) => x.index === +el.dataset.vi);
      if (e) dartAendern(e, +el.dataset.vk, g.vor, liste);
    });
  };
  liste();
}
function dartAendern(e, k, vor, zurueck) {
  const sp = Z.spiel, vl = sp.vorleg;
  const sieg = vor && vl && e.index === vl.verlauf.length - 1;
  const alt = e.darts[k];
  let mult = alt && alt[0] === 'T' ? 3 : alt && alt[0] === 'D' && alt !== 'BULL' ? 2 : 1, wahl = alt;
  const out = e.out || 'double';
  const status = (darts) => {
    let r = e.rest_vorher;
    if (r === undefined) return null;
    for (const d of darts) {
      r -= dartWert(d);
      if (r === 0) return (out === 'straight' || istDoppel(d) || (out === 'master' && d[0] === 'T')) ? { t: 'Checkout', s: `Leg ${vor ? vl.leg_nr : sp.leg_nr} gewonnen`, sieg: true } : { t: 'Überworfen', s: `Rest bleibt ${e.rest_vorher}` };
      if (r < 0 || (r === 1 && out !== 'straight')) return { t: 'Überworfen', s: `Rest bleibt ${e.rest_vorher}` };
    }
    return { t: `Rest ${r}`, s: '' };
  };
  const zeichnen = () => {
    const neu = e.darts.slice(); if (wahl === null) neu.splice(k, 1); else neu[k] = wahl;
    const jetzt = status(e.darts), danach = status(neu);
    let folge = '';
    if (danach && jetzt) {
      if (sieg && !danach.sieg) folge = Z.bildschirm === 'ende' ? 'Match wird wieder geöffnet, es geht weiter' : `Leg ${vl.leg_nr} wird wieder geöffnet${(sp.leg_verlauf || []).length ? `, Leg ${sp.leg_nr} wird verworfen` : ''}`;
      else if (!vor && e.index < (sp.leg_verlauf || []).length - 1) folge = 'Alles danach wird neu berechnet';
      else if (vor && !sieg) folge = `Leg ${vl.leg_nr} wird ab hier neu berechnet`;
    }
    const geaendert = wahl !== alt;
    const f = (w, t) => `<button type="button" class="da-f${wahl === w ? ' an' : ''}" data-w="${w}">${t || w}</button>`;
    const pre = mult === 3 ? 'T' : mult === 2 ? 'D' : '';
    $modal.innerHTML = `<div class="card box da-box${sieg ? ' sieg' : ''}">
      <div class="da-kopf">${e.bilder && e.bilder[k] ? `<div class="da-thumb" data-bildid="${e.bilder[k]}"></div>` : ''}<div style="flex:1;min-width:0"><div class="lab" style="font-size:11px">${esc(e.name)} · ${vor ? 'Leg ' + vl.leg_nr : 'Leg ' + sp.leg_nr} · Dart ${k + 1}${sieg && k === e.darts.length - 1 ? ' · Siegdart' : ''}</div>
        <div class="da-titel">${alt ? esc(alt) : 'neu'} <span style="color:var(--dim)">→</span> <span style="color:${geaendert ? 'var(--accent)' : 'var(--dim)'}">${wahl === null ? 'weg' : esc(wahl || '?')}</span></div></div></div>
      ${e.alt && e.alt[k] && e.alt[k] !== alt ? `<button type="button" class="da-vorschlag" data-w="${esc(e.alt[k])}">Knapp – vielleicht <b>${esc(e.alt[k])}</b>?</button>` : ''}
      <div class="da-seg">${[1, 2, 3].map((m) => `<button type="button" data-m="${m}" class="${mult === m ? 'an' : ''}">${['Einfach', 'Doppel', 'Triple'][m - 1]}</button>`).join('')}</div>
      <div class="da-raster">${Array.from({ length: 20 }, (_, i) => f(pre + (i + 1), String(i + 1))).join('')}${f('25')}${f('BULL', 'Bull')}${f('0', '0 · daneben')}</div>
      ${danach ? `<div class="da-vgl"><div><b>Jetzt</b>${esc(jetzt.t)}${jetzt.s ? '<br>' + esc(jetzt.s) : ''}</div><div class="${geaendert ? 'neu' : ''}"><b>Danach</b>${geaendert ? esc(danach.t) + (danach.s ? '<br>' + esc(danach.s) : '') : '–'}</div></div>` : ''}
      ${geaendert && folge ? `<div class="da-folge">${esc(folge)}</div>` : ''}
      <div class="da-knoepfe">${alt && e.darts.length > 1 && !(sieg && k === e.darts.length - 1) ? '<button type="button" class="knopf klein" id="da-weg">Dart entfernen</button>' : '<span></span>'}<div style="display:flex;gap:8px"><button type="button" class="knopf klein" id="da-zurueck">${zurueck ? 'Zurück' : 'Abbrechen'}</button><button type="button" class="knopf klein da-ok" id="da-ok" ${geaendert ? '' : 'disabled'}>Ändern</button></div></div></div>`;
    $modal.hidden = false;
    thumbsFuellen($modal);
    $modal.querySelectorAll('[data-m]').forEach((el) => el.onclick = () => { mult = +el.dataset.m; if (wahl && /^[TD]?\d+$/.test(wahl) && wahl !== '25' && wahl !== '0') wahl = (mult === 3 ? 'T' : mult === 2 ? 'D' : '') + wahl.replace(/^[TD]/, ''); zeichnen(); });
    $modal.querySelectorAll('[data-w]').forEach((el) => el.onclick = () => { wahl = el.dataset.w; zeichnen(); });
    const weg = document.getElementById('da-weg'); if (weg) weg.onclick = () => { wahl = null; zeichnen(); };
    document.getElementById('da-zurueck').onclick = zurueck || (() => { $modal.hidden = true; });
    document.getElementById('da-ok').onclick = () => {
      const darts = e.darts.slice(); if (wahl === null) darts.splice(k, 1); else darts[k] = wahl;
      if (!darts.length) return;
      $modal.hidden = true;
      aktion(vor ? 'vorleg_korrigieren' : 'verlauf_korrigieren', { index: e.index, darts });
    };
  };
  zeichnen();
}
// Kurze Rückmeldung (nach einer Korrektur)
function meldungZeigen(m) {
  let el = document.getElementById('meldung');
  if (!el) { el = document.createElement('div'); el.id = 'meldung'; el.setAttribute('role', 'status'); document.body.appendChild(el); }
  el.className = 'an' + (m.ok ? '' : ' fehler');
  el.innerHTML = `<b>${m.ok ? '✓' : '!'}</b><span>${esc(m.text)}</span>`;
  clearTimeout(el._t); el._t = setTimeout(() => { el.className = ''; }, m.ok ? 4500 : 6500);
  el.onclick = () => { el.className = ''; };
}
// Handy: direkt nach dem Leg den Siegdart zeigen, mit "Checkout falsch?"
function siegdartKarte(r) {
  if (!$modal.hidden && !document.getElementById('sd-ok')) return;
  $modal.innerHTML = `<div class="card box sd-box"><div class="lab">${r.typ === 'match' ? 'Match' : 'Leg ' + r.leg_nr} · ${esc(r.name)}</div>
    <div style="display:flex;align-items:baseline;gap:12px"><span class="sd-feld">${esc(r.feld)}</span><span style="color:var(--muted)">${r.finish} gecheckt${r.darts.length > 1 ? ' · ' + r.darts.map(esc).join(' · ') : ''}</span></div>
    ${r.unsicher ? '<div class="sd-warn">Die Kamera war bei diesem Dart unsicher – kurz prüfen.</div>' : ''}
    ${r.bild ? `<div class="sd-thumbs">${[0, 1, 2].map((k) => `<div class="sd-thumb" data-bildid="${r.bild}" data-kam="${k}"></div>`).join('')}</div>` : ''}
    <button type="button" class="knopf sd-ok" id="sd-ok">Passt</button>
    <button type="button" class="knopf sd-falsch" id="sd-falsch">Checkout falsch? Ändern</button></div>`;
  $modal.hidden = false;
  thumbsFuellen($modal);
  document.getElementById('sd-ok').onclick = () => { $modal.hidden = true; };
  document.getElementById('sd-falsch').onclick = () => siegdartAendern(r);
}
function siegdartAendern(r) {
  const vl = Z && Z.spiel && Z.spiel.vorleg;
  if (!vl || vl.leg_nr !== r.leg_nr || !vl.verlauf[r.index]) { meldungZeigen({ ok: false, text: 'Das Leg ist schon weiter – bitte im Verlauf ändern' }); $modal.hidden = true; return; }
  const e = vl.verlauf[r.index];
  dartAendern(e, Math.min(r.dart, e.darts.length - 1), true, null);
}
// TV: Siegdart-Replay mit den Kamerabildern (wie eine TV-Einblendung)
async function replayStarten(r) {
  const e0 = Date.now();
  while (!$ov.hidden && Date.now() - e0 < 15000) await new Promise((ok) => setTimeout(ok, 200));
  if (!Z || !Z.replay || Z.replay.id !== r.id) return;        // inzwischen korrigiert oder weitergespielt
  const info = await bildInfo(r.bild);
  if (!info || !info.kams.length) return;
  const kams = info.kams.slice(0, 3);
  const laden = (src) => new Promise((ok) => { const i = new Image(); i.onload = i.onerror = () => ok(); i.src = src; setTimeout(ok, 3000); });
  await Promise.all(kams.flatMap((c) => [laden(dartbildUrl(r.bild, c.k, 'vorher')), laden(dartbildUrl(r.bild, c.k, 'nachher'))]));
  if (!Z || !Z.replay || Z.replay.id !== r.id) return;
  if (!$ov.hidden) { $ov.hidden = true; clearTimeout(fxTimer); }
  const name = { D: 'Doppel', T: 'Triple' }[r.feld[0]];
  const feldText = r.feld === 'BULL' ? 'BULLSEYE' : r.feld === '25' ? 'SINGLE BULL' : name ? `${name} ${r.feld.slice(1)}`.toUpperCase() : `SINGLE ${r.feld}`;
  let el = document.getElementById('replay');
  if (!el) { el = document.createElement('div'); el.id = 'replay'; document.body.appendChild(el); }
  el.innerHTML = `<div class="rp-buehne"><div class="rp-dimm"></div><div class="rp-streifen"></div>
    <div class="rp-titel"><div class="rp-gs">GAME SHOT</div><div class="rp-info"><div class="rp-wer">${esc(r.name)}</div><div class="rp-was">gewinnt ${r.typ === 'match' ? 'das Match' : r.typ === 'set' ? 'das Set' : 'Leg ' + r.leg_nr} · ${r.finish} Checkout</div></div><div class="rp-balken"></div></div>
    <div class="rp-panels">${kams.map((c, i) => `<div class="rp-panel" style="--ox:${(c.x * 100).toFixed(2)}%;--oy:${(c.y * 100).toFixed(2)}%;--i:${i}"><div class="rp-img"><img alt="" src="${dartbildUrl(r.bild, c.k, 'vorher')}"><img alt="Kamera ${c.k + 1}" class="rp-nach" src="${dartbildUrl(r.bild, c.k, 'nachher')}"></div><div class="rp-blitz"></div><div class="rp-ring"></div><div class="rp-kam">KAMERA ${c.k + 1}</div></div>`).join('')}</div>
    <div class="rp-feld"><div class="rp-fz${r.unsicher ? ' u' : ''}">${esc(r.feld)}</div><div class="rp-ft">${feldText}<small>${r.korrigiert ? 'Von Hand eingetragen – Kamerabilder vom Siegdart' : r.unsicher ? 'Kamera war unsicher – bitte prüfen' : 'Kamerabilder vom Siegdart'}</small></div></div>
    <button type="button" class="rp-falsch" id="rp-falsch"><svg class="rp-uhr" viewBox="0 0 50 50" aria-hidden="true"><circle cx="25" cy="25" r="22" stroke="#3A2E14"/><circle class="rp-lauf" cx="25" cy="25" r="22" stroke="#FFB547" stroke-dasharray="138" transform="rotate(-90 25 25)"/></svg><div><b>CHECKOUT FALSCH?</b><span>Am Handy oder hier antippen</span></div></button></div>`;
  el.className = 'los' + (r.unsicher ? ' unsicher' : '') + (r.korrigiert ? ' korr' : '');
  skalieren();
  const weg = () => { el.className = ''; el.innerHTML = ''; document.removeEventListener('keydown', weg, true); clearTimeout(el._t); };
  el.onclick = weg;
  document.addEventListener('keydown', weg, true);
  document.getElementById('rp-falsch').onclick = (ev) => { ev.stopPropagation(); weg(); siegdartAendern(r); };
  clearTimeout(el._t); el._t = setTimeout(weg, r.unsicher ? 12500 : 9800);
}

// ============================================================ TV-Scoreboard
function bullHtml(ab, gr) {
  const sk = 2.2;  // mm -> Bildpunkte im SVG
  let s = [[120, '#1A1F1C'], [60, '#2E9E5B'], [24, '#C8343A']].map(([r, f]) => `<circle r="${r}" fill="${f}"/>`).join('');
  s += '<circle r="60" fill="none" stroke="#0A0F0D" stroke-width="2"/><circle r="24" fill="none" stroke="#0A0F0D" stroke-width="2"/>';
  for (let i = 0; i < 20; i++) { const a = (i * 18 + 9) * Math.PI / 180; s += `<line x1="${(60 * Math.cos(a)).toFixed(1)}" y1="${(60 * Math.sin(a)).toFixed(1)}" x2="${(120 * Math.cos(a)).toFixed(1)}" y2="${(120 * Math.sin(a)).toFixed(1)}" stroke="#0A0F0D" stroke-width="2"/>`; }
  const farben = ['#3DFF8A', '#FFB547', '#7FB3E6', '#FF6B6B', '#C9A7FF', '#F2F5F3', '#FFD166', '#8CE0FF'];
  ab.spieler.forEach((p, k) => {
    if (!p.wurf) return;
    const x = Math.max(-125, Math.min(125, p.wurf.x * sk)), y = Math.max(-125, Math.min(125, p.wurf.y * sk));
    s += `<line x1="0" y1="0" x2="${x}" y2="${y}" stroke="${farben[k]}" stroke-width="2" stroke-dasharray="4 4"/><circle cx="${x}" cy="${y}" r="9" fill="${farben[k]}" stroke="#0A0F0D" stroke-width="3"/>`;
  });
  return { svg: `<svg role="img" aria-label="Ausbullen" width="${gr}" height="${gr}" viewBox="-130 -130 260 260">${s}</svg>`, farben };
}
function ausbullenRendern() {
  const ab = Z.ausbullen, { svg, farben } = bullHtml(ab, 440);
  const karte = (p, k) => {
    const gew = ab.ergebnis === k, dran = ab.ergebnis === null && ab.werfer === k;
    return `<div class="ab-karte${gew ? ' gew' : ''}${dran ? ' dran' : ''}" style="--f:${farben[k]}"><div style="display:flex;align-items:center;gap:10px">${flagge(p.land, 30, 20)}<span class="num" style="font-weight:800;font-size:38px;text-transform:uppercase">${esc(p.name)}</span></div>
      <div class="num" style="font-weight:800;font-size:66px;line-height:1;color:var(--f)">${p.wurf ? p.wurf.mm + ' mm' : (dran ? 'wirft …' : '–')}</div><div style="font-size:14px;color:var(--muted)">${p.wurf ? 'Abstand zum Bull' : dran ? (p.bot ? 'Computer zielt' : 'Ein Dart aufs Bull') : 'wartet'}</div></div>`;
  };
  const sieger = ab.ergebnis !== null ? ab.spieler[ab.ergebnis] : null;
  $app.innerHTML = `<div class="buehne-rahmen"><div class="sb" style="align-items:center;gap:18px;padding-top:40px">
    <div class="lab" style="color:var(--accent)">Ausbullen</div><div class="num" style="font-weight:800;font-size:60px;line-height:1;text-transform:uppercase">Closest to the Bull</div>
    <div style="display:flex;align-items:center;gap:40px;margin-top:10px">${ab.spieler.length === 2 ? karte(ab.spieler[0], 0) + svg + karte(ab.spieler[1], 1) : svg + `<div style="display:flex;flex-direction:column;gap:10px">${ab.spieler.map(karte).join('')}</div>`}</div>
    ${sieger ? `<div class="ab-ende">${esc(sieger.name)} to throw first · Game on!</div>` : `<div style="font-size:16px;color:var(--muted)">${Z.banner ? esc(Z.banner.text) : 'Kamera erkennt den Dart automatisch · Handy: Bull, 25, knapp oder weit daneben'}</div>`}
  </div></div>`;
  skalieren();
}
function tvRendern() {
  if (Z.walkon) return walkonRendern(false);
  if (Z.ausbullen) return ausbullenRendern();
  if (Z.online && (!Z.spiel.modus || Z.spiel.modus === 'x01') && Z.spiel.spieler.length === 2) return onlineRendern();
  if (Z.spiel.modus && Z.spiel.modus !== 'x01') return modusRendern();
  const g = Z.spiel, n = g.spieler.length, sets = g.einheit === 'sets';
  const zeilenH = n <= 2 ? 172 : Math.max(70, Math.floor(400 / n) - 10);
  const kreis = !REMOTE && (Z.design === 'pc' || Z.design === 'pcf');
  const nmGr = Math.min(80, Math.round(zeilenH * 0.47)), rsGr = Math.min(156, Math.round(zeilenH * (kreis ? 0.5 : 0.9))), zGr = Math.min(64, Math.round(zeilenH * 0.38));
  const dots = (gew, ziel) => ziel && ziel <= 9 && zeilenH > 100 ? `<div class="dots">${Array.from({ length: ziel }, (_, k) => `<i class="${k < gew ? 'an' : ''}"></i>`).join('')}</div>` : '';
  const spalten = `56px minmax(0,1fr) ${sets ? '150px ' : ''}190px 330px`;
  const neuAufbau = gezeigt !== 'spiel' && !BEWEGUNG_AUS;
  if (neuAufbau) restAlt = {};
  const dranNeu = dranAlt !== null && dranAlt !== g.dran && !BEWEGUNG_AUS;
  dranAlt = g.dran;
  const zeilen = g.spieler.map((p, i) => `
    <div class="sb-zeile${i === g.dran ? ' aktiv' : ''}${neuAufbau ? ' rein' : ''}${i === g.dran && dranNeu ? ' wisch' : ''}" style="height:${zeilenH}px;grid-template-columns:${spalten};--i:${i}">
      <div class="mk">${i === g.dran ? PFEIL : ''}</div>
      ${g.team ? teamWer(g, i) : `<div class="wer">
        <div style="display:flex;align-items:center;gap:16px;min-width:0">${p.land && zeilenH > 90 ? flagge(p.land) : ''}<div class="nm${p.schatten ? ' sch-name' : ''}" style="font-size:${nmGr}px">${esc(p.name)}</div>${p.schatten ? `<span class="sch-tag gross">SCHATTEN · ${esc(p.schatten)}</span>` : ''}${i === g.beginner && zeilenH > 100 ? '<span class="beg">BEGINNT LEG</span>' : ''}</div>
        ${zeilenH > 100 ? `<div class="inf">${p.spitzname ? `<span class="spitz">${esc(p.spitzname)}</span>` : ''}<span>Ø <b>${p.avg.toFixed(2)}</b></span><span>180er <b>${p.n180}</b></span>${p.bot && !p.schatten ? `<span style="color:var(--accent)">CPU${p.bot_avg ? '' : ' · Level ' + p.bot}</span>` : ''}${p.handicap ? `<b class="hc-tag">HANDICAP −${p.handicap}</b>` : ''}${p.form && p.form !== 'normal' ? `<span style="color:${p.form === 'heiß' ? 'var(--amber)' : '#7FB3E6'}">${p.form === 'heiß' ? '🔥 heiß' : '❄ kalt'}</span>` : ''}${p.nervoes ? '<span style="color:#FF8A80">nervös</span>' : ''}${p.inn !== 'straight' && !p.drin ? `<span style="color:var(--amber)">${p.inn === 'double' ? 'Double' : 'Master'} In</span>` : ''}</div>` : ''}
      </div>`}
      ${sets ? `<div class="zl"><div class="z" style="font-size:${zGr}px">${p.sets}</div>${dots(p.sets, g.ziel_sets)}</div>` : ''}
      <div class="zl"><div class="z" style="font-size:${zGr}px">${p.legs}</div>${dots(p.legs, g.ziel_legs)}</div>
      ${Z.statwert && Z.statwert.spieler === i && Date.now() < statwertBis && zeilenH > 100 ? `<div class="sw-tag"><div><span>${esc(Z.statwert.label.toUpperCase())}</span><b class="num">${esc(Z.statwert.wert)}</b></div><i></i></div>` : ''}
      <div class="rs" data-rest="${i}" data-wert="${p.rest}" style="font-size:${rsGr}px;position:relative">${restAlt[i] !== undefined && !neuAufbau ? restAlt[i] : p.rest}${p.neun ? '<span class="neun">9</span>' : ''}${p.matchdart ? '<span class="mdart">MATCH DART</span>' : ''}</div>
    </div>`).join('');
  const akt = g.spieler[g.dran];
  const kacheln = [0, 1, 2].map((k) => {
    const w = g.aufnahme[k];
    const cls = w !== undefined ? 'f' : (k === g.aufnahme.length && !g.bust && !g.gewonnen ? 'a' : '');
    const u = w !== undefined && (g.aufnahme_unsicher || [])[k];
    return `<div class="dk ${cls}${u ? ' u' : ''}"><div class="l">DART ${k + 1}${u ? ' · PRÜFEN' : ''}</div><div class="w">${w ?? '–'}</div></div>`;
  }).join('');
  const fc = (t) => `<div class="fc ${t[0] === 'T' ? 't' : (t[0] === 'D' || t === 'BULL' ? 'd' : '')}">${esc(t)}</div>`;
  let co;
  if (g.bust) co = `<div class="sb-co bust"><div class="lab" style="color:#FF8A80">No Score</div><div class="num" style="font-weight:800;font-size:40px;color:#FF8A80">Überworfen</div></div>`;
  else if (g.checkout) co = `<div class="sb-co tv"><div class="co-band"><span class="co-l">CHECKOUT${g.checkout.length > 2 ? '' : ''}</span><span class="co-weg${g.checkout.length > 2 ? ' drei' : ''}">${g.checkout.map((t) => `<b>${esc(t)}</b>`).join('<i>·</i>')}</span></div>
      <div class="co-info">${g.checkout_grund ? `über <b style="color:var(--accent)">${esc(g.checkout_grund.doppel)}</b> – dein bestes Doppel${g.checkout_grund.quote ? ' (' + g.checkout_grund.quote + ' %)' : ''}` : `${akt.rest} · ${3 - g.aufnahme.length} Dart${3 - g.aufnahme.length === 1 ? '' : 's'} übrig`}</div></div>`;
  else co = `<div class="sb-co leer"><div class="lab">Checkout</div><div style="font-size:16px;color:var(--muted)">Noch kein Finish möglich</div></div>`;
  const banner = Z.banner ? `<div class="banner"><b>${esc(Z.banner.text)}</b><span>Leertaste = weiter · E = eintragen</span></div>` : '';
  const alt = Z.alternative ? `<div style="position:absolute;left:56px;bottom:62px;font-size:15px;color:var(--muted)">Knapp! Doch <b style="color:var(--amber)">${esc(Z.alternative)}</b>? (A)</div>` : '';
  const ticker = (g.verlauf || []).slice().reverse().map((v) => `<span><b>${esc(v.name)}</b> ${v.bust ? 'No Score' : v.punkte}</span>`).join('<span class="sl">/</span>');
  const einbl = Z.einblendung && Date.now() < einblBis && !(g.spieler[g.dran] && g.spieler[g.dran].neun_spannung) ? `<div class="einbl"><div><span>CALLER</span>${esc(Z.einblendung.text)}</div></div>` : '';
  const vs = n === 2 ? `<div class="sb-vs">${flagge(g.spieler[0].land, 30, 20)}<span>${esc(g.spieler[0].name)}</span><span class="vs">vs</span><span style="color:${g.spieler[1].schatten ? 'var(--schatten)' : '#C9D3CE'}">${esc(g.spieler[1].name)}</span>${flagge(g.spieler[1].land, 30, 20)}${g.spieler[0].schatten || g.spieler[1].schatten ? `<span class="sch-tag">SCHATTEN · ${esc(g.spieler[0].schatten || g.spieler[1].schatten)}</span>` : ''}</div>` : '<div></div>';
  const spannung = g.spieler[g.dran] && g.spieler[g.dran].neun_spannung && !g.bust;
  const marke = turnierMarke(turnierSub());
  const neunBox = spannung ? `<div class="neun-box"><div class="neun-t">NEUN-DARTER MÖGLICH</div>${g.checkout ? `<div class="reihe" style="gap:10px">${g.checkout.map((d) => `<span class="neun-d">${esc(d)}</span>`).join('')}</div>` : ''}</div>` : '';
  $app.innerHTML = `<div class="buehne-rahmen"><div class="sb${spannung ? ' neun-spannung' : ''}">${neunBox}
    <div class="sb-kopf">${marke || `<div style="display:flex;align-items:center;gap:12px">${LOGO}<div class="num" style="font-weight:800;font-size:24px;letter-spacing:4px">DART SCORER</div></div>`}${vs}
      <div style="display:flex;justify-content:flex-end;gap:10px">${Z.pairs_match && !marke ? '' : `<div class="pill" style="font-size:14px;white-space:nowrap">${esc(g.format)}</div>`}${marke ? '' : `${Z.wm_match ? `<div class="pill" style="font-size:14px;border-color:var(--amber);color:var(--amber)">🏆 WM · ${esc(Z.wm_match.rundenname)}</div>` : ''}${Z.pairs_match ? `<div class="pill" style="font-size:14px;border-color:var(--amber);color:var(--amber);white-space:nowrap">PAIRS-WM · ${esc(Z.pairs_match.rundenname)} · ${esc(Z.pairs_match.art)} · ${esc(g.format.replace(/^\d+ · /, ''))}</div>` : ''}${Z.liga_match ? `<div class="pill" style="font-size:14px;border-color:#B98CFF;color:#B98CFF">LIGA · ${esc(Z.liga_match.titel)}</div>` : ''}${Z.karriere_match ? `<div class="pill" style="font-size:14px;border-color:${Z.karriere_match.art === 'pl' || Z.karriere_match.art === 'plo' ? '#B98CFF' : 'var(--accent)'};color:${Z.karriere_match.art === 'pl' || Z.karriere_match.art === 'plo' ? '#B98CFF' : 'var(--accent)'}">KARRIERE · ${esc(Z.karriere_match.titel)}</div>` : ''}`}<div class="pill stark" style="font-size:14px;white-space:nowrap">${sets ? 'Set ' + g.set_nr + ' · ' : ''}Leg ${g.leg_nr}</div><button type="button" class="knopf klein" id="sb-pause" style="min-height:36px;padding:0 14px;font-size:14px" aria-label="Pause">❚❚</button><button type="button" class="knopf klein" id="sb-menue" style="min-height:36px;padding:0 14px;font-size:14px">Menü</button></div></div>
    <div class="tabkopf" style="grid-template-columns:${spalten};margin-bottom:-8px"><div></div><div class="lab links">Spieler</div>${sets ? '<div class="lab">Sets</div>' : ''}<div class="lab">Legs</div><div class="lab">Rest</div></div>
    <div style="display:flex;flex-direction:column;gap:10px">${zeilen}</div>
    ${banner}
    <div class="sb-unten" style="grid-template-columns:230px minmax(0,1fr) 410px">
      <div class="card" style="display:flex;align-items:center;justify-content:center">${miniBoard(g.aufnahme, g.aufnahme_pos, 212)}</div>
      <div class="sb-auf">${kacheln}<div class="sb-summe"><div class="lab" style="font-size:12px">Aufnahme</div><div class="w">${g.summe}</div></div></div>
      ${co}
    </div>
    ${alt}${einbl}${g.team ? `<div class="team-reihe"><span class="lab">Wurfreihenfolge</span>${g.team.reihe.map((n, k) => `<b${k === 0 ? ' class="jetzt"' : ''}>${esc(n)}</b>`).join('<i>→</i>')}<i>→ …</i></div>` : ''}
    <div class="ticker"><span class="t">LETZTE AUFNAHMEN</span>${ticker || '<span>Noch keine Aufnahmen</span>'}</div>
    <div class="sb-hinweis">${esc(Z.kamera)} · Handy: ${esc(Z.remote_url)}</div>
  </div></div>`;
  skalieren();
  if (Z.ricky_match) rickySpielDeko();
  document.getElementById('sb-menue').onclick = verlassenDialog;
  restAnimieren();
  document.getElementById('sb-pause').onclick = () => aktion('pause', { an: true });
  pauseZeigen();
}

function teamWer(g, i) {
  const t = g.team.teams[i], p = g.spieler[i], aktiv = i === g.dran;
  return `<div class="wer team-wer"><div class="team-lab">${p.land ? flagge(p.land, 24, 16) : ''}<span>TEAM ${i + 1} · ${esc(p.name)}</span><span class="team-avg">Team Ø <b>${p.avg.toFixed(2)}</b></span></div>
    ${t.mitglieder.map((w, k) => `<div class="team-sp${aktiv && k === t.idx ? ' an' : ''}${!aktiv && k === t.idx ? ' naechst' : ''}"><span class="tp">${aktiv && k === t.idx ? '▶' : ''}</span><span class="tn">${esc(w.name)}</span><span class="ta">Ø ${w.avg.toFixed(1)}${w.bot ? ' · CPU' : ''}</span></div>`).join('')}</div>`;
}

// ------------------------------------------------------------ Walk-on
function walkonRendern(remote) {
  const w = Z.walkon;
  if (!remote && (w.thema === 'xmas' || w.thema === 'xmas_spieler')) return rickyWalkonRendern(w);
  if (!remote && w.thema && w.thema.startsWith('t10_') && typeof T10_VORLAGEN !== 'undefined' && T10_VORLAGEN[w.thema]) return top10WalkonRendern(w);
  if (remote) {
    $app.innerHTML = `<div class="remote" style="justify-content:center;align-items:center;text-align:center"><div class="lab" style="color:var(--accent)">Walk-on</div>
      ${w.spitzname ? `<div class="num" style="color:var(--amber);font-size:24px;letter-spacing:4px;text-transform:uppercase">${esc(w.spitzname)}</div>` : ''}
      <div class="titel" style="font-size:64px">${esc(w.name)}</div><div style="color:var(--muted)">♪ ${esc(w.titel)} – ${esc(w.artist)}</div>
      <button type="button" class="knopf" id="skip" style="margin-top:20px">Überspringen</button></div>`;
  } else {
    const th = w.thema || '', farbe = { blitz: '#5AB0FF', gruen: '#7CFF4F' }[th] || '#3DFF8A';
    const ringe = [170, 260, 370, 500, 650].map((r, k) => `<circle cx="800" cy="440" r="${r}" fill="none" stroke="${farbe}" stroke-opacity="${[.45, .28, .17, .1, .06][k]}" stroke-width="2"/>`).join('');
    const deko = th === 'blitz' ? blitzSvg() : th === 'gruen'
      ? '<path d="M520 0 L300 900 L520 900 Z" fill="#7CFF4F" fill-opacity=".07"/><path d="M1080 0 L1300 900 L1080 900 Z" fill="#7CFF4F" fill-opacity=".07"/><path d="M760 0 L620 900 L980 900 L840 0 Z" fill="#B4FF6B" fill-opacity=".06"/><rect x="0" y="860" width="1600" height="40" fill="#7CFF4F" fill-opacity=".15"/>'
      : `<rect x="700" y="0" width="200" height="900" fill="${farbe}" fill-opacity=".04"/><rect x="760" y="0" width="80" height="900" fill="${farbe}" fill-opacity=".05"/>`;
    $app.innerHTML = `<div class="wo2${th ? ' th-' + th : ''}"><div class="buehne2">
      <svg class="deko" aria-hidden="true" width="1600" height="900" viewBox="0 0 1600 900">${deko}<g class="puls">${ringe}</g></svg><div class="blitzlicht"></div>
      <div class="mitte" style="position:absolute;left:0;top:0;width:1600px;height:900px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px">
        <div class="lab" style="color:var(--accent)">Walk-on</div>
        ${w.erfolg ? `<div class="wo-erfolg">${esc(w.erfolg)}</div>` : ''}
        ${w.spitzname ? `<div class="num spitz" style="font-weight:700;font-size:40px;letter-spacing:8px;text-transform:uppercase;color:var(--amber);animation:hoch .5s .15s ease-out both">„${esc(w.spitzname)}“</div>` : ''}
        <div class="num" style="font-weight:800;font-size:${Math.max(110, Math.min(250, Math.floor(1380 / (Math.max(1, w.name.length) * 0.58))))}px;line-height:.82;letter-spacing:4px;text-transform:uppercase;white-space:nowrap;max-width:1480px;animation:knall .7s cubic-bezier(.2,1.4,.4,1) both">${esc(w.name)}</div>
        <div class="song"><div class="eq"><i></i><i></i><i></i><i></i><i></i><i></i></div><div><b>${esc(w.titel)}</b> <span style="color:var(--muted)">· ${esc(w.artist)}</span></div></div>
      </div>
      <div class="cap"><div>„${esc(w.ansage || 'Ladies and gentlemen … please welcome to the stage … ' + w.name + '!')}“</div></div>
      <div style="position:absolute;right:56px;top:40px;display:flex;gap:10px"><button type="button" class="knopf klein" id="wo-menue">Menü</button><button type="button" class="knopf klein" id="skip">Überspringen (Leertaste)</button></div>
    </div></div>`;
    skalieren();
    blitzePlanen(w);
  }
  document.getElementById('skip').onclick = () => aktion('walkon_skip');
  const wm2 = document.getElementById('wo-menue'); if (wm2) wm2.onclick = verlassenDialog;
}

// Phil Taylor: blaue Blitze, die bei jedem Donner aufzucken
let blitzPfade = null;
function blitzSvg() {
  if (!blitzPfade) {
    let seed = 4; const zz = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    const linie = (x0, y0, x1, y1, n, amp) => { let d = `M${x0} ${y0}`; for (let i = 1; i < n; i++) { const t = i / n; d += ` L${(x0 + (x1 - x0) * t + (zz() * 2 - 1) * amp).toFixed(0)} ${(y0 + (y1 - y0) * t + (zz() * 2 - 1) * amp / 3).toFixed(0)}`; } return d + ` L${x1} ${y1}`; };
    const haupt = [[260, 0, 120, 900, 11, 60], [1340, 0, 1480, 900, 11, 60], [420, 0, 330, 520, 7, 40], [1180, 0, 1270, 560, 7, 40]].map((a) => linie(...a));
    const aeste = [[200, 260, 180, -1], [150, 560, 140, 1], [1400, 300, 170, 1], [1450, 600, 150, -1], [370, 240, 120, 1], [1230, 280, 120, -1]]
      .map(([x, y, l, r]) => linie(x, y, x + r * l * 0.7, y + l * 0.6, 5, 22));
    blitzPfade = haupt.map((d) => `<path d="${d}" fill="none" stroke="#7CC4FF" stroke-width="10" stroke-opacity=".25" stroke-linejoin="round"/><path d="${d}" fill="none" stroke="#E6F4FF" stroke-width="3" stroke-linejoin="round"/>`).join('')
      + aeste.map((d) => `<path d="${d}" fill="none" stroke="#9AD2FF" stroke-width="2" stroke-opacity=".8" stroke-linejoin="round"/>`).join('');
  }
  return `<g class="blitze">${blitzPfade}</g>`;
}
let blitzGeplant = null, blitzUhren = [];
function blitzePlanen(w) {
  if (w.thema !== 'blitz' || !w.blitze || blitzGeplant === w.nr) return;
  blitzGeplant = w.nr;
  blitzUhren.forEach(clearTimeout);
  blitzUhren = w.blitze.map((t) => setTimeout(() => {
    if (!Z.walkon || Z.walkon.nr !== w.nr) return;
    document.body.classList.remove('donner'); void document.body.offsetWidth; document.body.classList.add('donner');
    blitzUhren.push(setTimeout(() => document.body.classList.remove('donner'), 1300));
  }, Math.max(0, t * 1000 - 120)));
}

// ============================================================ Effekte
function strahlen(cx, cy, n, r, farbe, op) {
  let s = '';
  for (let i = 0; i < n; i++) {
    const a1 = i * 2 * Math.PI / n, a2 = a1 + Math.PI / n;
    s += `<path d="M${cx} ${cy} L${(cx + r * Math.cos(a1)).toFixed(0)} ${(cy + r * Math.sin(a1)).toFixed(0)} L${(cx + r * Math.cos(a2)).toFixed(0)} ${(cy + r * Math.sin(a2)).toFixed(0)} Z" fill="${farbe}" fill-opacity="${op}"/>`;
  }
  return s;
}
function konfetti(n) {
  let s = '';
  for (let i = 0; i < n; i++) {
    const x = Math.random() * 1600, y = Math.random() * 900;
    if (x > 330 && x < 1270 && y > 130 && y < 790) continue;
    const f = ['#3DFF8A', '#FFB547', '#F2F5F3', '#2FBF6A'][i % 4];
    s += `<rect x="${x.toFixed(0)}" y="${y.toFixed(0)}" width="${[6, 8, 10][i % 3]}" height="${[14, 18, 22][i % 3]}" rx="2" fill="${f}" fill-opacity=".85" transform="rotate(${(i * 37) % 180} ${x.toFixed(0)} ${y.toFixed(0)})" style="animation-delay:${(i % 10) * 0.08}s"/>`;
  }
  return `<g class="konfetti">${s}</g>`;
}
const ringeSvg = (cx, cy, f = '#3DFF8A') => `<g class="puls">${[170, 260, 370, 500, 650].map((r, k) => `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${f}" stroke-opacity="${[.45, .28, .17, .1, .06][k]}" stroke-width="${k ? 2 : 3}"/>`).join('')}</g>`;
const chipT = (t) => `<div class="fc ${t[0] === 'T' ? 't' : (t[0] === 'D' || t === 'BULL' ? 'd' : '')}" style="min-width:92px;text-align:center">${esc(t)}</div>`;
const statKachel = (l, w) => `<div class="stat"><div class="l">${l}</div><div class="w">${w}</div></div>`;

function effektZeigen(e) {
  let deko = '', inhalt = '', dauer = 4000, klasse = '';
  if (e.neun) {
    dauer = 11000; klasse = ' neunfx';
    deko = `<g class="drehen">${strahlen(800, 380, 24, 1400, '#F2C14E', 0.07)}</g>${konfetti(150)}`;
    const auf = [0, 3, 6].map((k) => `<div class="neun-auf"><div class="reihe" style="gap:8px">${e.neun.slice(k, k + 3).map((d) => `<span class="neun-d">${esc(d)}</span>`).join('')}</div></div>`).join('');
    inhalt = `<div class="lab" style="color:#F2C14E;letter-spacing:8px">Perfektes Leg</div>
      <div class="gross" style="font-size:220px;color:#F2C14E;text-shadow:0 0 40px rgba(242,193,78,.45)">Neun-Darter</div>
      ${e.spitzname ? `<div class="spitz" style="font-size:30px">„${esc(e.spitzname)}“</div>` : ''}
      <div class="num" style="font-weight:800;font-size:80px;text-transform:uppercase">${esc(e.name)}</div>
      <div class="reihe" style="gap:40px;margin-top:14px">${auf}</div>
      <div class="pill" style="margin-top:16px;background:rgba(0,0,0,.45);color:#F2E2C4;font-size:16px">Eingetragen in die Hall of Fame</div>`;
  } else if (e.typ === 'ricky_level') {
    dauer = 3400; klasse = ' rk-fx';
    deko = `<g class="drehen">${strahlen(800, 450, 24, 1200, '#F4C95D', 0.07)}</g>`;
    inhalt = rickyLevelEffekt(e);
  } else if (e.typ === '180') {
    deko = `<g class="drehen">${strahlen(800, 470, 24, 1100, '#3DFF8A', 0.07)}</g>${ringeSvg(800, 470)}`;
    inhalt = `<div class="sub" style="font-size:46px;letter-spacing:12px">One hundred and</div>
      <div class="gross" style="font-size:440px;letter-spacing:-6px;color:var(--accent);text-shadow:10px 10px 0 rgba(61,255,138,.16)">180</div>
      <div class="reihe" style="align-items:center;margin-top:26px"><div class="num" style="font-weight:800;font-size:48px;letter-spacing:3px;text-transform:uppercase">${esc(e.name)}</div>
      <div class="pill" style="background:var(--panel)">${e.anzahl}. 180 in diesem Match</div></div>`;
  } else if (e.typ === 'bust') {
    klasse = ' bust'; dauer = 2400;
    inhalt = `<div class="stempel">NO SCORE</div><div class="sub" style="font-size:44px;margin-top:18px">${esc(e.name)} · überworfen</div>
      <div class="reihe">${(e.darts || []).map(chipT).join('')}<div class="pill" style="background:var(--panel);font-size:18px">Rest bleibt <b style="color:var(--text)">${e.rest}</b></div></div>`;
  } else if (e.typ === 'weltmeister') {
    dauer = 14000;
    const st = e.turnier || {};
    deko = `<g class="drehen">${strahlen(800, 380, 30, 1300, '#FFB547', 0.06)}</g>${konfetti(140)}`;
    inhalt = `${POKAL(180, true)}<div class="lab" style="color:var(--amber)">Darts-Weltmeister</div>
      ${e.spitzname ? `<div class="spitz" style="font-size:34px">„${esc(e.spitzname)}“</div>` : ''}
      <div class="gross" style="font-size:210px;letter-spacing:6px">${esc(e.name)}</div>
      <div class="sub" style="font-size:36px">Finale gewonnen <span style="color:var(--accent)">${esc(e.stand)}</span>${e.gegner && e.gegner.length === 1 ? ' gegen ' + esc(e.gegner[0]) : ''}</div>
      <div class="reihe" style="margin-top:22px">${statKachel('TURNIER-Ø', (st.avg || 0).toFixed(2))}${statKachel('SPIELE', (st.siege || 0) + ' / ' + (st.spiele || 0))}${statKachel('180ER', st.n180 || 0)}${statKachel('HÖCHSTES FINISH', st.finish || '–')}${statKachel('CHECKOUT', (st.quote || 0) + ' %')}</div>`;
  } else if (e.typ === 'match' && e.whitewash) {
    dauer = 9000;
    const st = e.statistik || {};
    const wellen = [[640, .08], [700, .1], [760, .12]].map(([y, o]) => `<path class="welle" d="M0 ${y} Q200 ${y - 30} 400 ${y} T800 ${y} T1200 ${y} T1600 ${y} T2000 ${y} L2000 900 L0 900 Z" fill="#7FB3E6" fill-opacity="${o}"/>`).join('');
    const blasen = [[180, 180, 22], [260, 120, 12], [1380, 200, 26], [1460, 140, 14], [120, 520, 16], [1500, 560, 18], [300, 640, 10], [1320, 660, 12]].map(([x, y, r], k) => `<circle class="blase" style="animation-delay:${k * .3}s" cx="${x}" cy="${y}" r="${r}" fill="none" stroke="#BFE0FF" stroke-opacity=".35" stroke-width="2"/>`).join('');
    deko = wellen + blasen;
    inhalt = `<div class="lab" style="color:#BFE0FF">Game shot, and the match</div><div class="gross" style="font-size:230px;color:#BFE0FF">Whitewash</div>
      <div class="sub" style="font-size:44px;color:var(--text)">${esc(e.name)} gewinnt ${esc(e.stand)}${e.gegner && e.gegner.length === 1 ? ' gegen ' + esc(e.gegner[0]) : ''}</div>
      <div class="reihe" style="margin-top:16px">${statKachel('MATCH-Ø', (st.avg || 0).toFixed(2))}${statKachel('LEGS ABGEGEBEN', '0')}${statKachel('CHECKOUT', Math.round(st.quote || 0) + ' %')}</div>`;
  } else if (e.typ === 'match') {
    dauer = 9000;
    const st = e.statistik || {};
    deko = `<g class="drehen">${strahlen(800, 420, 28, 1200, '#FFB547', 0.05)}</g>${konfetti(110)}`;
    inhalt = `${POKAL(150, false)}<div class="lab" style="color:var(--amber)">Game Shot · and the Match</div>
      ${e.spitzname ? `<div class="spitz" style="font-size:30px">„${esc(e.spitzname)}“</div>` : ''}
      <div class="gross" style="font-size:200px;letter-spacing:5px">${esc(e.name)}</div>
      <div class="sub" style="font-size:44px">gewinnt <span style="color:var(--accent)">${esc(e.stand)}</span>${e.gegner && e.gegner.length === 1 ? ' gegen ' + esc(e.gegner[0]) : ''}</div>
      <div class="reihe" style="margin-top:24px">${st.zeilen ? st.zeilen.map(([l, w]) => statKachel(esc(l).toUpperCase(), esc(w))).join('') : statKachel('MATCH-Ø', (st.avg || 0).toFixed(2)) + statKachel('CHECKOUT', Math.round(st.quote || 0) + ' %') + statKachel('180ER', st.n180 || 0) + statKachel('HÖCHSTES FINISH', st.finish || '–')}</div>`;
  } else if (e.typ === '26') {
    const wasch = `<svg aria-hidden="true" width="120" height="132" viewBox="0 0 120 132"><rect x="6" y="6" width="108" height="120" rx="12" fill="#E9EEEC" stroke="#9AA8A1" stroke-width="3"/><rect x="6" y="6" width="108" height="26" rx="12" fill="#D3DAD6"/><circle cx="24" cy="19" r="5" fill="#3DFF8A"/><rect x="40" y="15" width="44" height="8" rx="4" fill="#9AA8A1"/><circle cx="60" cy="78" r="36" fill="#1D2A33" stroke="#9AA8A1" stroke-width="5"/><g class="trommel"><circle cx="60" cy="78" r="27" fill="#3A6EA5"/><path d="M36 82 Q48 70 60 82 T84 82 L84 95 Q60 110 36 95 Z" fill="#7FB3E6"/><circle cx="50" cy="70" r="4" fill="#fff" fill-opacity=".8"/><circle cx="70" cy="66" r="3" fill="#fff" fill-opacity=".7"/></g></svg>`;
    $ov.className = 'gag';
    $ov.innerHTML = `<div class="gag-karte">${wasch}<div><div class="num" style="font-weight:800;font-size:44px;line-height:.9;color:#7FB3E6;text-transform:uppercase">Bed &amp;<br>Breakfast</div><div style="font-size:14px;color:var(--muted);margin-top:6px">${esc(e.name)}: ${(e.darts || []).map(esc).join(' · ')} = 26 – Waschgang läuft …</div></div></div>`;
    $ov.hidden = false; clearTimeout(fxTimer); fxTimer = setTimeout(() => { $ov.hidden = true; }, 3800); $ov.onclick = () => { $ov.hidden = true; };
    return;
  } else if (e.variante === 'shanghai') {
    dauer = 5500;
    deko = `<g class="drehen">${strahlen(800, 430, 16, 1100, '#FFB547', 0.06)}</g>${ringeSvg(800, 430, '#FFB547')}`;
    inhalt = `<div class="lab" style="color:var(--amber)">Single · Double · Triple</div><div class="gross" style="font-size:230px;color:var(--amber)">Shanghai</div>
      <div class="reihe">${(e.weg || []).map(chipT).join('')}</div><div class="sub" style="font-size:40px;color:var(--text)">${e.finish} Finish · ${esc(e.name)}</div>`;
  } else if (e.variante === 'bullseye') {
    dauer = 5000;
    deko = [[300, '#E0474C', .25], [220, '#2E9E5B', .35], [150, '#E0474C', .5], [90, '#2E9E5B', .7]].map(([r, f, o]) => `<circle cx="800" cy="360" r="${r}" fill="none" stroke="${f}" stroke-width="4" stroke-opacity="${o}"/>`).join('') + '<g class="puls"><circle cx="800" cy="360" r="44" fill="#E0474C"/></g>' + strahlen(800, 360, 24, 1100, '#E0474C', 0.04);
    inhalt = `<div style="height:330px"></div><div class="gross" style="font-size:150px;color:#FF6B6B">Bullseye Finish</div><div class="sub" style="font-size:40px;color:var(--text)">${e.finish} · Game shot, and the ${e.typ}!</div>
      <div class="reihe">${(e.weg || []).map(chipT).join('')}</div><div class="sub" style="font-size:28px">${esc(e.name)}</div>`;
  } else if (e.variante === 'high') {
    dauer = 5000;
    deko = `${ringeSvg(800, 450)}<g class="drehen">${strahlen(800, 450, 20, 1100, '#3DFF8A', 0.05)}</g>`;
    inhalt = `<div class="lab" style="color:var(--accent)">High Finish</div><div class="gross" style="font-size:360px;color:var(--accent)">${e.finish}</div>
      <div class="sub" style="font-size:40px">Ton-plus Checkout</div><div class="reihe">${(e.weg || []).map(chipT).join('')}</div><div class="sub" style="font-size:34px;color:var(--text)">${esc(e.name)} · Game shot, and the ${e.typ}!</div>`;
  } else if (e.big_fish) {
    dauer = 6500;
    const fisch = `<svg aria-hidden="true" width="150" height="90" viewBox="0 0 150 90"><path d="M10 45 C40 5 95 5 120 45 C95 85 40 85 10 45 Z" fill="none" stroke="#FFB547" stroke-width="5" stroke-linejoin="round"/><path d="M120 45 L145 20 L145 70 Z" fill="none" stroke="#FFB547" stroke-width="5" stroke-linejoin="round"/><circle cx="40" cy="38" r="5" fill="#FFB547"/></svg>`;
    deko = `<g class="drehen">${strahlen(800, 470, 30, 1200, '#FFB547', 0.06)}</g>${ringeSvg(800, 470, '#FFB547')}${konfetti(60)}`;
    inhalt = `${fisch}<div class="sub" style="font-size:52px;letter-spacing:14px;color:var(--amber)">The Big Fish</div>
      <div class="gross" style="font-size:380px;color:var(--amber);text-shadow:10px 10px 0 rgba(255,181,71,.18)">170</div>
      <div class="reihe" style="align-items:center">${(e.weg || []).map(chipT).join('')}</div>
      <div class="sub" style="font-size:40px">${esc(e.name)} · Game shot, and the ${e.typ}!</div>`;
  } else {
    dauer = e.typ === 'set' ? 5500 : 4000;
    deko = ringeSvg(800, 450);
    const sub = { leg: 'und das Leg', set: 'und das Set' }[e.typ];
    inhalt = `<div class="pill" style="background:var(--panel)">${esc(e.stand || '')}</div>
      <div class="gross" style="font-size:210px;letter-spacing:4px;color:var(--accent)">Game Shot</div>
      <div class="sub" style="font-size:64px;letter-spacing:6px;color:var(--text)">${sub}</div>
      <div class="num" style="font-weight:800;font-size:44px;letter-spacing:2px;text-transform:uppercase;color:#C9D3CE;animation:hoch .5s .4s ease-out both">${esc(e.name)}</div>
      ${e.modus ? `<div class="pill" style="background:var(--panel);margin-top:14px">${esc(e.text || '')}</div>` : `<div class="reihe" style="margin-top:14px"><div class="co"><div class="lab">Checkout</div><div class="weg">${e.finish}</div><div class="num" style="font-size:26px;color:#D9C9A6">${(e.weg || []).map(esc).join(' · ')}</div></div></div>`}`;
  }
  $ov.className = 'fx' + klasse;
  $ov.style.cssText = '';
  $ov.innerHTML = `<div class="buehne2"><svg class="deko" aria-hidden="true" width="1600" height="900" viewBox="0 0 1600 900">${deko}</svg><div class="mitte">${inhalt}</div></div>`;
  $ov.hidden = false;
  skalieren();
  clearTimeout(fxTimer);
  fxTimer = setTimeout(() => { $ov.hidden = true; }, dauer);
  $ov.onclick = () => { $ov.hidden = true; };
}

// ============================================================ Statistik am Ende
function heatSvg(heat) {
  const max = Math.max(1, ...Object.values(heat));
  const farbe = (v) => {
    const st = [[0, [22, 33, 28]], [0.15, [27, 70, 52]], [0.45, [38, 170, 100]], [0.75, [61, 255, 138]], [1, [255, 224, 102]]];
    for (let i = 1; i < st.length; i++) if (v <= st[i][0]) { const [a, ca] = st[i - 1], [b, cb] = st[i], t = (v - a) / (b - a || 1); return 'rgb(' + ca.map((c, k) => Math.round(c + (cb[k] - c) * t)).join(',') + ')'; }
    return 'rgb(255,224,102)';
  };
  const bogen = (r1, r2, i) => {
    const a1 = (i * 18 - 9 - 90) * Math.PI / 180, a2 = (i * 18 + 9 - 90) * Math.PI / 180;
    const p = (r, a) => [r * Math.cos(a), r * Math.sin(a)].map((v) => v.toFixed(2)).join(' ');
    return `M${p(r2, a1)} A${r2} ${r2} 0 0 1 ${p(r2, a2)} L${p(r1, a2)} A${r1} ${r1} 0 0 0 ${p(r1, a1)} Z`;
  };
  let s = '';
  ORDER.forEach((seg, i) => {
    [[15.9, 99, 'innen'], [99, 107, 'triple'], [107, 162, 'aussen'], [162, 170, 'double']].forEach(([r1, r2, ring]) => { s += `<path d="${bogen(r1, r2, i)}" fill="${farbe((heat[seg + ':' + ring] || 0) / max)}" stroke="#0A0F0D" stroke-width="0.8"/>`; });
    const a = (i * 18 - 90) * Math.PI / 180;
    s += `<text x="${(186 * Math.cos(a)).toFixed(1)}" y="${(186 * Math.sin(a) + 6).toFixed(1)}" text-anchor="middle" font-family="Barlow Condensed, sans-serif" font-weight="700" font-size="18" fill="#9AA8A1">${seg}</text>`;
  });
  s += `<circle r="15.9" fill="${farbe((heat['25:25'] || 0) / max)}" stroke="#0A0F0D"/><circle r="6.35" fill="${farbe((heat['25:bull'] || 0) / max)}" stroke="#0A0F0D"/>`;
  return `<svg role="img" aria-label="Heatmap der Treffer" viewBox="-205 -205 410 410" style="width:100%;max-width:380px">${s}</svg>`;
}
function endeRendern() {
  const st = Z.statistik || [], g = Z.spiel;
  const sieger = g && g.sieger !== null ? g.spieler[g.sieger].name : '';
  const zeilen = [
    ['3-Dart-Average', (p) => p.avg.toFixed(2), 'max', (p) => p.avg], ['First-9-Average', (p) => p.f9.toFixed(2), 'max', (p) => p.f9],
    ['Checkout-Quote', (p) => p.checkout_quote.toFixed(1) + ' % (' + p.checkouts + '/' + p.darts_auf_doppel + ')', 'max', (p) => p.checkout_quote],
    ['Höchstes Finish', (p) => p.hoechstes_finish || '–', 'max', (p) => p.hoechstes_finish], ['Bestes Leg', (p) => p.bestes_leg ? p.bestes_leg + ' Darts' : '–', 'min', (p) => p.bestes_leg || 999],
    ['Höchste Aufnahme', (p) => p.hoechste, 'max', (p) => p.hoechste], ['180er', (p) => p.n180, 'max', (p) => p.n180], ['140+', (p) => p.n140, 'max', (p) => p.n140],
    ['100+', (p) => p.n100, 'max', (p) => p.n100], ['60+', (p) => p.n60, 'max', (p) => p.n60], ['Triple-Quote', (p) => p.triple_quote.toFixed(1) + ' %', 'max', (p) => p.triple_quote],
    ['Legs gewonnen', (p) => p.legs, 'max', (p) => p.legs], ['Darts gesamt', (p) => p.darts, '', (p) => p.darts], ['Aufnahmen', (p) => p.visits, '', (p) => p.visits],
  ];
  const modusSt = st[0] && st[0].zeilen;
  const tab = modusSt ? modusTabelle(st) : zeilen.map(([lab, f, best, wf]) => {
    const vals = st.map(wf), ziel = best === 'max' ? Math.max(...vals) : best === 'min' ? Math.min(...vals) : null;
    return `<tr><td>${lab}</td>${st.map((p, i) => `<td class="${st.length > 1 && ziel !== null && vals[i] === ziel ? 'best' : ''}">${f(p)}</td>`).join('')}</tr>`;
  }).join('');
  heatSpieler = Math.min(heatSpieler, st.length - 1);
  const hp = st[heatSpieler] || { heat: {}, doppel: {}, name: '' };
  const doppel = Object.entries(hp.doppel).sort((a, b) => b[1][1] - a[1][1]).slice(0, 6).map(([d, [h, v]]) =>
    `<div class="dbar"><div class="num" style="font-weight:700;font-size:22px">${d}</div><div class="balken"><div style="width:${Math.round(100 * h / v)}%"></div></div><div style="font-size:14px;color:var(--muted);text-align:right">${h}/${v} · ${Math.round(100 * h / v)} %</div></div>`).join('') || '<div style="color:var(--muted)">Keine Würfe aufs Doppel</div>';
  $app.innerHTML = `<div class="seite">
    <div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab">Matchstatistik · ${esc(g ? g.format : '')}</div>
      <div class="titel">${esc(sieger)} gewinnt <span style="color:var(--accent)">${esc(g ? g.stand : '')}</span></div></div>
      <div style="display:flex;gap:10px">${Z.online ? (Z.online.rolle === 'host' ? `<button type="button" class="knopf" id="on-ende-weg">Duell verlassen</button><button type="button" class="knopf" id="on-revanche" style="background:var(--accent);border-color:var(--accent);color:var(--ink);font-weight:700">Revanche (online)</button>` : `<button type="button" class="knopf" id="on-ende-weg">Duell verlassen</button><span class="pill">Warte auf Revanche von ${esc((Z.online.gegner || {}).name || '')} …</span>`) : Z.karriere_match ? `<button type="button" class="knopf" id="zurkar" style="background:var(--accent);border-color:var(--accent);color:var(--ink);font-weight:700">Zurück zur Karriere</button>` : Z.liga_match ? `<button type="button" class="knopf" id="zurliga" style="background:#B98CFF;border-color:#B98CFF;color:#160D26;font-weight:700">Zurück zur Liga</button>` : Z.pairs_match ? `<button type="button" class="knopf" id="zurpairs" style="background:var(--amber);border-color:var(--amber);color:#1A1206;font-weight:700">Zurück zur Pairs-WM</button>` : Z.wm_match ? `<button type="button" class="knopf" id="zurwm" style="background:var(--amber);border-color:var(--amber);color:#1A1206;font-weight:700">🏆 Zurück zur WM</button>` : `<button type="button" class="knopf" id="zummenue">Menü</button><button type="button" class="knopf" id="revanche">Revanche</button><button type="button" class="knopf" id="neu" style="background:var(--accent);border-color:var(--accent);color:var(--ink);font-weight:700">Neues Spiel</button>`}${Z.spiel && Z.spiel.vorleg && Z.ende_korrigierbar ? '<button type="button" class="knopf" id="ende-korr">✎ Letzte Aufnahme korrigieren</button>' : ''}</div></div>
    <div class="zwei">
      <div class="card tabelle"><table><thead><tr><th></th>${st.map((p) => `<th>${esc(p.name)}</th>`).join('')}</tr></thead><tbody>${tab}</tbody></table></div>
      <div style="display:flex;flex-direction:column;gap:18px">
        <div class="card heat">${heatSvg(hp.heat)}<div style="display:flex;flex-direction:column;gap:14px"><div class="lab">Heatmap · ${esc(hp.name)}</div>
          <div style="font-size:15px;color:#C9D3CE;line-height:1.5">Wo die Darts gelandet sind: hell = oft getroffen.</div>
          <div class="chips">${st.map((p, i) => `<button type="button" class="chip${i === heatSpieler ? ' an' : ''}" data-heat="${i}">${esc(p.name)}</button>`).join('')}</div></div></div>
        ${modusSt ? '' : `<div class="card" style="padding:18px 22px;display:flex;flex-direction:column;gap:12px"><div class="lab">Doppelquote · ${esc(hp.name)}</div>${doppel}</div>`}
      </div></div></div>`;
  const zw = document.getElementById('zurwm'), zl = document.getElementById('zurliga'), zk = document.getElementById('zurkar');
  const ow = document.getElementById('on-ende-weg');
  const ek = document.getElementById('ende-korr'); if (ek) ek.onclick = () => verlaufDialog('vor', true);
  if (ow) { ow.onclick = () => aktion('online_verlassen'); const orv = document.getElementById('on-revanche'); if (orv) orv.onclick = () => aktion('online_starten'); }
  else if (zk) zk.onclick = () => aktion('karriere_zurueck');
  else if (zl) zl.onclick = () => aktion('liga_zurueck');
  else if (zw) zw.onclick = () => aktion('wm_zurueck');
  else if (document.getElementById('zurpairs')) document.getElementById('zurpairs').onclick = () => aktion('pairs_zurueck');
  else { document.getElementById('revanche').onclick = () => aktion('revanche'); document.getElementById('neu').onclick = () => aktion('setup_oeffnen'); document.getElementById('zummenue').onclick = () => aktion('menue'); }
  $app.querySelectorAll('[data-heat]').forEach((el) => el.onclick = () => { heatSpieler = +el.dataset.heat; endeRendern(); });
}

// ============================================================ Fernbedienung
function remoteRendern() {
  if (Z.walkon) return walkonRendern(true);
  if (Z.ausbullen) {
    const ab = Z.ausbullen, p = ab.spieler[ab.werfer];
    $app.innerHTML = `<div class="remote" style="gap:14px">
      <div class="lab" style="color:var(--accent)">Ausbullen</div>
      ${ab.spieler.map((s, k) => `<div style="display:flex;justify-content:space-between;align-items:center;padding:10px 14px;background:var(--panel);border:1px solid ${k === ab.werfer && ab.ergebnis === null ? 'var(--accent)' : 'var(--line)'};border-radius:8px"><span class="num" style="font-weight:800;font-size:26px;text-transform:uppercase">${esc(s.name)}</span><span class="num" style="font-size:26px;color:var(--amber)">${s.wurf ? s.wurf.mm + ' mm' : '–'}</span></div>`).join('')}
      ${ab.ergebnis !== null ? `<div class="banner"><b>${esc(ab.spieler[ab.ergebnis].name)} beginnt!</b></div>`
        : p.bot ? `<div class="banner" style="border-color:var(--line)"><b style="color:var(--accent)">${esc(p.name)} wirft …</b></div>`
        : `<div style="font-size:14px;color:var(--muted)">${esc(p.name)}: Wo ist der Dart gelandet? (Die Kamera erkennt ihn auch automatisch.)</div>
          <div class="pad3" style="grid-template-columns:1fr 1fr">${[['bull', 'Bull'], ['25', '25er-Ring'], ['knapp', 'Knapp daneben'], ['weit', 'Weit daneben']].map(([w, t]) => `<button type="button" data-bull="${w}">${t}</button>`).join('')}</div>`}
      <div style="display:flex;justify-content:flex-end;margin-top:auto"><button type="button" class="knopf klein" id="r-menue">Menü</button></div></div>`;
    $app.querySelectorAll('[data-bull]').forEach((el) => el.onclick = () => aktion('bull_hand', { wert: el.dataset.bull }));
    document.getElementById('r-menue').onclick = verlassenDialog;
    return;
  }
  const g = Z.spiel, p = g.spieler[g.dran];
  const tiles = [0, 1, 2].map((k) => { const w = g.aufnahme[k]; return `<button type="button" class="r-tile${rSel === k ? ' sel' : ''}${w !== undefined && (g.aufnahme_unsicher || [])[k] ? ' u' : ''}${w === undefined && k === g.aufnahme.length && !g.bust && !g.gewonnen ? ' frei' : ''}" data-tile="${k}" ${w === undefined ? 'disabled' : ''}><span class="k-lab">DART ${k + 1}</span><span class="k-wert">${w ?? '–'}</span></button>`; }).join('');
  const banner = Z.banner ? `<div class="banner" style="flex-direction:column;align-items:stretch;font-size:15px"><b>${esc(Z.banner.text)}</b>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px"><button type="button" class="knopf klein" id="eintragen" style="background:var(--amber);border-color:var(--amber);color:#1A1206">Unten eintippen</button><button type="button" class="knopf klein" id="null">Daneben (0)</button></div></div>` : '';
  const alt = Z.alternative ? `<button type="button" class="knopf klein" id="alt" style="border-color:var(--amber);color:var(--amber)">Knapp! Doch ${esc(Z.alternative)}?</button>` : '';
  const info = rSel !== null ? `Dart ${rSel + 1} korrigieren: Feld antippen` : (g.aufnahme.length < 3 && !g.bust && !g.gewonnen ? 'Fehlender Dart? Einfach Feld antippen' : 'Dart antippen zum Korrigieren');
  const tur = Z.design && TURNIERE[Z.design] ? TURNIERE[Z.design][0] : null;
  const restLab = g.modus && g.modus !== 'x01' ? REST_LABEL[g.modus] : 'Rest';
  const mitSets = g.einheit === 'sets';
  const zeilen = g.spieler.map((s, k) => {
    const akt = k === g.dran;
    const zusatz = [akt ? 'am Wurf' : '', Number(s.avg) > 0 ? 'Ø ' + Number(s.avg).toFixed(1) : '', s.bot ? 'CPU' : ''].filter(Boolean).join(' · ');
    return `<div class="r-sp${akt ? ' akt' : ''}"><div class="n">${esc(s.name)}<small>${esc(zusatz)}</small></div><div class="l">${mitSets ? `${s.sets}<small>${s.legs}</small>` : s.legs}</div><div class="r">${s.rest}</div></div>`;
  }).join('');
  const verlauf = (g.leg_verlauf || []).slice(-6).reverse().map((e) => `<div class="r-vz"><b>${esc(e.name)}</b><span class="c">${e.darts.map(esc).join(' · ')}</span><span class="${e.punkte >= 180 ? 'h' : ''}">${e.bust ? 'BUST' : e.punkte}</span><span>${e.rest}</span></div>`).join('');
  $app.innerHTML = `<div class="remote r-spiel">
   <div class="r-links">
    <div class="r-oben">${tur ? `<span class="r-badge">${esc(tur)}</span>` : `<span class="lab" style="font-size:11px">${esc(g.format)}</span>`}<div style="display:flex;gap:6px"><button type="button" class="knopf klein" id="r-verlauf">Verlauf</button><button type="button" class="knopf klein" id="r-pause" aria-label="${Z.pause ? 'Weiter' : 'Pause'}">${Z.pause ? '▶' : '❚❚'}</button><button type="button" class="knopf klein" id="r-menue">Menü</button></div></div>
    ${Z.pause ? '<div class="banner" style="border-color:var(--accent)"><b style="color:var(--accent)">Pause</b><span>Spiel ist angehalten</span></div>' : ''}
    <div class="r-zeilen" aria-label="${esc(restLab)}">${zeilen}</div>
    ${g.checkout ? `<div class="r-co"><span>${p.bot ? 'Checkout' : 'Dein Checkout'}</span><b>${g.checkout.join(' · ')}</b></div>` : ''}
    <div class="r-verlauf"><div class="lab" style="font-size:11px">Letzte Aufnahmen</div>${verlauf || '<div style="color:var(--dim);font-size:14px">Noch keine Aufnahmen in diesem Leg</div>'}</div>
   </div>
   <div class="r-rechts">
    <div class="r-tiles">${tiles}</div>
    ${p.bot || (Z.online && g.dran !== Z.online.ich) ? `<div class="banner" style="border-color:var(--line)"><b style="color:var(--accent)">${esc(p.name)} wirft${Z.online && !p.bot ? ' (online)' : ''} …</b></div>` : ''}${banner}${alt}
    <div class="r-info">${info}</div>
    <div class="mult">${[1, 2, 3].map((m) => `<button type="button" data-mult="${m}" class="${rMult === m ? 'an' : ''}">${['Single', 'Double', 'Triple'][m - 1]}</button>`).join('')}</div>
    <div class="pad">${Array.from({ length: 20 }, (_, i) => `<button type="button" data-feld="${i + 1}">${i + 1}</button>`).join('')}</div>
    <div class="pad3"><button type="button" data-feld="25">25</button><button type="button" data-feld="BULL">Bull</button><button type="button" data-feld="0">0</button></div>
    <div class="r-unten"><button type="button" class="knopf" id="zurueck">Rückgängig</button><button type="button" class="knopf r-weiter" id="weiter">Darts gezogen · Weiter</button></div>
   </div>
  </div>`;
  $app.querySelectorAll('[data-tile]').forEach((el) => el.onclick = () => { const k = +el.dataset.tile; rSel = rSel === k ? null : k; remoteRendern(); });
  $app.querySelectorAll('[data-mult]').forEach((el) => el.onclick = () => { rMult = +el.dataset.mult; remoteRendern(); });
  $app.querySelectorAll('[data-feld]').forEach((el) => el.onclick = () => {
    const f = el.dataset.feld, wert = (f === 'BULL' || f === '0' || f === '25') ? f : ['', 'D', 'T'][rMult - 1] + f;
    if (rSel !== null) aktion('ersetzen', { index: rSel, wert }); else aktion('dart', { wert });
    rSel = null; rMult = 1;
  });
  document.getElementById('zurueck').onclick = () => aktion('loeschen');
  document.getElementById('weiter').onclick = () => aktion('weiter');
  document.getElementById('r-menue').onclick = verlassenDialog;
  document.getElementById('r-verlauf').onclick = () => verlaufDialog();
  document.getElementById('r-pause').onclick = () => aktion('pause', { an: !Z.pause });
  if (Z.ricky_match) rickyHandySpielDeko();
  const n0 = document.getElementById('null'); if (n0) n0.onclick = () => aktion('fehlt_null');
  const ein = document.getElementById('eintragen'); if (ein) ein.onclick = () => aktion('banner_weg');
  const a = document.getElementById('alt'); if (a) a.onclick = () => aktion('alternative');
}

// ============================================================ TV-Fenster
async function tvFensterOeffnen() {
  let lage = 'popup=yes,width=1280,height=720';
  try {   // Chrome/Edge: Fenster direkt auf den zweiten Bildschirm (TV) legen
    if ('getScreenDetails' in window) {
      const sd = await window.getScreenDetails();
      const tv = sd.screens.find((x) => x !== sd.currentScreen) || null;
      if (tv) lage += `,left=${tv.availLeft},top=${tv.availTop},width=${tv.availWidth},height=${tv.availHeight}`;
    }
  } catch (e) { /* ohne Erlaubnis: normales Fenster */ }
  const w = window.open('/?tv=1', 'dartscorer_tv', lage);
  if (!w) meldungZeigen({ ok: false, text: 'Fenster wurde blockiert – bitte Pop-ups für diese Seite erlauben' });
}
if (TVMODUS) {
  document.documentElement.classList.add('tvmodus');
  const hinweis = document.createElement('button');
  hinweis.type = 'button'; hinweis.id = 'tv-vollbild';
  hinweis.innerHTML = '<b>📺 Auf den TV ziehen, dann hier klicken</b><span>Das Fenster geht in den Vollbildmodus. Beenden mit Esc.</span>';
  document.body.appendChild(hinweis);
  const zeigen = () => { hinweis.hidden = !!(document.fullscreenElement || document.webkitFullscreenElement); };
  hinweis.onclick = () => {
    const el = document.documentElement;
    if (el.requestFullscreen) el.requestFullscreen(); else if (el.webkitRequestFullscreen) el.webkitRequestFullscreen();
  };
  document.addEventListener('fullscreenchange', zeigen); document.addEventListener('webkitfullscreenchange', zeigen);
  let maus;   // Mauszeiger auf dem TV ausblenden
  document.addEventListener('mousemove', () => { document.documentElement.classList.remove('ohnemaus'); clearTimeout(maus); maus = setTimeout(() => document.documentElement.classList.add('ohnemaus'), 2000); });
  document.title = 'Dart Scorer · TV';
}

// ============================================================ Tastatur
function eingabe(titel, fertig) {
  $modal.innerHTML = `<div class="card box"><div class="lab">${esc(titel)}</div><input id="feld" placeholder="z. B. T20, D16, 25, BULL, 0" autocomplete="off">
    <div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="knopf klein" id="abbr">Abbrechen</button><button type="button" class="knopf klein" id="ok" style="background:var(--accent);color:var(--ink);border-color:var(--accent)">Übernehmen</button></div></div>`;
  $modal.hidden = false;
  const f = document.getElementById('feld'); f.focus();
  const zu = () => { $modal.hidden = true; };
  document.getElementById('abbr').onclick = zu;
  document.getElementById('ok').onclick = () => { if (f.value.trim()) fertig(f.value.trim().toUpperCase()); zu(); };
  f.onkeydown = (e) => { if (e.key === 'Enter') document.getElementById('ok').click(); if (e.key === 'Escape') zu(); };
}
document.addEventListener('keydown', (e) => {
  if (REMOTE || !Z || Z.bildschirm !== 'spiel' || !$modal.hidden) return;
  if (e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.tagName === 'SELECT')) return;
  if (e.key === 'Escape') { verlassenDialog(); return; }
  if (e.key.toLowerCase() === 'p') { aktion('pause', { an: !Z.pause }); return; }
  if (Z.pause) { if (e.key === ' ') { e.preventDefault(); aktion('pause', { an: false }); } return; }
  if (e.key.toLowerCase() === 'u') { verlaufDialog(); return; }
  if (Z.walkon) { if (e.key === ' ') { e.preventDefault(); aktion('walkon_skip'); } return; }
  const k = e.key.toLowerCase();
  if (['1', '2', '3'].includes(k)) { const i = +k - 1; if (i < Z.spiel.aufnahme.length) eingabe(`Dart ${i + 1} korrigieren`, (w) => aktion('ersetzen', { index: i, wert: w })); }
  else if (k === 'e') eingabe('Fehlenden Dart eintragen', (w) => aktion('dart', { wert: w }));
  else if (k === 'z') aktion('loeschen');
  else if (k === 'a') aktion('alternative');
  else if (k === ' ') { e.preventDefault(); aktion('weiter'); }
  else if (k === 'k') aktion('kalibrieren');
  else if (k === 'f') { if (!document.fullscreenElement) document.documentElement.requestFullscreen().catch(() => {}); else document.exitFullscreen(); }
});


// ============================================================ Darts-WM
let wmCfg = null, wmProfis = null, wmReserve = [];
async function wmProfisLaden() {
  try { const d = await (await fetch('/api/wm_spieler', { cache: 'no-store' })).json(); wmProfis = d.spieler || d; wmReserve = d.reserve || []; } catch (e) { wmProfis = []; }
  if (wmCfg && !wmCfg.profis) wmCfg.profis = alleProfis().slice().sort((a, b) => b.avg - a.avg).map((p) => p.name);
  if (ligaCfg && !ligaCfg.profis) ligaCfg.profis = wmProfis.slice(0, 6).map((p) => p.name);
  if (Z && $modal.hidden) { if (Z.bildschirm === 'wm_setup') wmSetupRendern(); if (Z.bildschirm === 'liga_setup') ligaSetupRendern(); }
}
const alleProfis = () => (wmProfis || []).concat(wmReserve || []);
function profiWaehlen(belegt, titel, fertig) {
  const frei = alleProfis().filter((p) => !belegt.includes(p.name));
  $modal.innerHTML = `<div class="card box" style="width:min(820px,94vw);max-height:86vh;overflow:auto"><div class="lab">${esc(titel)}</div>
    <div class="land-raster" style="grid-template-columns:repeat(auto-fill,minmax(240px,1fr))">${frei.map((p) => `<button type="button" class="land-wahl" data-pn="${esc(p.name)}">${flagge(p.land, 30, 20)}<span style="display:flex;flex-direction:column;min-width:0"><b style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(p.name)}</b><span style="font-size:12px;color:var(--amber)">${esc(p.spitzname || '')}</span></span><span style="margin-left:auto;font-size:12px;color:var(--muted)">Ø ${p.avg}</span></button>`).join('') || '<div style="color:var(--muted)">Alle Profis sind schon dabei.</div>'}</div>
    <button type="button" class="knopf klein" id="pw-zu">Abbrechen</button></div>`;
  $modal.hidden = false;
  $modal.querySelectorAll('[data-pn]').forEach((el) => el.onclick = () => { $modal.hidden = true; fertig(el.dataset.pn); });
  document.getElementById('pw-zu').onclick = () => { $modal.hidden = true; };
}
function profilKarte(p) {
  const pr = p.profil || {};
  const balken = (l, v) => `<div style="display:grid;grid-template-columns:100px minmax(0,1fr) 28px;align-items:center;gap:10px"><span style="font-size:13px;color:var(--muted)">${l}</span><div style="height:8px;background:var(--panel2);border-radius:4px;overflow:hidden"><div style="width:${(v || 0) * 10}%;height:8px;background:${v >= 6 ? 'var(--accent)' : 'var(--amber)'}"></div></div><b class="num" style="font-size:18px;text-align:right">${v || '–'}</b></div>`;
  return `<div style="display:flex;flex-direction:column;gap:12px"><div style="display:flex;align-items:center;gap:10px">${flagge(p.land, 36, 24)}<div><div class="num" style="font-weight:800;font-size:30px;line-height:1;text-transform:uppercase">${esc(p.name)}</div><div style="font-size:13px;color:var(--amber)">${esc(p.spitzname || '')}</div></div></div>
    ${balken('Scoring', pr.scoring)}${balken('Doppel', pr.doppel)}${balken('Nerven', pr.nerven)}${balken('Konstanz', pr.konstanz)}
    <div style="display:flex;flex-wrap:wrap;gap:6px">${(pr.eigenschaften || []).map((e) => `<span class="pill" style="padding:5px 10px;font-size:13px">${esc(e)}</span>`).join('')}</div>
    <div style="font-size:13px;color:var(--muted)">Lieblingsdoppel: <b style="color:var(--text)">${esc(pr.lieblingsdoppel || '–')}</b> · Ø ${p.avg}</div>
    <div style="font-size:12px;color:var(--dim)">Spielstil in der App, frei erfunden.</div></div>`;
}
function profilZeigen(p) {
  $modal.innerHTML = `<div class="card box" style="width:min(460px,94vw)">${profilKarte(p)}<button type="button" class="knopf klein" id="pk-zu">Schließen</button></div>`;
  $modal.hidden = false;
  document.getElementById('pk-zu').onclick = () => { $modal.hidden = true; };
}
function wmSetupStart() {
  wmProfisLaden();
  profileLaden().then(() => { if (Z && Z.bildschirm === 'wm_setup' && $modal.hidden) wmSetupRendern(); });
  if (songs === null) songsLaden();
  wmCfg = { format: 'mittel', staerke: 'angepasst', niveau: 60, auslosung: 'gesetzt', groesse: 64, spieler: [{ name: '', spitzname: '', land: 'GER', walkon: null }],
    profis: wmProfis ? alleProfis().slice().sort((a, b) => b.avg - a.avg).map((p) => p.name) : null };
}
function wmSetupRendern() {
  const c = wmCfg;
  const G = alleProfis().length + c.spieler.length >= 64 ? (c.groesse || 64) : 32;
  const formate = [['kurz', 'Kurz', 'Ein Abend', 'Runde 1: First to 2 Legs<br>Finale: First to 5 Legs'],
    ['mittel', 'Mittel', 'Zwei, drei Abende', 'Runde 1: First to 3 Legs<br>Finale: First to 7 Legs'],
    ['original', 'Original', 'Wie im Fernsehen', 'Sets à 3 Legs<br>Runde 1: Best of 5 Sets<br>Finale: Best of 13 Sets']];
  const karte = ([w, t, sub, det]) => `<button type="button" data-fmt="${w}" style="display:flex;flex-direction:column;align-items:flex-start;gap:6px;padding:18px 20px;border-radius:10px;border:2px solid ${c.format === w ? 'var(--accent)' : 'var(--line)'};background:${c.format === w ? 'var(--tint)' : 'var(--panel2)'};color:var(--text);text-align:left">
    <span class="num" style="font-weight:800;font-size:32px;text-transform:uppercase">${t}</span><span style="font-size:14px;color:var(--muted)">${sub}</span><span style="font-size:13px;color:#C9D3CE;line-height:1.6">${det}</span></button>`;
  const anpass = (avg) => c.staerke === 'angepasst' ? Math.max(20, Math.min(112, c.niveau + (avg - 96) * 1.6)) : avg;
  const profiObj = (n) => alleProfis().find((p) => p.name === n);
  const feld = (c.profis || []).slice(0, G - c.spieler.length).map(profiObj).filter(Boolean).map((p) => ({ name: p.name, spitz: p.spitzname, avg: anpass(p.avg), mensch: false, land: p.land }))
    .concat(c.spieler.map((p, i) => ({ name: p.name || 'Spieler ' + (i + 1), spitz: p.spitzname, avg: c.niveau, mensch: true })))
    .sort((a, b) => b.avg - a.avg);
  const vergeben = new Set(c.spieler.map((p) => (p.name || '').trim().toLowerCase()));
  const freieProfile = profilListe.map((p) => p.name).filter((n) => n && !vergeben.has(n.toLowerCase()));
  const woText = (p) => p.walkon ? `♪ ${esc(p.walkon.titel)} · ab ${zeit(p.walkon.start || 0)}` : '♪ Walk-on wählen';
  $app.innerHTML = `<div class="seite">
    <div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab" style="color:var(--amber)">Neue Weltmeisterschaft</div><div class="titel">${G} Spieler · ein Weltmeister</div></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap"><button type="button" class="knopf" id="wm-zurueck">← Zurück</button><button type="button" class="knopf haupt" id="wm-start">Turnier starten →</button></div></div>
    <div class="zwei" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr))">
      <div class="card block">
        <div class="gruppe"><div class="lab">Turnierlänge</div><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px">${formate.map(karte).join('')}</div></div>
        <div class="gruppe"><div class="lab">Teilnehmer</div><div class="chips">${chip('wmgr', 64, G, '64 Spieler (wie im Ally Pally)')}${chip('wmgr', 32, G, '32 Spieler')}</div>
          <div style="font-size:14px;color:var(--muted)">${G === 64 ? 'Sechs Runden bis zum Titel. Mit „Kurz“ an einem langen Abend machbar.' : 'Fünf Runden, wie bisher.'}</div></div>
        <div class="gruppe"><div class="lab">Stärke der Profis</div>
          <div class="chips">${chip('wmst', 'angepasst', c.staerke, 'An mein Niveau angepasst')}${chip('wmst', 'original', c.staerke, 'Original (wie im TV)')}</div>
          ${c.staerke === 'angepasst' ? `<div class="stepper"><span>Dein Average ungefähr</span><span style="display:flex;align-items:center;gap:14px"><button type="button" data-niv="-5" aria-label="weniger">−</button><span class="wert">${c.niveau}</span><button type="button" data-niv="5" aria-label="mehr">+</button></span></div>
          <div style="font-size:14px;color:var(--muted);line-height:1.5">Die Profis werden um dein Niveau herum verteilt: Die Stärksten spielen etwa ${Math.round(anpass(103))}, die Schwächsten etwa ${Math.round(anpass(91))}. Die Reihenfolge bleibt wie in der echten Weltrangliste.</div>`
          : '<div style="font-size:14px;color:var(--amber);line-height:1.5">Achtung: Die Profis spielen wie im Fernsehen, mit Averages zwischen 91 und 103.</div>'}</div>
        <div class="gruppe"><div class="lab">Auslosung</div>
          <div class="chips">${chip('wmaus', 'gesetzt', c.auslosung, 'Setzliste (wie bei der WM)')}${chip('wmaus', 'zufall', c.auslosung, '🎲 Zufällig auslosen')}</div>
          <div style="font-size:14px;color:var(--muted);line-height:1.5">${c.auslosung === 'zufall' ? 'Alle ' + G + ' Spieler werden frei zugelost – auch Littler gegen Humphries in Runde 1 ist möglich. Im Turnierbaum kannst du bis zum ersten Match neu auslosen.' : 'Die Stärksten treffen erst spät aufeinander, wie im echten Turnier.'}</div></div>
        <div class="gruppe"><div class="lab">Mitspieler</div>
          ${c.spieler.map((p, i) => `<div class="spielerzeile" style="grid-template-columns:30px minmax(120px,1fr) minmax(110px,.8fr) 44px">
            <div class="nr">${i + 1}</div><label>NAME<input data-wname="${i}" value="${esc(p.name)}" placeholder="Spieler ${i + 1}" maxlength="16" autocomplete="off" list="wm-profilnamen"></label>
            <label>SPITZNAME<input data-wspitz="${i}" value="${esc(p.spitzname)}" placeholder="optional" maxlength="20" autocomplete="off" style="text-transform:none;font-size:20px"></label>
            <button type="button" class="x" data-wweg="${i}" aria-label="Mitspieler entfernen">✕</button>
            ${songs && songs.length ? `<button type="button" class="wo-zeile${p.walkon ? '' : ' leer'}" data-wwalk="${i}">${woText(p)}</button>` : ''}
            ${!(p.name || '').trim() && freieProfile.length ? `<div class="sp-profile" style="grid-column:1/-1"><span class="lab">Gespeicherte Spieler</span><div class="chips">${freieProfile.slice(0, 12).map((n) => `<button type="button" class="chip" data-wprofil="${i}" data-n="${esc(n)}">${esc(n)}</button>`).join('')}</div></div>` : ''}</div>`).join('')}
          <datalist id="wm-profilnamen">${profilListe.map((p) => `<option value="${esc(p.name)}">`).join('')}</datalist>
          <button type="button" class="knopf" id="wm-plus" style="border-style:dashed">+ Freund hinzufügen</button>
          <div style="font-size:14px;color:var(--muted)">Weitere echte Spieler ersetzen die schwächsten Profis im Feld.</div></div>
      </div>
      <div class="card block" style="gap:10px">
        <div style="display:flex;justify-content:space-between"><div class="lab">Teilnehmerfeld · Setzliste</div><span style="font-size:13px;color:var(--muted)">${feld.length} Spieler</span></div>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:2px 10px">${feld.map((f, k) => `<div style="display:grid;grid-template-columns:28px minmax(0,1fr) 56px;align-items:center;gap:8px;min-height:34px;padding:0 10px;border-radius:6px;${f.mensch ? 'background:var(--tint);border:1px solid var(--accent)' : ''}">
          <span class="num" style="font-weight:700;font-size:18px;color:var(--muted)">${k + 1}</span><span style="min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:14px;display:flex;align-items:center;gap:6px">${f.land ? flagge(f.land, 21, 14) : ''}<b style="font-weight:600">${esc(f.name)}</b>${f.spitz ? ` <span style="color:var(--amber)">„${esc(f.spitz)}“</span>` : ''}</span>
          <span style="font-size:13px;color:var(--muted);text-align:right;display:flex;gap:6px;align-items:center;justify-content:flex-end">${f.mensch ? 'DU' : 'Ø ' + Math.round(f.avg) + ` <button type="button" class="tausch" data-tausch="${esc(f.name)}" aria-label="${esc(f.name)} tauschen">⇄</button>`}</span></div>`).join('')}</div>
        <div style="font-size:13px;color:var(--muted)">Mit ⇄ tauschst du einen Profi gegen einen anderen aus der Liste (auch Reservespieler wie Josh Rock oder Raymond van Barneveld).</div>
        <div style="font-size:12px;color:var(--dim)">Nur für private Nutzung. Stärken grob an Weltrangliste und TV-Averages angelehnt.</div>
      </div>
    </div></div>`;
  $app.querySelectorAll('[data-fmt]').forEach((el) => el.onclick = () => { c.format = el.dataset.fmt; wmSetupRendern(); });
  $app.querySelectorAll('[data-g="wmst"]').forEach((el) => el.onclick = () => { c.staerke = el.dataset.w; wmSetupRendern(); });
  $app.querySelectorAll('[data-g="wmaus"]').forEach((el) => el.onclick = () => { c.auslosung = el.dataset.w; wmSetupRendern(); });
  $app.querySelectorAll('[data-g="wmgr"]').forEach((el) => el.onclick = () => { c.groesse = +el.dataset.w; wmSetupRendern(); });
  $app.querySelectorAll('[data-tausch]').forEach((el) => el.onclick = () => profiWaehlen(c.profis.slice(0, G - c.spieler.length), 'Tauschen gegen …', (neu) => {
    const alt = el.dataset.tausch;
    c.profis = c.profis.filter((n) => n !== neu).map((n) => (n === alt ? neu : n));
    wmSetupRendern();
  }));
  $app.querySelectorAll('[data-niv]').forEach((el) => el.onclick = () => { c.niveau = Math.max(20, Math.min(100, c.niveau + +el.dataset.niv)); wmSetupRendern(); });
  $app.querySelectorAll('[data-wname]').forEach((el) => {
    el.oninput = () => { c.spieler[+el.dataset.wname].name = el.value; };
    el.onchange = () => { if (profilUebernehmen(c.spieler[+el.dataset.wname])) wmSetupRendern(); };
  });
  $app.querySelectorAll('[data-wprofil]').forEach((el) => el.onclick = () => { const p = c.spieler[+el.dataset.wprofil]; p.name = el.dataset.n; profilUebernehmen(p); wmSetupRendern(); });
  $app.querySelectorAll('[data-wspitz]').forEach((el) => el.oninput = () => { c.spieler[+el.dataset.wspitz].spitzname = el.value; });
  $app.querySelectorAll('[data-wweg]').forEach((el) => el.onclick = () => { if (c.spieler.length > 1) { c.spieler.splice(+el.dataset.wweg, 1); wmSetupRendern(); } });
  $app.querySelectorAll('[data-wwalk]').forEach((el) => el.onclick = () => pickerOeffnen(c.spieler[+el.dataset.wwalk], wmSetupRendern));
  document.getElementById('wm-plus').onclick = () => { if (c.spieler.length < 8) { c.spieler.push({ name: '', spitzname: '', land: 'GER', walkon: null }); wmSetupRendern(); } };
  document.getElementById('wm-zurueck').onclick = () => aktion('menue');
  document.getElementById('wm-start').onclick = () => {
    c.spieler.forEach((p, i) => { p.name = (p.name || '').trim() || 'Spieler ' + (i + 1); p.spitzname = (p.spitzname || '').trim(); });
    aktion('wm_neu', { config: Object.assign({}, c, { groesse: G }) });
  };
}

const nachname = (n) => { const t = String(n || '').split(' '); return t.length > 1 ? t.slice(1).join(' ') : t[0]; };
function wmBox(sp, idx, naechst, r) {
  if (!sp) return '<div class="wmb leer"></div>';
  const live = naechst && naechst.runde === r && naechst.index === idx;
  const zeile = (p, sc, gew) => !p ? '<div class="wz"><span style="color:var(--dim)">–</span></div>'
    : `<div class="wz${p.mensch ? ' du' : ''}${gew === false ? ' raus' : ''}"><span>${esc(nachname(p.name))}</span><b>${sc ?? ''}</b></div>`;
  const s = sp.stand;
  const ga = sp.sieger ? sp.sieger === (sp.a && sp.a.id) : null, gb = sp.sieger ? sp.sieger === (sp.b && sp.b.id) : null;
  return `<div class="wmb${live ? ' live' : ''}">${zeile(sp.a, s ? s[0] : null, ga)}<i></i>${zeile(sp.b, s ? s[1] : null, gb)}${live ? '<div class="wl">NÄCHSTES</div>' : ''}</div>`;
}
let letzteAuslosung = null;
function wmRendern() {
  const w = Z.wm;
  if (!w) { $app.innerHTML = ''; return; }
  const namenAlle = (w.rundennamen || ['Runde 1', 'Achtelfinale', 'Viertelfinale', 'Halbfinale', 'Finale']).map((x) => x.toUpperCase());
  const R = namenAlle.length;
  const anzahl = Array.from({ length: R }, (_, r) => 2 ** (R - 1 - r));
  const spalte = (r, von, bis, titel) => {
    const liste = (w.runden[r] || []);
    const boxen = [];
    for (let k = von; k < bis; k++) boxen.push(wmBox(liste[k], k, w.naechst, r));
    return `<div class="wms"><div class="wmt">${titel}</div><div class="wmc">${boxen.join('')}</div></div>`;
  };
  let links = '', rechts = '';
  const namen = namenAlle;
  for (let r = 0; r < R - 1; r++) { const h = anzahl[r] / 2; links += spalte(r, 0, h, namen[r]); rechts = spalte(r, h, anzahl[r], namen[r]) + rechts; }
  const finale = `<div class="wms" style="align-items:center;gap:14px">${POKAL(90, false)}<div class="wmt" style="color:var(--amber)">FINALE</div>${wmBox((w.runden[R - 1] || [])[0], 0, w.naechst, R - 1)}</div>`;
  const nx = w.naechst;
  const st = (l, a, b) => `<div style="display:grid;grid-template-columns:70px minmax(0,1fr) 70px;align-items:center;font-size:14px"><b class="num" style="font-size:24px">${a}</b><span style="text-align:center;color:var(--muted);font-size:12px;letter-spacing:2px">${l}</span><b class="num" style="font-size:24px;text-align:right">${b}</b></div>`;
  const unten = w.fertig
    ? `<div class="wmn"><div style="display:flex;align-items:center;gap:18px">${POKAL(64, true)}<div><div class="lab" style="color:var(--amber)">Weltmeister</div><div class="num" style="font-weight:800;font-size:46px;text-transform:uppercase;line-height:1">${esc(w.champion.name)}</div></div></div>
       <div style="display:flex;gap:10px"><button type="button" class="knopf" id="wm-neu2">Neue WM</button><button type="button" class="knopf" id="wm-raus">Zum Hauptmenü</button></div></div>`
    : nx ? `<div class="wmn"><div style="display:flex;flex-direction:column;gap:4px;min-width:0"><div class="lab" style="color:var(--amber)">${esc(nx.rundenname)} · ${esc(nx.format)} · 501 Double Out</div>
        <div style="display:flex;align-items:baseline;gap:18px" class="num"><span style="font-weight:800;font-size:46px;text-transform:uppercase;color:${nx.a.mensch ? 'var(--accent)' : 'var(--text)'}">${esc(nx.a.name)}</span><span style="color:var(--dim);font-size:28px;font-weight:800">VS</span><span style="font-weight:800;font-size:46px;text-transform:uppercase;color:${nx.b.mensch ? 'var(--accent)' : 'var(--text)'}">${esc(nx.b.name)}</span></div></div>
        ${(nx.a.mensch ? nx.b : nx.a).profil ? `<button type="button" class="knopf klein" id="wm-profil">Spielstil ansehen</button>` : ''}<div style="width:300px;display:flex;flex-direction:column;gap:2px">${st('TURNIER-Ø', nx.a_stats.avg.toFixed(1), nx.b_stats.avg.toFixed(1))}${st('180ER', nx.a_stats.n180, nx.b_stats.n180)}${st('SIEGE', nx.a_stats.siege, nx.b_stats.siege)}</div>
        <button type="button" class="knopf haupt" id="wm-los" style="font-size:24px">Walk-on & Match starten</button></div>` : '';
  const neueAuslosung = w.auslosung_id && w.auslosung_id !== letzteAuslosung;
  letzteAuslosung = w.auslosung_id;
  $app.innerHTML = `<div class="buehne-rahmen"><div class="sb" style="gap:14px">
    <div class="sb-kopf">${turnierMarke('Darts-WM · Turnierbaum') || `<div style="display:flex;align-items:center;gap:12px">${LOGO}<div class="num" style="font-weight:800;font-size:24px;letter-spacing:4px">DART SCORER</div><div style="width:1px;height:24px;background:var(--line)"></div><div class="num" style="font-weight:700;font-size:24px;letter-spacing:3px;color:var(--amber)">DARTS-WM</div></div>`}<div></div>
      <div style="display:flex;justify-content:flex-end;gap:10px"><div class="pill" style="font-size:14px">${{ kurz: 'Kurz', mittel: 'Mittel', original: 'Original' }[w.format]} · ${w.staerke === 'original' ? 'Original-Stärke' : 'Angepasst'}</div><div class="pill stark" style="font-size:14px">${w.fertig ? 'Beendet' : esc(w.rundenname)}</div>
      ${w.neu_auslosen ? '<button type="button" class="knopf klein" id="wm-los2">🎲 Neu auslosen</button>' : ''}<button type="button" class="knopf klein" id="wm-menue">Menü</button></div></div>
    <div class="wmbaum${R === 6 ? ' g64' : ''}${neueAuslosung && gezeigt === 'wm' ? ' auslosung' : ''}">${links}${finale}${rechts}</div>
    ${unten}
  </div></div>`;
  skalieren();
  const b = (id, f) => { const el = document.getElementById(id); if (el) el.onclick = f; };
  b('wm-los', () => aktion('wm_spielen'));
  b('wm-los2', () => aktion('wm_auslosen'));
  b('wm-profil', () => { const g = nx.a.mensch ? nx.b : nx.a; profilZeigen(g); });
  $app.querySelectorAll('.wmbaum .wmb').forEach((el, k) => el.style.setProperty('--i', k));
  b('wm-neu2', () => aktion('wm_setup'));
  b('wm-raus', () => aktion('menue'));
  b('wm-menue', () => {
    $modal.innerHTML = `<div class="card box"><div class="lab">Darts-WM</div>
      <button type="button" class="knopf" id="m1">Zum Hauptmenü (WM bleibt gespeichert)</button>
      <button type="button" class="knopf" id="m2">Neue WM anlegen (diese bleibt gespeichert)</button>
      <button type="button" class="knopf" id="m5">Alle WM-Spielstände</button>
      <button type="button" class="knopf" id="m3" style="color:#FF8A80">Diese WM löschen</button>
      <button type="button" class="knopf klein" id="m4">Abbrechen</button></div>`;
    $modal.hidden = false;
    document.getElementById('m1').onclick = () => { $modal.hidden = true; aktion('menue'); };
    document.getElementById('m2').onclick = () => { $modal.hidden = true; aktion('wm_setup'); };
    document.getElementById('m3').onclick = () => { if (confirm('WM wirklich löschen? Der Spielstand geht verloren.')) { $modal.hidden = true; aktion('wm_loeschen'); } };
    document.getElementById('m4').onclick = () => { $modal.hidden = true; };
    document.getElementById('m5').onclick = () => { $modal.hidden = true; aktion('spielstaende', { art: 'wm' }); };
  });
}
function wmRemoteRendern() {
  const w = Z.wm;
  if (!w) { $app.innerHTML = ''; return; }
  const nx = w.naechst;
  $app.innerHTML = `<div class="remote" style="justify-content:center;gap:16px">
    <div class="lab" style="color:var(--amber)">Darts-WM · ${w.fertig ? 'Beendet' : esc(w.rundenname)}</div>
    ${w.fertig ? `<div class="titel" style="font-size:48px">${esc(w.champion.name)}</div><div style="color:var(--muted)">ist Weltmeister!</div>`
      : nx ? `<div style="font-size:14px;color:var(--muted)">${esc(nx.format)}</div><div class="titel" style="font-size:40px">${esc(nx.a.name)}</div><div class="num" style="color:var(--dim);font-size:24px;font-weight:800">VS</div><div class="titel" style="font-size:40px">${esc(nx.b.name)}</div>
        <button type="button" class="knopf haupt" id="wm-los" style="font-size:22px">Walk-on & Match starten</button>` : ''}
  </div>`;
  const el = document.getElementById('wm-los'); if (el) el.onclick = () => aktion('wm_spielen');
}


// ============================================================ Hauptmenü
const ICON = {
  spiel: '<svg aria-hidden="true" width="34" height="34" viewBox="0 0 34 34"><circle cx="17" cy="17" r="14" fill="none" stroke="#3DFF8A" stroke-width="2.5"/><circle cx="17" cy="17" r="8" fill="none" stroke="#3DFF8A" stroke-width="2.5"/><circle cx="17" cy="17" r="2.5" fill="#3DFF8A"/></svg>',
  cpu: '<svg aria-hidden="true" width="34" height="34" viewBox="0 0 34 34"><rect x="8" y="8" width="18" height="18" rx="3" fill="none" stroke="#3DFF8A" stroke-width="2.5"/><path d="M13 3 V8 M21 3 V8 M13 26 V31 M21 26 V31 M3 13 H8 M3 21 H8 M26 13 H31 M26 21 H31" stroke="#3DFF8A" stroke-width="2.5" stroke-linecap="round"/></svg>',
  wm: '<svg aria-hidden="true" width="34" height="34" viewBox="0 0 150 150"><path d="M45 20 H105 V55 C105 78 92 92 75 92 C58 92 45 78 45 55 Z" fill="none" stroke="#3DFF8A" stroke-width="9" stroke-linejoin="round"/><path d="M75 92 V112 M55 128 H95" fill="none" stroke="#3DFF8A" stroke-width="9" stroke-linecap="round"/></svg>',
  profil: '<svg aria-hidden="true" width="34" height="34" viewBox="0 0 34 34"><circle cx="17" cy="12" r="6" fill="none" stroke="#3DFF8A" stroke-width="2.5"/><path d="M6 29 C6 22 11 19 17 19 C23 19 28 22 28 29" fill="none" stroke="#3DFF8A" stroke-width="2.5" stroke-linecap="round"/></svg>',
  stats: '<svg aria-hidden="true" width="34" height="34" viewBox="0 0 34 34"><path d="M7 28 V18 M14 28 V10 M21 28 V15 M28 28 V6" stroke="#3DFF8A" stroke-width="3" stroke-linecap="round"/></svg>',
  train: '<svg aria-hidden="true" width="34" height="34" viewBox="0 0 34 34"><path d="M5 27 L13 17 L19 22 L29 8" fill="none" stroke="#3DFF8A" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M22 8 H29 V15" fill="none" stroke="#3DFF8A" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  online: '<svg aria-hidden="true" width="34" height="34" viewBox="0 0 34 34"><circle cx="17" cy="17" r="13" fill="none" stroke="#3DFF8A" stroke-width="2.5"/><path d="M4 17 H30 M17 4 C11 9 11 25 17 30 M17 4 C23 9 23 25 17 30" fill="none" stroke="#3DFF8A" stroke-width="2.5"/></svg>',
  kar: '<svg aria-hidden="true" width="34" height="34" viewBox="0 0 34 34"><path d="M17 4 L20.5 12.5 L29.5 13.2 L22.6 19 L24.8 28 L17 23.2 L9.2 28 L11.4 19 L4.5 13.2 L13.5 12.5 Z" fill="none" stroke="#3DFF8A" stroke-width="2.5" stroke-linejoin="round"/></svg>',
  einst: '<svg aria-hidden="true" width="34" height="34" viewBox="0 0 34 34"><circle cx="17" cy="17" r="5" fill="none" stroke="#3DFF8A" stroke-width="2.5"/><path d="M17 3 V8 M17 26 V31 M3 17 H8 M26 17 H31 M7 7 L10.5 10.5 M23.5 23.5 L27 27 M27 7 L23.5 10.5 M10.5 23.5 L7 27" stroke="#3DFF8A" stroke-width="2.5" stroke-linecap="round"/></svg>',
};
const MK_BILD = {setup: '<svg viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><circle cx="60" cy="60" r="50"/><circle cx="60" cy="60" r="34"/><circle cx="60" cy="60" r="18"/><circle cx="60" cy="60" r="5" fill="currentColor"/><path d="M60 10 V110 M10 60 H110 M25 25 L95 95 M95 25 L25 95"/><path d="M78 42 L112 8 M104 6 L112 8 L114 16" stroke-width="4"/></svg>',wm: '<svg viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M36 14 H84 V44 C84 64 72 76 60 76 C48 76 36 64 36 44 Z"/><path d="M36 22 H18 C18 42 26 50 38 52 M84 22 H102 C102 42 94 50 82 52"/><path d="M60 76 V92 M42 108 H78 L74 92 H46 Z"/><path d="M52 34 L60 28 L68 34 L65 44 H55 Z" fill="currentColor" fill-opacity=".35"/></svg>',liga: '<svg viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><rect x="12" y="16" width="96" height="88" rx="8"/><path d="M12 38 H108 M12 60 H108 M12 82 H108 M34 16 V104"/><path d="M20 27 h6 M20 49 h6 M20 71 h6 M20 93 h6" stroke-width="4"/><path d="M46 27 H90 M46 49 H82 M46 71 H76 M46 93 H70"/><path d="M98 52 L98 34 M92 40 L98 34 L104 40" stroke-width="4"/></svg>',pairs: '<svg viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><circle cx="60" cy="60" r="46"/><path d="M14 60 H106 M60 14 C40 34 40 86 60 106 M60 14 C80 34 80 86 60 106 M22 36 H98 M22 84 H98"/><path d="M20 104 L52 72 M100 104 L68 72" stroke-width="5"/><path d="M14 110 L20 104 M106 110 L100 104" stroke-width="7"/></svg>',profil: '<svg viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M12 104 H108 M12 104 V14"/><path d="M22 84 L44 62 L60 72 L82 40 L102 28"/><circle cx="44" cy="62" r="5" fill="currentColor"/><circle cx="60" cy="72" r="5" fill="currentColor"/><circle cx="82" cy="40" r="5" fill="currentColor"/><circle cx="102" cy="28" r="6" fill="currentColor"/><path d="M30 104 V92 M50 104 V84 M70 104 V88 M90 104 V74" stroke-width="6" stroke-opacity=".45"/></svg>',online: '<svg viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><circle cx="60" cy="60" r="40"/><path d="M20 60 H100 M60 20 C44 38 44 82 60 100 M60 20 C76 38 76 82 60 100"/><circle cx="14" cy="26" r="10"/><circle cx="14" cy="26" r="4" fill="currentColor"/><circle cx="106" cy="94" r="10"/><circle cx="106" cy="94" r="4" fill="currentColor"/><path d="M24 22 C60 -6 104 30 104 84" stroke-dasharray="4 7"/></svg>',kar: '<svg viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M10 106 H38 V82 H62 V58 H86 V34 H110"/><path d="M10 106 V114 M110 34 V114"/><path d="M98 6 L102 16 L112 17 L104 23 L107 33 L98 27 L89 33 L92 23 L84 17 L94 16 Z" fill="currentColor" fill-opacity=".35"/><path d="M22 96 C30 70 50 60 66 46" stroke-dasharray="3 6"/></svg>',train: '<svg viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><circle cx="54" cy="66" r="44"/><circle cx="54" cy="66" r="28"/><circle cx="54" cy="66" r="12"/><circle cx="96" cy="26" r="18"/><path d="M96 16 V26 L103 31 M90 5 H102"/><path d="M54 66 L80 40" stroke-width="4"/></svg>',einst: '<svg viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><circle cx="60" cy="60" r="16"/><path d="M60 10 L68 10 L71 24 L82 29 L94 21 L100 27 L92 39 L97 50 L110 53 V67 L97 70 L92 81 L100 93 L94 99 L82 91 L71 96 L68 110 H52 L49 96 L38 91 L26 99 L20 93 L28 81 L23 70 L10 67 V53 L23 50 L28 39 L20 27 L26 21 L38 29 L49 24 L52 10 Z"/></svg>'};
function menueRendern() {
  if (songs === null) songsLaden();
  const w = Z.wm, nx = w && w.naechst;
  const kachel = (id, art, titel, text) => `<button type="button" class="mk mk2 mk-${art}" id="${id}">
    <span class="mk-wz" aria-hidden="true">${MK_BILD[art]}</span><span class="mk-chip" aria-hidden="true">${MK_BILD[art]}</span>
    <span class="num mk-t">${titel}</span><span class="mk-x">${text}</span><span class="mk-pf" aria-hidden="true">→</span></button>`;
  let wmHero;
  if (w && !w.fertig && nx) {
    const gegner = nx.a.mensch ? nx.b : nx.a;
    wmHero = `<button type="button" class="hero wm" id="m-wm">${POKAL(110, true)}
      <span style="display:flex;flex-direction:column;gap:8px;flex:1;min-width:0;text-align:left">
        <span class="lab" style="color:var(--amber)">Darts-WM · ${esc(nx.rundenname)}</span>
        <span class="num hero-t">${esc(nx.a.name)} <span style="color:var(--dim);font-size:.6em">vs</span> ${esc(nx.b.name)}</span>
        <span style="font-size:15px;color:#D9C9A6">${gegner.spitzname ? '„' + esc(gegner.spitzname) + '“ · ' : ''}${esc(nx.format)} · ${w.gespielt} von 31 Spielen gespielt</span></span>
      <span class="hero-k" style="background:var(--amber);color:#1A1206">Weiterspielen →</span></button>`;
  } else if (w && w.fertig) {
    wmHero = `<button type="button" class="hero wm" id="m-wm">${POKAL(110, true)}
      <span style="display:flex;flex-direction:column;gap:8px;flex:1;text-align:left"><span class="lab" style="color:var(--amber)">Darts-WM beendet</span>
        <span class="num hero-t">Weltmeister: ${esc(w.champion.name)}</span><span style="font-size:15px;color:#D9C9A6">Turnierbaum ansehen oder neue WM starten</span></span>
      <span class="hero-k" style="background:var(--amber);color:#1A1206">Zur WM →</span></button>`;
  } else {
    wmHero = `<button type="button" class="hero wm" id="m-wm">${POKAL(110, false)}
      <span style="display:flex;flex-direction:column;gap:8px;flex:1;text-align:left"><span class="lab" style="color:var(--amber)">Darts-WM</span>
        <span class="num hero-t">32 Spieler · ein Weltmeister</span><span style="font-size:15px;color:#D9C9A6">Gegen Littler, Anderson, Schindler & Co. – mit Walk-ons, MC und Caller</span></span>
      <span class="hero-k" style="background:var(--amber);color:#1A1206">Neue WM starten →</span></button>`;
  }
  const c = Z.config;
  const schnellText = c ? esc(c.spieler.map((p) => p.name).join(' vs ')) + ' · ' + (c.fmt === 'best' ? 'Best of ' : 'First to ') + c.anzahl + (c.einheit === 'sets' ? ' Sets' : ' Legs') : 'Noch kein Spiel – richte zuerst eins ein';
  const punkt = (ok, t) => `<span style="display:inline-flex;align-items:center;gap:8px"><span style="width:8px;height:8px;border-radius:50%;background:${ok ? 'var(--accent)' : 'var(--amber)'}"></span>${t}</span>`;
  const kamOk = /kalibriert/i.test(Z.kamera || '');
  $app.innerHTML = `<div class="seite" style="padding-bottom:90px">
    <div style="display:flex;align-items:center;justify-content:space-between;min-height:48px">
      <div style="display:flex;align-items:center;gap:14px">${LOGO}<div class="num" style="font-weight:800;font-size:30px;letter-spacing:5px">DART SCORER</div></div>
      <div style="display:flex;gap:10px">${TVMODUS ? '' : '<button type="button" class="knopf klein" id="m-tv" style="border-radius:999px">📺 TV-Fenster öffnen</button>'}<button type="button" class="knopf klein" id="m-handy" style="border-radius:999px">📱 Handy verbinden${Z.handys ? ` · ${Z.handys}` : ''}</button>
      <button type="button" aria-label="Einstellungen" id="m-einst2" style="width:48px;height:48px;border-radius:50%;border:1px solid var(--line);background:var(--panel);display:flex;align-items:center;justify-content:center">${ICON.einst.replace('width="34" height="34"', 'width="22" height="22"')}</button></div></div>
    ${Z.gespeichert ? `<button type="button" class="hero fort" id="m-fort"><svg aria-hidden="true" width="54" height="54" viewBox="0 0 54 54"><circle cx="27" cy="27" r="25" fill="none" stroke="#3DFF8A" stroke-width="3"/><path d="M22 17 L37 27 L22 37 Z" fill="#3DFF8A"/></svg>
      <span style="display:flex;flex-direction:column;gap:6px;flex:1;text-align:left"><span class="lab" style="color:var(--accent)">Spiel fortsetzen</span><span class="num hero-t" style="font-size:40px">${esc(Z.gespeichert.namen.join(' vs '))} · ${esc(Z.gespeichert.stand)}</span><span style="font-size:14px;color:var(--muted)">${esc(Z.gespeichert.format)} · gespeichert ${esc(Z.gespeichert.zeit)}</span></span>
      <span class="hero-k" style="background:var(--accent);color:var(--ink)">Weiter →</span></button>` : ''}
    ${rickyHero()}
    <div class="hero-reihe">${wmHero}
      <button type="button" class="hero schnell" id="m-schnell"><span class="lab" style="color:var(--ink)">Schnelles Spiel</span><span class="num hero-t" style="font-size:56px">${c ? c.start + ' starten' : 'Spiel einrichten'}</span><span style="font-size:15px">${schnellText}</span></button></div>
    <div class="mk-raster">
      ${kachel('m-setup', 'setup', 'Spiel einrichten', 'X01, Cricket, Shanghai, Killer und mehr – Spieler, Format, Walk-ons.')}
      ${kachel('m-wm2', 'wm', 'Darts-WM', w ? 'Turnierbaum, nächstes Match, neue WM anlegen.' : '64 Spieler mit echten Profis, Turnierbaum und Siegerehrung.')}
      ${kachel('m-liga', 'liga', 'Liga', Z.liga ? esc(Z.liga.name) + (Z.liga.phase === 'fertig' ? ' · beendet' : Z.liga.naechst ? ' · ' + esc(Z.liga.naechst.titel) : '') : 'Saison mit Tabelle, Spieltagen und Playoffs.')}
      ${kachel('m-pairs', 'pairs', 'Pairs-WM', Z.pairs ? (Z.pairs.fertig ? 'Beendet · Weltmeister ' + esc((Z.pairs.champion || {}).name || '') : Z.pairs.naechst ? esc(Z.pairs.naechst.rundenname + ' · ' + Z.pairs.naechst.art) : 'Läuft') : 'World Cup of Darts: 16 Nationen, Doppel und Einzel.')}
      ${kachel('m-profil', 'profil', 'Spieler &amp; Statistik', 'Profile, Average-Verlauf, Rekorde, Erfolge und Vergleich.')}
      ${kachel('m-online', 'online', 'Online-Duell', Z.online ? 'Duell DART-' + esc(Z.online.code) + ' · ' + (Z.online.gegner ? 'mit ' + esc(Z.online.gegner.name) : 'wartet') : 'Gegeneinander übers Internet – jeder an seinem eigenen Board.')}
      ${kachel('m-kar', 'kar', 'Karriere', Z.karriere ? `Saison ${Z.karriere.saison} · ${Z.karriere.karte ? 'Platz ' + Z.karriere.rang + ' der Weltrangliste' : Z.karriere.phase === 'qschool' ? 'Q-School' : 'Challenge Tour'}` : 'Von ganz unten auf die Tour: Turniere, Preisgeld, Order of Merit.')}
      ${kachel('m-train', 'train', 'Training', "Bob's 27, 121, Around the Clock – auch allein.")}
      ${rickyKachel()}
      ${kachel('m-einst', 'einst', 'Einstellungen', 'Kameras, Ansagen, Walk-on-Playlist.')}
    </div>
    <div class="statusleiste">${punkt(kamOk, esc(Z.kamera || ''))}${punkt(Z.status && Z.status.caller, Z.status && Z.status.caller ? 'Caller bereit' : 'Caller-Paket fehlt')}${punkt(Z.status && Z.status.mc, Z.status && Z.status.mc ? 'MC bereit' : 'MC fehlt')}${punkt(songs && songs.length, songs ? (songs.length ? musikName() + ': ' + songs.length + ' Walk-ons' : 'Keine Walk-on-Playlist') : musikName() + ' …')}${punkt(true, 'Handy: ' + esc((Z.remote_url || '').replace('http://', '')))}</div>
  </div>`;
  const b = (id, f) => { const el = document.getElementById(id); if (el) el.onclick = f; };
  b('m-wm', () => aktion('wm_oeffnen'));
  b('m-ricky', () => aktion('ricky_oeffnen'));
  b('m-ricky2', () => aktion('ricky_oeffnen'));
  b('m-wm2', () => aktion('wm_oeffnen'));
  b('m-pairs', () => aktion('pairs_oeffnen'));
  b('m-schnell', () => aktion(c ? 'revanche' : 'setup_oeffnen'));
  b('m-setup', () => aktion('setup_oeffnen'));
  b('m-cpu', () => { setupVorlage = 'cpu'; gezeigt = null; aktion('setup_oeffnen'); });
  b('m-train', () => { setupVorlage = 'training'; gezeigt = null; aktion('setup_oeffnen'); });
  const einst = async () => {
    let mu = null;
    try { mu = await (await fetch('/api/musik', { cache: 'no-store' })).json(); } catch (e) { mu = null; }
    const sp = mu ? mu.spotify : {};
    const musikBox = !mu ? '' : `<div class="mu-box">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap"><span style="font-weight:600">Musik für Walk-ons</span>
          <div class="chips"><button type="button" class="chip${mu.quelle === 'apple' ? ' an' : ''}" data-mq="apple" ${mu.mac ? '' : 'disabled'}>Apple Music</button><button type="button" class="chip${mu.quelle === 'spotify' ? ' an' : ''}" data-mq="spotify">Spotify</button></div></div>
        ${mu.quelle === 'spotify' ? `
        <div style="font-size:13px;color:var(--muted)">${mu.mac ? '' : 'Apple Music geht nur auf dem Mac. '}Die Musik läuft über die Spotify-App auf diesem Rechner (Spotify Premium nötig).</div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding-top:10px;border-top:1px solid var(--line);flex-wrap:wrap">
          <div style="display:flex;align-items:center;gap:10px"><span style="width:10px;height:10px;border-radius:50%;background:${sp.verbunden ? 'var(--accent)' : 'var(--amber)'}"></span><span style="font-weight:600">${esc(sp.text || '')}</span></div>
          ${sp.verbunden ? '<div style="display:flex;gap:8px"><button type="button" class="knopf klein" id="mu-fuellen">Profi-Songs ergänzen</button><a class="knopf klein" href="/spotify/login">Neu verbinden</a></div>' : ''}</div>
        ${sp.verbunden ? `<div style="font-size:14px;color:var(--muted)">${songs && songs.length ? `Playlist „Walk-ons“: ${songs.length} ${songs.length === 1 ? 'Song' : 'Songs'} gefunden` : 'Die Playlist „Walk-ons“ wird beim Verbinden automatisch mit allen Profi-Songs angelegt.'}</div>` : `
        <label style="display:flex;flex-direction:column;gap:6px;font-size:12px;letter-spacing:2px;color:var(--muted)">CLIENT-ID DEINER SPOTIFY-APP
          <div style="display:flex;gap:8px"><input id="mu-cid" class="mu-feld" autocomplete="off" placeholder="z. B. 3f9c…e21a"><button type="button" class="knopf klein" id="mu-cid-ok">Speichern</button></div></label>
        <a class="mu-verbinden${sp.eingerichtet ? '' : ' aus'}" href="/spotify/login" id="mu-login">Mit Spotify verbinden</a>
        <details ${sp.eingerichtet ? '' : 'open'} style="font-size:14px;color:var(--muted);line-height:1.55"><summary style="color:#C9D3CE;cursor:pointer">So richtest du das einmalig ein</summary>
          <ol style="margin:8px 0 0;padding-left:20px">
            <li>Auf developer.spotify.com/dashboard mit dem Spotify-Konto anmelden und „Create app“ wählen.</li>
            <li>Als Redirect-URI genau <b style="color:var(--text)">${esc(mu.redirect)}</b> eintragen, „Web API“ anhaken, speichern.</li>
            <li>Die Client-ID oben einfügen und „Mit Spotify verbinden“ klicken – am Laptop selbst, nicht am Handy.</li>
            <li>Die Playlist „Walk-ons“ legt die App danach selbst an und füllt sie mit allen Profi-Songs.</li>
          </ol></details>`}` : ''}
      </div>`;
    modalSetzen(`<div class="card box"><div class="lab">Einstellungen</div>
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px"><span>Caller, MC & Effekt-Sounds</span><div class="chips"><button type="button" class="chip${Z.ansagen ? ' an' : ''}" id="e-an">An</button><button type="button" class="chip${Z.ansagen ? '' : ' an'}" id="e-aus">Aus</button></div></div>
      ${musikBox}
      ${REMOTE ? '' : (() => { const L = Z.licht || {}; return `<div style="display:flex;flex-direction:column;gap:8px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px"><span>LED-Licht an der Wand <span style="color:var(--muted);font-size:14px">(WLED${L.an ? ' · ' + esc(L.status || '') : ''})</span></span><div class="chips"><button type="button" class="chip${L.an ? ' an' : ''}" id="li-an">An</button><button type="button" class="chip${L.an ? '' : ' an'}" id="li-aus">Aus</button></div></div>
        ${L.an ? `<div style="display:flex;gap:8px;align-items:center"><input id="li-ip" class="mu-feld" autocomplete="off" placeholder="IP des Controllers, z. B. 192.168.2.189" value="${esc(L.ip || '')}" style="flex:1"><button type="button" class="knopf klein" id="li-ok">Speichern</button><button type="button" class="knopf klein" id="li-test">Testen</button></div>
        <label style="display:flex;align-items:center;gap:10px;font-size:14px;color:var(--muted)">Helligkeit <input type="range" id="li-hell" min="20" max="255" value="${L.hell || 160}" style="flex:1"></label>` : ''}</div>`; })()}
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px"><span>Kamera <span style="color:var(--muted);font-size:14px">(${esc(Z.kamera || '')})</span></span><button type="button" class="knopf klein" id="e-kal">Kameras kalibrieren</button></div>
      <label style="display:flex;align-items:center;gap:10px;font-size:15px"><input type="checkbox" id="e-replay" ${(Z.einstellungen || {}).replay !== false ? 'checked' : ''}> Siegdart-Replay auf dem TV <span style="color:var(--muted);font-size:14px">(Kamerabilder vom Checkout-Dart nach jedem Leg)</span></label>
      ${REMOTE ? '' : `<label style="display:flex;align-items:center;gap:10px;font-size:15px"><input type="checkbox" id="e-ki" ${(Z.einstellungen || {}).ki_daten ? 'checked' : ''}> KI-Trainingsdaten sammeln <span style="color:var(--muted);font-size:14px">(${Z.ki ? Z.ki.anzahl + ' Darts · ' + (Z.ki.mb >= 1000 ? (Z.ki.mb / 1000).toFixed(1) + ' GB' : Z.ki.mb + ' MB') : 'bleibt auf diesem Rechner'})</span></label>`}
      <div style="display:flex;flex-direction:column;gap:8px"><span>Farbthema für normale Spiele</span><div class="chips">${Object.entries(THEMEN).map(([k, n]) => `<button type="button" class="chip${(Z.einstellungen || {}).thema === k ? ' an' : ''}" data-thema="${k}">${n}</button>`).join('')}</div>
        <label style="display:flex;align-items:center;gap:10px;font-size:14px;color:var(--muted)"><input type="checkbox" id="e-auto" ${(Z.einstellungen || {}).auto_thema !== false ? 'checked' : ''}> WM in Gold und Liga in Lila (automatisch je Wettbewerb)</label></div>
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px"><span>Walk-ons <span style="color:var(--muted);font-size:14px">(eigene Spieler und Profis anhören und einstellen)</span></span><button type="button" class="knopf klein" id="e-profi">Öffnen</button></div>
      <div style="font-size:14px;color:var(--muted);line-height:1.5">Walk-on-Songs kommen aus der Playlist „Walk-ons“ in ${musikName()}. Neue Songs dort hinzufügen, sie erscheinen dann automatisch.</div>
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px"><span>Sicherung <span style="color:var(--muted);font-size:14px">(Profile, Statistiken, WM, Karriere … – automatisch nach jedem Match)</span></span><button type="button" class="knopf klein" id="e-sich">Öffnen</button></div>
      ${REMOTE ? '' : '<div style="display:flex;justify-content:space-between;align-items:center;gap:12px"><span>Tutorial <span style="color:var(--muted);font-size:14px">(John zeigt dir in einer Minute, wo alles ist)</span></span><button type="button" class="knopf klein" id="e-tut">Starten</button></div>'}
      <button type="button" class="knopf klein" id="e-zu">Schließen</button></div>`);
    $modal.hidden = false;
    document.getElementById('e-sich').onclick = sicherungDialog;
    const et = document.getElementById('e-tut'); if (et) et.onclick = () => { $modal.hidden = true; tutorialStart(); };
    document.getElementById('e-an').onclick = () => { aktion('ansagen', { an: true }); $modal.hidden = true; };
    document.getElementById('e-aus').onclick = () => { aktion('ansagen', { an: false }); $modal.hidden = true; };
    document.getElementById('e-kal').onclick = () => { aktion('kalibrieren'); $modal.hidden = true; };
    document.getElementById('e-zu').onclick = () => { $modal.hidden = true; };
    document.getElementById('e-profi').onclick = walkonListe;
    $modal.querySelectorAll('[data-thema]').forEach((el) => el.onclick = () => { Z.einstellungen = Object.assign({}, Z.einstellungen, { thema: el.dataset.thema }); themaAnwenden(); aktion('einstellung', { schluessel: 'thema', wert: el.dataset.thema }); $modal.querySelectorAll('[data-thema]').forEach((x) => x.classList.toggle('an', x === el)); });
    document.getElementById('e-auto').onchange = (ev) => aktion('einstellung', { schluessel: 'auto_thema', wert: ev.target.checked });
    document.getElementById('e-replay').onchange = (ev) => aktion('einstellung', { schluessel: 'replay', wert: ev.target.checked });
    const eKi = document.getElementById('e-ki');
    if (eKi) eKi.onchange = (ev) => aktion('einstellung', { schluessel: 'ki_daten', wert: ev.target.checked });
    const liAn = document.getElementById('li-an');
    if (liAn) {
      liAn.onclick = async () => { await aktion('licht', { an: true, ip: (Z.licht || {}).ip || '192.168.2.189' }); setTimeout(einst, 250); };
      document.getElementById('li-aus').onclick = async () => { await aktion('licht', { an: false }); setTimeout(einst, 250); };
      const ok = document.getElementById('li-ok');
      if (ok) {
        ok.onclick = async () => { await aktion('licht', { ip: document.getElementById('li-ip').value.trim() }); setTimeout(einst, 250); };
        document.getElementById('li-test').onclick = async () => { await aktion('licht', { ip: document.getElementById('li-ip').value.trim() }); aktion('licht_test'); setTimeout(einst, 3000); };
        document.getElementById('li-hell').onchange = (ev) => aktion('licht', { hell: +ev.target.value });
      }
    }
    $modal.querySelectorAll('[data-mq]').forEach((el) => el.onclick = async () => {
      await aktion('einstellung', { schluessel: 'musik_quelle', wert: el.dataset.mq });
      songs = null; songsLaden(); setTimeout(einst, 300);
    });
    const cid = document.getElementById('mu-cid-ok');
    if (cid) cid.onclick = async () => { await aktion('spotify_client_id', { wert: document.getElementById('mu-cid').value.trim() }); setTimeout(einst, 200); };
    const fu = document.getElementById('mu-fuellen');
    if (fu) fu.onclick = () => { aktion('spotify_auffuellen'); fu.textContent = 'Wird ergänzt …'; fu.disabled = true; setTimeout(() => { songs = null; songsLaden(); }, 15000); };
  };
  b('m-einst', einst); b('m-einst2', einst);
  b('m-handy', handyDialog);
  b('m-tv', tvFensterOeffnen);
  b('m-fort', () => aktion('fortsetzen'));
  b('m-liga', () => aktion('liga_oeffnen'));
  b('m-profil', () => aktion('profile_oeffnen'));
  b('m-stat', () => aktion('statistik_oeffnen'));
  b('m-kar', () => aktion('karriere_oeffnen'));
  b('m-online', () => aktion('online_oeffnen'));
}
function handyDialog() {
  const url = Z.remote_url || '';
  $modal.innerHTML = `<div class="card box" style="width:min(760px,94vw);display:grid;grid-template-columns:auto minmax(0,1fr);gap:32px;align-items:center;padding:34px">
    <div style="padding:14px;background:#fff;border-radius:12px"><div id="qr" style="width:260px;height:260px"></div></div>
    <div style="display:flex;flex-direction:column;gap:14px"><div class="lab" style="color:var(--accent)">Handy verbinden</div>
      <div class="titel" style="font-size:40px">Kamera-App öffnen &amp; scannen</div>
      <div style="font-size:15px;color:#C9D3CE;line-height:1.6">Das Handy muss im selben WLAN sein. Danach steuerst du alles vom Handy: Würfe korrigieren, Spiele starten, Walk-ons überspringen.</div>
      <div style="padding:12px 14px;background:var(--bg);border:1px solid var(--line);border-radius:8px;font-size:15px;color:var(--muted)">oder eintippen: <b style="color:var(--text)">${esc(url.replace('http://', ''))}</b></div>
      <div style="font-size:14px;color:${Z.handys ? 'var(--accent)' : 'var(--muted)'}">${Z.handys ? '● ' + Z.handys + ' Handy verbunden' : 'Noch kein Handy verbunden'}</div>
      <button type="button" class="knopf klein" id="qr-zu">Schließen</button></div></div>`;
  $modal.hidden = false;
  try { new QRCode(document.getElementById('qr'), { text: url, width: 260, height: 260, colorDark: '#0A0F0D', colorLight: '#ffffff' }); }
  catch (e) { document.getElementById('qr').innerHTML = '<div style="color:#333;font-size:14px;padding:20px">QR-Code braucht eine Internetverbindung. Adresse rechts eintippen.</div>'; }
  document.getElementById('qr-zu').onclick = () => { $modal.hidden = true; };
}

// ============================================================ Liga
const LILA = '#B98CFF';
let ligaCfg = null, letzteLigaAuslosung = null;
function ligaSetupStart() {
  wmProfisLaden();
  if (songs === null) songsLaden();
  ligaCfg = { name: 'Darts-Liga 2026/27', plan: 'hinrueck', format: 'ft6', playoffs: true, staerke: 'angepasst', niveau: 60,
    spieler: [{ name: '', spitzname: '', land: 'GER', walkon: null }], profis: wmProfis ? wmProfis.slice(0, 6).map((p) => p.name) : null };
}
function ligaSetupRendern() {
  const c = ligaCfg;
  const karte = (w, t, sub) => `<button type="button" data-plan="${w}" class="liga-karte${c.plan === w ? ' an' : ''}"><span class="num" style="font-weight:800;font-size:26px;text-transform:uppercase">${t}</span><span style="font-size:13px;color:var(--muted)">${sub}</span></button>`;
  const anzahl = c.spieler.length + (c.profis || []).length;
  const profiObj = (n) => alleProfis().find((p) => p.name === n) || { name: n };
  $app.innerHTML = `<div class="seite liga">
    <div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab" style="color:${LILA}">Neue Liga</div><div class="titel">Saison anlegen</div></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap"><button type="button" class="knopf" id="lg-zurueck">← Menü</button><button type="button" class="knopf haupt" id="lg-start" style="background:${LILA};border-color:${LILA};color:#160D26" ${anzahl < 3 || anzahl > 10 ? 'disabled' : ''}>Saison starten →</button></div></div>
    <div class="zwei" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr))">
      <div class="card block">
        <div class="gruppe"><div class="lab">Name der Liga</div><input id="lg-name" value="${esc(c.name)}" maxlength="30" autocomplete="off" class="liga-input"></div>
        <div class="gruppe"><div class="lab">Spielplan</div><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px">${karte('einfach', 'Einfach', 'Jeder gegen jeden einmal')}${karte('hinrueck', 'Hin & Rück', 'Jeder gegen jeden zweimal')}</div></div>
        <div class="gruppe"><div class="lab">Matchformat</div><div class="chips">${[['ft4', 'First to 4'], ['ft6', 'First to 6'], ['ft7', 'First to 7'], ['bo5sets', 'Best of 5 Sets']].map(([w, t]) => chip('lgfmt', w, c.format, t)).join('')}</div></div>
        <div class="gruppe"><div class="lab">Playoffs am Saisonende</div><div class="chips">${chip('lgpo', 'ja', c.playoffs ? 'ja' : 'nein', 'Top 4: Halbfinale + Finale')}${chip('lgpo', 'nein', c.playoffs ? 'ja' : 'nein', 'Keine')}</div></div>
        <div class="gruppe"><div class="lab">Stärke der Profis</div><div class="chips">${chip('lgst', 'angepasst', c.staerke, 'An mein Niveau angepasst')}${chip('lgst', 'original', c.staerke, 'Original (wie im TV)')}</div>
          ${c.staerke === 'angepasst' ? `<div class="stepper"><span>Dein Average ungefähr</span><span style="display:flex;align-items:center;gap:14px"><button type="button" data-lniv="-5" aria-label="weniger">−</button><span class="wert">${c.niveau}</span><button type="button" data-lniv="5" aria-label="mehr">+</button></span></div>` : ''}</div>
      </div>
      <div class="card block" style="gap:8px">
        <div style="display:flex;justify-content:space-between"><div class="lab">Teilnehmer · ${anzahl}</div><span style="font-size:13px;color:${anzahl < 3 || anzahl > 10 ? '#FF8A80' : 'var(--muted)'}">3 bis 10 Spieler</span></div>
        ${c.spieler.map((p, i) => `<div class="liga-teil"><button type="button" class="land-knopf" data-llw="${i}" aria-label="Land wählen">${flagge(p.land, 30, 20)}</button><input data-lname="${i}" value="${esc(p.name)}" placeholder="${i === 0 ? 'Dein Name' : 'Name'}" maxlength="16" autocomplete="off"><input data-lspitz="${i}" value="${esc(p.spitzname)}" placeholder="Spitzname" maxlength="20" autocomplete="off" style="text-transform:none;font-size:18px">
          ${songs && songs.length ? `<button type="button" class="knopf klein" data-lwalk="${i}" style="min-height:44px">${p.walkon ? '♪ ' + esc(p.walkon.titel) : '♪ Walk-on'}</button>` : ''}<span style="font-size:13px;color:var(--accent)">${i === 0 ? 'DU' : 'Mensch'}</span><button type="button" class="x" data-lweg="${i}" aria-label="entfernen">✕</button></div>`).join('')}
        ${(c.profis || []).map((n, i) => { const p = profiObj(n); return `<div class="liga-teil profi">${flagge(p.land, 30, 20)}<span style="display:flex;flex-direction:column;min-width:0;flex:1"><b class="num" style="font-size:22px;text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(p.name)}</b><span style="font-size:12px;color:var(--amber)">${esc(p.spitzname || '')}</span></span><span style="font-size:13px;color:var(--muted)">Profi · Ø ${p.avg || '–'}</span><button type="button" class="tausch" data-ltausch="${i}" aria-label="tauschen">⇄</button><button type="button" class="x" data-lpweg="${i}" aria-label="entfernen">✕</button></div>`; }).join('')}
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:6px"><button type="button" class="knopf" id="lg-mensch" style="border-style:dashed">+ Mensch</button><button type="button" class="knopf" id="lg-profi" style="border-style:dashed">+ Profi aus der Liste</button></div>
        <div style="font-size:13px;color:var(--muted)">Der Spielplan wird beim Start zufällig ausgelost. Bis zum ersten Spiel kannst du neu auslosen.</div>
      </div>
    </div></div>`;
  const ga = (sel, f) => $app.querySelectorAll(sel).forEach(f);
  document.getElementById('lg-name').oninput = (e) => { c.name = e.target.value; };
  ga('[data-plan]', (el) => el.onclick = () => { c.plan = el.dataset.plan; ligaSetupRendern(); });
  ga('[data-g="lgfmt"]', (el) => el.onclick = () => { c.format = el.dataset.w; ligaSetupRendern(); });
  ga('[data-g="lgpo"]', (el) => el.onclick = () => { c.playoffs = el.dataset.w === 'ja'; ligaSetupRendern(); });
  ga('[data-g="lgst"]', (el) => el.onclick = () => { c.staerke = el.dataset.w; ligaSetupRendern(); });
  ga('[data-lniv]', (el) => el.onclick = () => { c.niveau = Math.max(20, Math.min(100, c.niveau + +el.dataset.lniv)); ligaSetupRendern(); });
  ga('[data-lname]', (el) => el.oninput = () => { c.spieler[+el.dataset.lname].name = el.value; });
  ga('[data-lspitz]', (el) => el.oninput = () => { c.spieler[+el.dataset.lspitz].spitzname = el.value; });
  ga('[data-llw]', (el) => el.onclick = () => landWaehlen(c.spieler[+el.dataset.llw], ligaSetupRendern));
  ga('[data-lwalk]', (el) => el.onclick = () => pickerOeffnen(c.spieler[+el.dataset.lwalk], ligaSetupRendern));
  ga('[data-lweg]', (el) => el.onclick = () => { if (c.spieler.length > 1) { c.spieler.splice(+el.dataset.lweg, 1); ligaSetupRendern(); } });
  ga('[data-lpweg]', (el) => el.onclick = () => { c.profis.splice(+el.dataset.lpweg, 1); ligaSetupRendern(); });
  ga('[data-ltausch]', (el) => el.onclick = () => profiWaehlen(c.profis, 'Tauschen gegen …', (neu) => { c.profis[+el.dataset.ltausch] = neu; ligaSetupRendern(); }));
  document.getElementById('lg-mensch').onclick = () => { if (anzahl < 10) { c.spieler.push({ name: '', spitzname: '', land: 'GER', walkon: null }); ligaSetupRendern(); } };
  document.getElementById('lg-profi').onclick = () => { if (anzahl < 10) profiWaehlen(c.profis, 'Profi hinzufügen', (neu) => { c.profis.push(neu); ligaSetupRendern(); }); };
  document.getElementById('lg-zurueck').onclick = () => aktion('menue');
  document.getElementById('lg-start').onclick = () => {
    c.spieler.forEach((p, i) => { p.name = (p.name || '').trim() || 'Spieler ' + (i + 1); });
    aktion('liga_neu', { config: c });
  };
}
function ligaSpielHtml(m, naechst) {
  const du = (m.a && m.a.mensch) || (m.b && m.b.mensch);
  const live = naechst && naechst.index === m.index;
  const seite = (p, rechts) => `<div style="display:flex;align-items:center;gap:8px;min-width:0;${rechts ? 'justify-content:flex-end' : ''}">${rechts ? '' : flagge(p.land, 24, 16)}<span class="num" style="font-weight:700;font-size:20px;text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;${m.sieger && m.sieger !== p.id ? 'color:var(--dim)' : ''}">${esc(nachname(p.name))}</span>${rechts ? flagge(p.land, 24, 16) : ''}</div>`;
  return `<div class="liga-spiel${du ? ' du' : ''}${live ? ' live' : ''}">${seite(m.a, false)}<div class="num" style="font-weight:800;font-size:24px;text-align:center;color:${m.stand ? 'var(--text)' : 'var(--dim)'}">${m.stand ? m.stand[0] + ' : ' + m.stand[1] : 'vs'}</div>${seite(m.b, true)}</div>`;
}
function ligaRendern() {
  const L = Z.liga;
  if (!L) { $app.innerHTML = ''; return; }
  const neu = L.auslosung_id && L.auslosung_id !== letzteLigaAuslosung && gezeigt === 'liga';
  letzteLigaAuslosung = L.auslosung_id;
  const formBox = (x) => `<span class="fb ${x === 'S' ? 's' : 'n'}">${x}</span>`;
  const zeilen = L.tabelle.map((z, k) => `<div class="lt-zeile${z.mensch ? ' du' : ''}">
    <div class="num" style="font-weight:800;font-size:24px;color:${L.playoffs && k < 4 ? LILA : 'var(--muted)'}">${k + 1}</div>
    <div style="display:flex;align-items:center;gap:10px;min-width:0">${flagge(z.land, 30, 20)}<div style="min-width:0"><div class="num" style="font-weight:700;font-size:22px;text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:${z.mensch ? 'var(--accent)' : 'var(--text)'}">${esc(z.name)}</div>${z.spitzname ? `<div style="font-size:12px;color:var(--amber)">${esc(z.spitzname)}</div>` : ''}</div></div>
    <div class="mz">${z.sp}</div><div class="mz">${z.s}</div><div class="mz">${z.n}</div><div class="mz" style="color:var(--muted)">${z.diff > 0 ? '+' : ''}${z.diff}</div><div class="mz">${z.avg ? z.avg.toFixed(1) : '–'}</div>
    <div style="display:flex;gap:3px;justify-content:center">${z.form.map(formBox).join('')}</div><div class="num" style="font-weight:800;font-size:28px;text-align:right">${z.pkt}</div></div>`).join('');
  const nx = L.naechst;
  const phaseTitel = L.phase === 'playoffs' ? 'Playoffs' : L.phase === 'fertig' ? 'Saison beendet' : `Spieltag ${L.spieltag}`;
  const rechts = L.phase === 'fertig'
    ? `<div class="card" style="padding:22px;display:flex;flex-direction:column;align-items:center;gap:10px;text-align:center">${POKAL(100, true)}<div class="lab" style="color:${LILA}">Meister</div><div class="num" style="font-weight:800;font-size:44px;text-transform:uppercase;line-height:1">${esc(L.champion.name)}</div></div>
       <button type="button" class="knopf" id="lg-neu2">Neue Saison</button>`
    : `<div class="card" style="padding:18px;display:flex;flex-direction:column;gap:10px"><div style="display:flex;justify-content:space-between"><div class="lab">${esc(phaseTitel)}</div><span style="font-size:13px;color:var(--muted)">${esc(L.format)}</span></div>
        ${L.aktuell.map((m) => ligaSpielHtml(m, nx)).join('')}</div>
       ${nx ? `<button type="button" class="liga-los" id="lg-los">${esc(nachname(nx.a.name))} vs ${esc(nachname(nx.b.name))} starten</button>${(nx.a.mensch ? nx.b : nx.a).profil ? '<button type="button" class="knopf klein" id="lg-profil">Spielstil des Gegners ansehen</button>' : ''}` : ''}
       <div style="font-size:13px;color:var(--muted);line-height:1.5">Computer-gegen-Computer-Spiele werden simuliert, sobald ihr eure Spiele gespielt habt.</div>`;
  const playoffs = L.playoff_runden.length ? `<div class="card" style="padding:16px;display:flex;flex-direction:column;gap:8px"><div class="lab" style="color:${LILA}">Playoffs</div>${L.playoff_runden.map((r, k) => `<div style="font-size:12px;color:var(--muted);letter-spacing:2px">${r.length === 1 ? 'FINALE' : 'HALBFINALE'}</div>${r.map((m) => ligaSpielHtml(m, k === L.playoff_runden.length - 1 ? nx : null)).join('')}`).join('')}</div>` : '';
  $app.innerHTML = `<div class="seite liga">
    <div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab" style="color:${LILA}">${esc(L.name)} · ${L.plan === 'hinrueck' ? 'Hin- und Rückrunde' : 'Einfach'}</div><div class="titel">Tabelle</div></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center"><span class="pill">${L.phase === 'liga' ? `Spieltag ${L.spieltag} von ${L.spieltage}` : esc(phaseTitel)}</span>${L.neu_auslosen ? '<button type="button" class="knopf klein" id="lg-auslosen">🎲 Spielplan neu auslosen</button>' : ''}<button type="button" class="knopf klein" id="lg-menue">Menü</button></div></div>
    <div class="liga-raster">
      <div class="card" style="padding:14px 8px 4px;overflow-x:auto"><div class="lt-zeile kopf"><div>#</div><div>SPIELER</div><div class="mz">SP</div><div class="mz">S</div><div class="mz">N</div><div class="mz">LEGS</div><div class="mz">Ø</div><div class="mz">FORM</div><div style="text-align:right">PKT</div></div>
        <div class="${neu ? 'auslosung' : ''}">${zeilen}</div>
        <div style="display:flex;gap:18px;padding:10px 16px;font-size:13px;color:var(--muted)">${L.playoffs ? `<span><b style="color:${LILA}">■</b> Playoffs (Platz 1–4)</span>` : ''}<span>Sieg = 2 Punkte</span></div></div>
      <div class="${neu ? 'auslosung' : ''}" style="display:flex;flex-direction:column;gap:12px">${rechts}${playoffs}</div>
    </div></div>`;
  const b = (id, f) => { const el = document.getElementById(id); if (el) el.onclick = f; };
  b('lg-los', () => aktion('liga_spielen'));
  b('lg-auslosen', () => aktion('liga_auslosen'));
  b('lg-profil', () => profilZeigen(nx.a.mensch ? nx.b : nx.a));
  b('lg-neu2', () => aktion('liga_setup'));
  b('lg-menue', () => {
    $modal.innerHTML = `<div class="card box"><div class="lab">Liga</div>
      <button type="button" class="knopf" id="lm1">Zum Hauptmenü (Liga bleibt gespeichert)</button>
      <button type="button" class="knopf" id="lm2">Neue Liga anlegen</button>
      <button type="button" class="knopf" id="lm3" style="color:#FF8A80">Diese Liga löschen</button>
      <button type="button" class="knopf klein" id="lm4">Abbrechen</button></div>`;
    $modal.hidden = false;
    document.getElementById('lm1').onclick = () => { $modal.hidden = true; aktion('menue'); };
    document.getElementById('lm2').onclick = () => { $modal.hidden = true; aktion('liga_setup'); };
    document.getElementById('lm3').onclick = () => { if (confirm('Liga wirklich löschen? Der Spielstand geht verloren.')) { $modal.hidden = true; aktion('liga_loeschen'); } };
    document.getElementById('lm4').onclick = () => { $modal.hidden = true; };
  });
  $app.querySelectorAll('.lt-zeile:not(.kopf), .liga-spiel').forEach((el, k) => el.style.setProperty('--i', k));
}


// ============================================================ Bildschirmschoner
let schonerTimer = null, schonerFolie = 0, schonerTakt = null;
const SCHONER_NACH = 3 * 60 * 1000;
function schonerFolien() {
  const f = [], r = (Z && Z.rekorde) || {};
  const block = (lab, gross, name, text) => `<div class="lab" style="color:var(--accent)">${lab}</div>
    <div style="display:flex;align-items:baseline;gap:22px;flex-wrap:wrap"><div class="num" style="font-weight:800;font-size:min(15vw,170px);line-height:.85;color:var(--accent)">${gross}</div>${name ? `<div class="num" style="font-weight:700;font-size:40px;text-transform:uppercase">${esc(name)}</div>` : ''}</div>
    <div style="font-size:17px;color:#C9D3CE">${text}</div>`;
  if (r.finish) f.push(block('Rekord · höchstes Finish', r.finish.wert, r.finish.name, `gegen ${esc(r.finish.gegner)} · ${esc(r.finish.datum)}`));
  if (r.avg) f.push(block('Rekord · bester Match-Average', r.avg.wert.toFixed(2), r.avg.name, `gegen ${esc(r.avg.gegner)} · ${esc(r.avg.datum)}`));
  if (r.n180) f.push(block('Rekord · meiste 180er in einem Match', r.n180.wert, r.n180.name, `gegen ${esc(r.n180.gegner)} · ${esc(r.n180.datum)}`));
  if (Z.wm && Z.wm.champion) f.push(block('Darts-WM', '🏆', Z.wm.champion.name, 'ist Weltmeister'));
  else if (Z.wm && Z.wm.naechst) f.push(block('Darts-WM · ' + esc(Z.wm.naechst.rundenname), 'WM', '', `Als Nächstes: ${esc(Z.wm.naechst.a.name)} gegen ${esc(Z.wm.naechst.b.name)}`));
  if (Z.liga && Z.liga.tabelle && Z.liga.tabelle.length) f.push(`<div class="lab" style="color:var(--accent)">${esc(Z.liga.name)} · Tabelle</div>${Z.liga.tabelle.slice(0, 3).map((z, k) => `<div style="display:flex;align-items:center;gap:16px"><span class="num" style="font-weight:800;font-size:56px;color:${k === 0 ? 'var(--accent)' : 'var(--muted)'};width:44px">${k + 1}</span>${flagge(z.land, 36, 24)}<span class="num" style="font-weight:700;font-size:40px;text-transform:uppercase;flex:1">${esc(z.name)}</span><span class="num" style="font-weight:800;font-size:44px">${z.pkt}</span></div>`).join('')}`);
  if (r.letztes) f.push(block('Letztes Match', esc(r.letztes.stand), r.letztes.sieger, `${r.letztes.namen.map(esc).join(' gegen ')} · Ø ${r.letztes.avgs.join(' / ')} · ${esc(r.letztes.datum)}`));
  if (!f.length) f.push(block('Dart Scorer', '501', '', 'Bereit für das nächste Match. Game on!'));
  return f;
}
function schonerBoard() {
  let s = [[340, .22], [322, .14], [214, .14], [200, .1], [40, .18], [16, .25]].map(([r, o]) => `<circle r="${r}" fill="none" stroke="#3DFF8A" stroke-opacity="${o}" stroke-width="1.5"/>`).join('');
  for (let i = 0; i < 20; i++) { const a = (i * 18 + 9) * Math.PI / 180; s += `<line x1="${(40 * Math.cos(a)).toFixed(0)}" y1="${(40 * Math.sin(a)).toFixed(0)}" x2="${(340 * Math.cos(a)).toFixed(0)}" y2="${(340 * Math.sin(a)).toFixed(0)}" stroke="#3DFF8A" stroke-opacity=".1" stroke-width="1.5"/>`; }
  ORDER.forEach((z, i) => { const a = (i * 18 - 90) * Math.PI / 180; s += `<text x="${(372 * Math.cos(a)).toFixed(0)}" y="${(372 * Math.sin(a) + 9).toFixed(0)}" text-anchor="middle" font-family="Barlow Condensed, sans-serif" font-weight="700" font-size="26" fill="#3DFF8A" fill-opacity=".25">${z}</text>`; });
  return `<svg class="bs-board" aria-hidden="true" viewBox="-420 -420 840 840">${s}</svg>`;
}
function schonerStart() {
  if (REMOTE || !Z || ['spiel'].includes(Z.bildschirm) || !$modal.hidden || document.getElementById('schoner')) return;
  const el = document.createElement('div');
  el.id = 'schoner';
  el.setAttribute('aria-label', 'Bildschirmschoner');
  document.body.appendChild(el);
  schonerFolie = 0;
  const zeichnen = () => {
    const folien = schonerFolien(), jetzt = new Date();
    const k = schonerFolie % folien.length;
    el.innerHTML = `${schonerBoard()}<div class="bs-uhr">${jetzt.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })}</div>
      <div class="bs-datum">${jetzt.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' })}</div>
      <div class="bs-folie weg">${folien[k]}</div>
      <div class="bs-punkte">${folien.map((_, i) => `<i class="${i === k ? 'an' : ''}"></i>`).join('')}<span style="margin-left:16px;font-size:14px;color:var(--dim)">Taste oder Tippen zum Aufwecken</span></div>`;
    requestAnimationFrame(() => requestAnimationFrame(() => { const fo = el.querySelector('.bs-folie'); if (fo) fo.classList.remove('weg'); }));
  };
  zeichnen();
  schonerTakt = setInterval(() => {
    const fo = el.querySelector('.bs-folie');
    if (fo) fo.classList.add('weg');
    setTimeout(() => { schonerFolie++; zeichnen(); }, 1400);
  }, 11000);
}
function schonerStopp() {
  const el = document.getElementById('schoner');
  if (el) el.remove();
  clearInterval(schonerTakt);
}
function schonerReset() {
  schonerStopp();
  clearTimeout(schonerTimer);
  if (!REMOTE) schonerTimer = setTimeout(schonerStart, SCHONER_NACH);
}
['keydown', 'pointerdown', 'pointermove', 'touchstart', 'wheel'].forEach((ev) => window.addEventListener(ev, schonerReset, { passive: true, capture: true }));
schonerReset();

// ============================================================ Spielerprofile
let profilAuswahl = null;
async function profileRendern() {
  let liste = [];
  try { liste = await (await fetch('/api/profile', { cache: 'no-store' })).json(); } catch (e) {}
  if (!Z || Z.bildschirm !== 'profile') return;
  if (!profilAuswahl && liste.length) profilAuswahl = liste[0].name;
  let d = null;
  if (profilAuswahl) { try { d = await (await fetch('/api/profil/' + encodeURIComponent(profilAuswahl), { cache: 'no-store' })).json(); } catch (e) {} }
  if (!Z || Z.bildschirm !== 'profile') return;
  if (!liste.length) {
    $app.innerHTML = `<div class="seite"><div class="seitenkopf"><div><div class="lab">Spielerprofile</div><div class="titel">Noch keine Profile</div></div><button type="button" class="knopf" id="pf-zurueck">← Menü</button></div>
      <div class="card block"><div style="font-size:16px;color:#C9D3CE;line-height:1.6">Profile entstehen automatisch: Sobald ein Spieler ein Match zu Ende gespielt hat, legt die App sein Profil mit Average-Verlauf, Rekorden und Erfolgen an. Gleicher Name = gleiches Profil.</div></div></div>`;
    document.getElementById('pf-zurueck').onclick = () => aktion('menue');
    return;
  }
  const kpi = (lab, wert, sub, farbe) => `<div class="card pf-kpi"><div class="lab">${lab}</div><div class="num" style="font-weight:800;font-size:54px;line-height:1;color:${farbe || 'var(--text)'}">${wert}</div><div style="font-size:14px;color:var(--muted)">${sub || ''}</div></div>`;
  const chart = (v) => {
    if (!v.length) return '<div style="color:var(--muted);font-size:14px">Noch keine Matches.</div>';
    const w = 700, h = 200, werte = v.map((x) => x.avg), min = Math.max(0, Math.floor(Math.min(...werte) / 10) * 10 - 10), max = Math.ceil(Math.max(...werte) / 10) * 10 + 10;
    const x = (i) => v.length === 1 ? w / 2 : 30 + i * (w - 60) / (v.length - 1), y = (a) => h - 20 - (a - min) / (max - min) * (h - 40);
    let s = '';
    for (let g = min; g <= max; g += 10) s += `<line x1="0" x2="${w}" y1="${y(g)}" y2="${y(g)}" stroke="#24332C" stroke-width="1"/><text x="0" y="${y(g) - 4}" font-size="12" fill="#5E6E66">${g}</text>`;
    s += `<polyline fill="none" stroke="#3DFF8A" stroke-width="3" stroke-linejoin="round" points="${v.map((p, i) => x(i) + ',' + y(p.avg)).join(' ')}"/>`;
    s += v.map((p, i) => `<circle cx="${x(i)}" cy="${y(p.avg)}" r="5" fill="${p.sieg ? '#3DFF8A' : '#0A0F0D'}" stroke="#3DFF8A" stroke-width="2"><title>Ø ${p.avg.toFixed(2)} · ${p.sieg ? 'Sieg' : 'Niederlage'}</title></circle>`).join('');
    return `<svg role="img" aria-label="Average der letzten Matches" viewBox="0 0 ${w} ${h}" style="width:100%;height:auto">${s}</svg>`;
  };
  const erreicht = d.erfolge.filter((e) => e.erreicht).length;
  const datum = (t) => new Date(t * 1000).toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' });
  $app.innerHTML = `<div class="seite">
    <div class="seitenkopf"><div style="display:flex;align-items:center;gap:18px">${flagge(d.land, 54, 36)}<div style="display:flex;flex-direction:column;gap:4px">${d.spitzname ? `<div class="lab" style="color:var(--amber)">„${esc(d.spitzname)}“</div>` : '<div class="lab">Spielerprofil</div>'}<div class="titel">${esc(d.name)}</div>
      <div style="font-size:14px;color:var(--muted)">${d.matches} Matches${d.walkon ? ' · Walk-on: ' + esc(d.walkon.titel) : ''}${d.titel.length ? ' · ' + d.titel.map((t) => t.art === 'weltmeister' ? '🏆 Weltmeister' : '🏅 Ligameister').join(' · ') : ''}</div></div></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap"><select id="pf-wahl" class="auswahl" aria-label="Profil wechseln">${liste.map((p) => `<option ${p.name === d.name ? 'selected' : ''}>${esc(p.name)}</option>`).join('')}</select><button type="button" class="knopf" id="pf-bearb">Bearbeiten</button><button type="button" class="knopf" id="pf-zurueck">← Menü</button></div></div>
    <div class="pf-raster4">${kpi('Karriere-Ø', d.avg.toFixed(2), 'alle Matches')}${kpi('Letzte 10', d.letzte10.toFixed(2), d.trend === null ? '' : (d.trend >= 0 ? '↑ +' : '↓ ') + d.trend.toFixed(1), d.trend > 0 ? 'var(--accent)' : null)}${kpi('Siegquote', d.matches ? Math.round(100 * d.siege / d.matches) + ' %' : '–', d.siege + ' / ' + d.matches)}${kpi('180er gesamt', d.n180, d.n180_letztes + ' im letzten Match')}</div>
    <div class="pf-raster2">
      <div class="card block" style="gap:12px"><div style="display:flex;justify-content:space-between"><div class="lab">Average · letzte ${d.verlauf.length} Matches</div><span style="font-size:13px;color:var(--muted)">● Sieg ○ Niederlage</span></div>${chart(d.verlauf)}
        <div class="pf-raster3">${kpi('Bestes Match-Ø', d.bestes_match ? d.bestes_match.avg.toFixed(2) : '–', d.bestes_match ? 'gegen ' + esc(d.bestes_match.gegner) : 'ab 30 Darts')}${kpi('Höchstes Finish', d.finish ? d.finish.wert : '–', d.finish ? d.finish.weg.map(esc).join(' · ') : '', d.finish ? 'var(--amber)' : null)}${kpi('Bestes Leg', d.bestes_leg ? d.bestes_leg : '–', d.bestes_leg ? 'Darts' : '')}</div></div>
      <div style="display:flex;flex-direction:column;gap:16px">
        <div class="card block" style="gap:10px"><div class="lab">Lieblingsdoppel</div>${d.doppel.length ? d.doppel.map(([z, t, v]) => `<div style="display:grid;grid-template-columns:60px minmax(0,1fr) 110px;align-items:center;gap:10px"><b class="num" style="font-size:24px">${esc(z)}</b><div style="height:8px;background:var(--panel2);border-radius:4px;overflow:hidden"><div style="width:${Math.round(100 * t / v)}%;height:8px;background:var(--accent)"></div></div><span style="font-size:13px;color:var(--muted);text-align:right">${t}/${v} · ${Math.round(100 * t / v)} %</span></div>`).join('') : '<div style="color:var(--muted);font-size:14px">Noch keine Würfe aufs Doppel.</div>'}</div>
        <div class="card block" style="gap:10px"><div style="display:flex;justify-content:space-between"><div class="lab">Erfolge · ${erreicht} von ${d.erfolge.length}</div></div><div class="pf-erfolge">${d.erfolge.map((e) => `<span class="pf-erfolg${e.erreicht ? ' an' : ''}">${e.erreicht ? '★' : '☆'} ${esc(e.name)}</span>`).join('')}</div></div>
        <div class="card block" style="gap:8px"><div class="lab">Letzte Matches</div>${d.letzte_matches.map((m) => `<div style="display:grid;grid-template-columns:54px 44px minmax(0,1fr) 60px 64px;align-items:center;gap:8px;font-size:14px"><span style="color:var(--muted)">${datum(m.zeit)}</span><span class="fb ${m.sieg ? 's' : 'n'}" style="width:auto;padding:0 6px">${m.sieg ? 'S' : 'N'}</span><span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(m.gegner.join(', '))}${m.modus !== 'Spiel' ? ` <span style="color:var(--muted)">· ${esc(m.modus)}</span>` : ''}</span><b class="num" style="font-size:20px">${esc(m.stand)}</b><span style="text-align:right;color:var(--muted)">Ø ${m.avg.toFixed(1)}</span></div>`).join('')}</div>
      </div></div></div>`;
  document.getElementById('pf-zurueck').onclick = () => { profilAuswahl = null; aktion('menue'); };
  document.getElementById('pf-wahl').onchange = (e) => { profilAuswahl = e.target.value; profileRendern(); };
  document.getElementById('pf-bearb').onclick = () => profilBearbeiten(d, profileRendern);
}
function profilBearbeiten(d, nachher) {
    const p = { name: d.name, spitzname: d.spitzname, land: d.land, walkon: d.walkon };
    const zeichnen = () => {
      $modal.innerHTML = `<div class="card box" style="width:min(560px,94vw)"><div class="lab">Profil bearbeiten · ${esc(p.name)}</div>
        <label style="display:flex;flex-direction:column;gap:6px;font-size:12px;letter-spacing:2px;color:var(--muted)">SPITZNAME<input id="pb-spitz" value="${esc(p.spitzname || '')}" maxlength="20" class="liga-input" style="text-transform:none;font-size:22px"></label>
        <div style="display:flex;gap:10px;flex-wrap:wrap"><button type="button" class="land-knopf" id="pb-land">${flagge(p.land, 30, 20)} ${esc((LAENDER.find((l) => l[0] === p.land) || ['', 'Land wählen'])[1])}</button>${songs && songs.length ? `<button type="button" class="knopf klein" id="pb-walk">${p.walkon ? '♪ ' + esc(p.walkon.titel) : '♪ Walk-on wählen'}</button>` : ''}</div>
        <div style="display:flex;gap:10px;justify-content:space-between;flex-wrap:wrap"><button type="button" class="knopf klein" id="pb-del" style="color:#FF8A80">Profil löschen</button><span style="display:flex;gap:10px"><button type="button" class="knopf klein" id="pb-ab">Abbrechen</button><button type="button" class="knopf klein" id="pb-ok" style="background:var(--accent);border-color:var(--accent);color:var(--ink);font-weight:700">Speichern</button></span></div></div>`;
      $modal.hidden = false;
      document.getElementById('pb-spitz').oninput = (e) => { p.spitzname = e.target.value; };
      document.getElementById('pb-land').onclick = () => landWaehlen(p, zeichnen);
      const wb = document.getElementById('pb-walk'); if (wb) wb.onclick = () => pickerOeffnen(p, zeichnen);
      document.getElementById('pb-ab').onclick = () => { $modal.hidden = true; };
      document.getElementById('pb-ok').onclick = async () => { await aktion('profil_aendern', { name: p.name, felder: { spitzname: p.spitzname.trim(), land: p.land, walkon: p.walkon } }); $modal.hidden = true; nachher && nachher(); };
      document.getElementById('pb-del').onclick = async () => { if (confirm(`Profil von ${p.name} mit allen Statistiken löschen?`)) { await aktion('profil_loeschen', { name: p.name }); $modal.hidden = true; statName = null; nachher && nachher(); } };
    };
    if (songs === null) songsLaden();
    zeichnen();
}

// Setup: Profile vorschlagen und übernehmen
let profilListe = [];
async function profileLaden() { try { profilListe = await (await fetch('/api/profile', { cache: 'no-store' })).json(); } catch (e) { profilListe = []; } }
function profilUebernehmen(p) {
  const pr = profilListe.find((x) => x.name.toLowerCase() === (p.name || '').trim().toLowerCase());
  if (!pr) return false;
  if (!p.spitzname) p.spitzname = pr.spitzname;
  if (pr.land) p.land = pr.land;
  if (!p.walkon && pr.walkon) p.walkon = pr.walkon;
  return true;
}


// ============================================================ Kameras einrichten
let kamTakt = null, kamWahl = {};
function kamerasRendern(neu) {
  const ks = Z.kameras;
  const zahlen = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5];
  if (neu) kamWahl = {};
  if (!ks) {
    $app.innerHTML = `<div class="seite"><div class="seitenkopf"><div><div class="lab">Kameras</div><div class="titel">Keine Kameras</div></div><button type="button" class="knopf" id="k-zurueck">${Z.kam_aus_spiel ? '← Zurück zum Spiel' : '← Menü'}</button></div>
      <div class="card block"><div style="font-size:16px;color:#C9D3CE;line-height:1.6">Die App wurde ohne Kameras gestartet. Beenden (Ctrl + C) und ohne <b>--ohne-kamera</b> neu starten.</div></div></div>`;
    document.getElementById('k-zurueck').onclick = () => aktion('menue');
    return;
  }
  // Nur neu aufbauen, wenn sich etwas Wichtiges geaendert hat (sonst flackern die Bilder)
  const sig = JSON.stringify(ks.map((k) => [k.index, k.status, k.vorne, k.aus, k.aktiv]));
  if (!neu && $app.dataset.kamsig === sig) return;
  $app.dataset.kamsig = sig;
  const karte = (k) => {
    const wahl = kamWahl[k.index] ?? (k.aus ? 'aus' : (k.vorne ?? ''));
    const farbe = k.aktiv ? 'var(--accent)' : k.aus ? 'var(--dim)' : 'var(--amber)';
    return `<div class="card kam-karte">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px"><div class="lab">Kamera ${k.index}</div><span style="font-size:13px;color:${farbe}">● ${esc(k.status || (k.bild ? 'bereit' : 'kein Bild'))}</span></div>
      <img class="kam-bild" data-kbild="${k.index}" alt="Bild von Kamera ${k.index}" src="/api/kamera/${k.index}.jpg?t=${Date.now()}">
      <div style="display:flex;gap:10px;align-items:flex-end;flex-wrap:wrap">
        <label style="display:flex;flex-direction:column;gap:6px;font-size:12px;letter-spacing:2px;color:var(--muted);flex:1;min-width:200px">WELCHE ZAHL IST VORNE (UNTEN IM BILD)?
          <select class="auswahl" data-kvorne="${k.index}"><option value="">– bitte wählen –</option>${zahlen.map((z) => `<option value="${z}" ${String(wahl) === String(z) ? 'selected' : ''}>${z}</option>`).join('')}<option value="aus" ${wahl === 'aus' ? 'selected' : ''}>Diese Kamera nicht benutzen</option></select></label>
        <button type="button" class="knopf" data-kkal="${k.index}" style="background:var(--accent);border-color:var(--accent);color:var(--ink);font-weight:700">${wahl === 'aus' ? 'Übernehmen' : 'Kalibrieren'}</button>
      </div></div>`;
  };
  $app.innerHTML = `<div class="seite">
    <div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab">Einstellungen</div><div class="titel">Kameras einrichten</div></div>
      <button type="button" class="knopf" id="k-zurueck">${Z.kam_aus_spiel ? '← Zurück zum Spiel' : '← Menü'}</button></div>
    <div class="card block" style="gap:8px"><div style="font-size:15px;color:#C9D3CE;line-height:1.6">
      <b>So geht's:</b> Board leer machen, LED-Ring an. Bei jeder Kamera die Zahl wählen, die <b>vorne</b> liegt (am nächsten zur Kamera, unten im Bild), dann „Kalibrieren“. Passt die Kalibrierung, liegen die pinken Linien genau auf den Drähten und die grünen Zahlen neben den echten.
      Eine Kamera, die nicht aufs Board schaut (z. B. die eingebaute des MacBooks), auf „nicht benutzen“ stellen.</div>
      <div style="font-size:14px;color:var(--muted)">Zum Testen einen Dart werfen: Die erkannte Spitze erscheint als oranger Kreis, das Feld oben im Scoreboard bzw. im Terminal.</div></div>
    <div class="kam-raster">${ks.map(karte).join('')}</div></div>`;
  document.getElementById('k-zurueck').onclick = () => { clearInterval(kamTakt); aktion('menue'); };
  $app.querySelectorAll('[data-kvorne]').forEach((el) => el.onchange = () => { kamWahl[+el.dataset.kvorne] = el.value; $app.dataset.kamsig = ''; kamerasRendern(false); });
  $app.querySelectorAll('[data-kkal]').forEach((el) => el.onclick = () => {
    const i = +el.dataset.kkal, w = kamWahl[i] ?? ($app.querySelector(`[data-kvorne="${i}"]`) || {}).value;
    if (!w) { alert('Bitte zuerst die Zahl wählen, die vorne liegt.'); return; }
    el.textContent = 'Kalibriere …'; el.disabled = true;
    aktion('kamera_kalibrieren', { index: i, vorne: w });
  });
  clearInterval(kamTakt);
  kamTakt = setInterval(() => {
    if (!Z || Z.bildschirm !== 'kameras') { clearInterval(kamTakt); return; }
    $app.querySelectorAll('[data-kbild]').forEach((img) => { img.src = `/api/kamera/${img.dataset.kbild}.jpg?t=${Date.now()}`; });
  }, 1500);
}

// ============================================================ Bildschirm anlassen (Handy + Laptop)
// Wake Lock gibt es nur über https; das Handy öffnet die App über http. Deshalb zusätzlich ein
// unsichtbares, stummes Mini-Video in Schleife – solange ein Video läuft, geht der Bildschirm nicht aus.
(function wachHalten() {
  let sperre = null, video = null;
  async function an() {
    try {
      if ('wakeLock' in navigator && window.isSecureContext) {
        if (!sperre) { sperre = await navigator.wakeLock.request('screen'); sperre.addEventListener('release', () => { sperre = null; }); }
        return;
      }
    } catch (e) { /* weiter mit dem Video */ }
    if (!video) {
      video = document.createElement('video');
      video.src = '/lib/wach.mp4';
      video.muted = true; video.loop = true; video.playsInline = true;
      video.setAttribute('playsinline', ''); video.setAttribute('muted', '');
      video.style.cssText = 'position:fixed;width:1px;height:1px;opacity:0;pointer-events:none;left:0;bottom:0';
      document.body.appendChild(video);
    }
    if (video.paused) video.play().catch(() => {});
  }
  // Browser erlauben das erst nach einer Berührung/einem Klick
  ['click', 'touchend', 'keydown'].forEach((ev) => document.addEventListener(ev, an, { passive: true }));
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') an(); });
})();
