// Spielmodi neben X01: Setup-Teil, TV-Ansichten, Texte. Nutzt die globalen Helfer aus app.js.
'use strict';
const MODI = {
  x01: { titel: 'X01', text: 'Der Klassiker: von 501 (oder 101 bis 1001) auf genau null, meist mit Double zum Schluss.', tags: ['Mit Caller', 'Checkout-Hilfe'] },
  cricket: { titel: 'Cricket', legs: true, text: 'Die Felder 15 bis 20 und Bull je dreimal treffen, dann sind sie zu. Triple zählt drei, Double zwei. Wer ein Feld zu hat, das der Gegner noch offen hat, sammelt dort Punkte. Gewonnen hat, wer alles zu hat und nicht weniger Punkte als der Gegner.', tags: ['1 bis 4 Spieler', 'ca. 10 Min. pro Leg'] },
  atc: { titel: 'Around the Clock', legs: true, text: 'Der Reihe nach 1 bis 20 treffen, zum Schluss Bull. Wer zuerst durch ist, gewinnt.', tags: ['Auch allein', 'Training'] },
  shanghai: { titel: 'Shanghai', legs: true, text: 'Runde 1 zählt nur die 1, Runde 2 nur die 2 und so weiter. Single, Double und Triple zählen einfach, doppelt und dreifach. Single, Double und Triple der Zahl in einer Aufnahme = Shanghai, sofort gewonnen. Sonst gewinnt nach der letzten Runde die höchste Punktzahl.', tags: ['1 bis 8 Spieler'] },
  killer: { titel: 'Killer', legs: true, min: 2, text: 'Jeder bekommt eine Zahl. Wer seine eigene Double trifft, wird Killer. Ein Killer nimmt anderen mit deren Double ein Leben. Trifft ein Killer seine eigene Double, verliert er selbst eins. Der Letzte gewinnt.', tags: ['3 bis 8 Spieler ideal', 'Partyspiel'] },
  bobs27: { titel: "Bob's 27", text: 'Start mit 27 Punkten. Pro Runde ein Double, von D1 bis D20 und zum Schluss Bull. Jeder Treffer bringt den Wert des Doubles, keine Treffer ziehen ihn ab. Unter 0 ist man raus.', tags: ['Doppeltraining', 'Auch allein'] },
  121: { titel: '121', text: 'Checkout-Training: 121 mit höchstens 9 Darts auschecken (Double Out). Geschafft, geht es eine Zahl höher, sonst eine runter (nicht unter 121). Gewonnen hat, wer nach allen Versuchen am höchsten ausgecheckt hat.', tags: ['Checkout-Training', 'Auch allein'] },
};
const MODUS_REIHE = ['x01', 'cricket', 'atc', 'shanghai', 'killer', 'bobs27', '121'];
const MODUS_OPTIONEN = {
  cricket: ['variante', 'Variante', [['punkte', 'Mit Punkten'], ['ohne', 'Ohne Punkte'], ['cutthroat', 'Cut-Throat']], 'punkte'],
  atc: ['springen', 'Double/Triple springt weiter', [[false, 'Aus'], [true, 'An']], false],
  shanghai: ['runden', 'Runden', [[7, '7 Runden'], [20, '20 Runden']], 7],
  killer: ['leben', 'Leben', [[3, '3 Leben'], [5, '5 Leben']], 3],
  121: ['versuche', 'Versuche', [[5, '5'], [10, '10'], [20, '20']], 10],
};
const REST_LABEL = { cricket: 'Punkte', atc: 'Ziel', shanghai: 'Punkte', killer: 'Leben', bobs27: 'Punkte', 121: 'Rest' };
const SPIELERFARBE = ['var(--accent)', 'var(--amber)', '#7FB3E6', '#B98CFF', '#FF8A80', '#E6D37F', '#7FE6D0', '#E69ACB'];

// ------------------------------------------------------------ Setup-Teil
function modusSetupHtml(s) {
  const m = s.modus || 'x01';
  const chips = MODUS_REIHE.map((k) => chip('modus', k, m, MODI[k].titel)).join('');
  if (m === 'x01') return `<div class="gruppe"><div class="lab">Spielmodus</div><div class="chips">${chips}<button type="button" class="chip anl-hilfe" data-anleitung="${m}" aria-label="Spielanleitung">? So geht&#39;s</button></div></div>`;
  const info = MODI[m], o = MODUS_OPTIONEN[m];
  s.optionen = s.optionen || {};
  if (o && s.optionen[o[0]] === undefined) s.optionen[o[0]] = o[3];
  const opt = o ? `<div class="gruppe" style="gap:8px"><div class="lab">${o[1]}</div><div class="chips">${o[2].map(([w, t]) => chip('mopt', w, s.optionen[o[0]], t)).join('')}</div></div>` : '';
  const zuWenig = info.min && s.spieler.length < info.min;
  return `<div class="gruppe"><div class="lab">Spielmodus</div><div class="chips">${chips}<button type="button" class="chip anl-hilfe" data-anleitung="${m}" aria-label="Spielanleitung">? So geht&#39;s</button></div></div>
    <div class="modus-info"><div class="num modus-t">${esc(info.titel)}</div><div class="modus-x">${esc(info.text)}</div>
      <div class="chips" style="gap:8px">${info.tags.map((t) => `<span class="modus-tag">${esc(t)}</span>`).join('')}</div>${opt}
      ${zuWenig ? `<div style="color:var(--amber);font-size:14px">${esc(info.titel)} braucht mindestens ${info.min} Spieler.</div>` : ''}</div>`;
}
function modusSetupKlick(s, g, w) {
  if (g === 'modus') { s.modus = w; s.optionen = {}; if (w !== 'x01') s.einheit = 'legs'; if (w !== 'x01' && !MODI[w].legs) { s.anzahl = 1; } return true; }
  if (g === 'mopt') { const o = MODUS_OPTIONEN[s.modus]; s.optionen = s.optionen || {}; s.optionen[o[0]] = w === 'true' ? true : w === 'false' ? false : (isNaN(+w) ? w : +w); return true; }
  return false;
}

// ------------------------------------------------------------ TV
function markSvg(n, farbe, gr = 46) {
  if (!n) return '';
  const l1 = `<path d="M11 35 L35 11" stroke="${farbe}" stroke-width="5" stroke-linecap="round"/>`;
  const l2 = `<path d="M11 11 L35 35" stroke="${farbe}" stroke-width="5" stroke-linecap="round"/>`;
  const k = `<circle cx="23" cy="23" r="20" fill="none" stroke="${farbe}" stroke-width="4"/>`;
  return `<svg aria-label="${n === 1 ? 'ein Treffer' : n === 2 ? 'zwei Treffer' : 'zu'}" width="${gr}" height="${gr}" viewBox="0 0 46 46">${l1}${n >= 2 ? l2 : ''}${n >= 3 ? k : ''}</svg>`;
}
function sbKopf(g) {
  const n = g.spieler.length;
  const vs = n === 2 ? `<div class="sb-vs">${flagge(g.spieler[0].land, 30, 20)}<span>${esc(g.spieler[0].name)}</span><span class="vs">vs</span><span style="color:#C9D3CE">${esc(g.spieler[1].name)}</span>${flagge(g.spieler[1].land, 30, 20)}</div>` : '<div></div>';
  return `<div class="sb-kopf"><div style="display:flex;align-items:center;gap:12px">${LOGO}<div class="num" style="font-weight:800;font-size:24px;letter-spacing:4px">DART SCORER</div></div>${vs}
    <div style="display:flex;justify-content:flex-end;gap:10px">${Z.online ? '<div class="pill" style="font-size:14px;border-color:var(--accent);color:var(--accent)">● ONLINE</div>' : ''}<div class="pill" style="font-size:14px">${esc(g.format)}</div>${g.stand ? `<div class="pill stark" style="font-size:14px">${esc(g.stand)}</div>` : ''}<button type="button" class="knopf klein" id="sb-pause" style="min-height:36px;padding:0 14px;font-size:14px" aria-label="Pause">❚❚</button><button type="button" class="knopf klein" id="sb-menue" style="min-height:36px;padding:0 14px;font-size:14px">Menü</button></div></div>`;
}
function aufnahmeKarte(g) {
  const akt = g.spieler[g.dran];
  const kach = [0, 1, 2].map((k) => {
    const w = g.aufnahme[k], inf = (g.aufnahme_info || [])[k];
    const cls = w !== undefined ? 'f' : (k === g.aufnahme.length && !g.bust && !g.gewonnen ? 'a' : '');
    return `<div class="dk ${cls}" style="height:96px"><div class="w" style="font-size:44px">${w ?? '–'}</div><div class="l" style="letter-spacing:0;font-size:13px;color:${inf && inf.treffer ? 'var(--accent)' : 'var(--dim)'}">${inf ? esc(inf.info) : 'Dart ' + (k + 1)}</div></div>`;
  }).join('');
  return `<div class="card" style="padding:18px 20px;display:flex;flex-direction:column;gap:12px"><div class="lab">Aufnahme ${esc(akt.name)}</div><div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px">${kach}</div></div>`;
}
function modusTicker(g) {
  const t = (g.verlauf || []).slice().reverse().map((v) => `<span><b>${esc(v.name)}</b> ${esc(v.text || v.punkte)}</span>`).join('<span class="sl">/</span>');
  return `<div class="ticker"><span class="t">LETZTE AUFNAHMEN</span>${t || '<span>Noch keine Aufnahmen</span>'}</div>`;
}
const nameZeile = (p, i, g) => `<span class="num" style="font-weight:800;font-size:28px;letter-spacing:1px;text-transform:uppercase;color:${i === g.dran ? SPIELERFARBE[i % 8] : '#C9D3CE'}">${i === g.dran ? '▸ ' : ''}${esc(p.name)}</span>`;

function modusRendern() {
  const g = Z.spiel, m = g.modus;
  let haupt = '', rechts = '';
  if (m === 'cricket') [haupt, rechts] = cricketHtml(g);
  else if (m === 'atc') [haupt, rechts] = atcHtml(g);
  else if (m === 'shanghai') [haupt, rechts] = shanghaiHtml(g);
  else if (m === 'killer') [haupt, rechts] = killerHtml(g);
  else if (m === 'bobs27') [haupt, rechts] = bobsHtml(g);
  else if (m === '121') [haupt, rechts] = h121Html(g);
  const banner = Z.banner ? `<div class="banner"><b>${esc(Z.banner.text)}</b><span>Leertaste = weiter · E = eintragen</span></div>` : '';
  $app.innerHTML = `<div class="buehne-rahmen"><div class="sb">${sbKopf(g)}
    <div style="display:flex;gap:24px;flex:1 1 auto;min-height:0;padding-bottom:70px">
      <div style="flex:1 1 auto;min-width:0;display:flex;flex-direction:column;gap:12px">${haupt}</div>
      <div style="flex:0 0 420px;display:flex;flex-direction:column;gap:14px">${aufnahmeKarte(g)}${rechts}${banner}</div>
    </div>${modusTicker(g)}
    <div class="sb-hinweis">${esc(Z.kamera)} · Handy: ${esc(Z.remote_url)}</div></div></div>`;
  skalieren();
  document.getElementById('sb-menue').onclick = verlassenDialog;
  document.getElementById('sb-pause').onclick = () => aktion('pause', { an: true });
  pauseZeigen();
}

// ---------- Cricket
function cricketHtml(g) {
  const a = g.ansicht, n = g.spieler.length, felder = a.felder;
  const getroffen = new Set(g.aufnahme.map((l) => l === 'BULL' || l === '25' ? '25' : String(l).replace(/^[TD]/, '')));
  const zwei = n === 2;
  const sp = zwei ? '1fr 150px 1fr' : `130px repeat(${n},minmax(0,1fr))`;
  const zelle = (i, f) => `<div class="cr-m">${markSvg(g.spieler[i].ansicht.marks[f], SPIELERFARBE[i % 8], n > 3 ? 38 : 46)}</div>`;
  const feldZelle = (f) => `<div class="cr-f${a.zu_alle.includes(String(f)) ? ' zu' : ''}">${f === 25 ? 'BULL' : f}</div>`;
  const kopfSp = (i) => `<div style="display:flex;flex-direction:column;align-items:center;gap:2px">${nameZeile(g.spieler[i], i, g)}<span class="num" style="font-weight:800;font-size:${n > 3 ? 48 : 64}px;line-height:1;color:${i === g.dran ? SPIELERFARBE[i % 8] : 'var(--text)'}">${a.variante === 'ohne' ? '' : g.spieler[i].ansicht.punkte}</span>${zwei || n <= 4 ? `<span style="font-size:13px;color:var(--muted)">Legs ${g.spieler[i].legs} · MPR ${g.spieler[i].mpr.toFixed(2)}</span>` : ''}</div>`;
  const kopf = zwei ? `${kopfSp(0)}<div class="lab" style="text-align:center;align-self:end">${a.variante === 'ohne' ? '' : 'Punkte'}</div>${kopfSp(1)}` : `<div></div>${g.spieler.map((_, i) => kopfSp(i)).join('')}`;
  const zeilen = felder.map((f) => `<div class="cr-z${getroffen.has(String(f)) ? ' neu' : ''}" style="grid-template-columns:${sp}">${zwei ? zelle(0, f) + feldZelle(f) + zelle(1, f) : feldZelle(f) + g.spieler.map((_, i) => zelle(i, f)).join('')}</div>`).join('');
  const haupt = `<div class="card" style="padding:4px 24px 10px;flex:1 1 auto;display:flex;flex-direction:column"><div style="display:grid;grid-template-columns:${sp};padding:14px 0 10px;align-items:end">${kopf}</div>${zeilen}</div>`;
  const rechts = `<div class="card" style="padding:16px 20px;display:flex;flex-direction:column;gap:10px"><div class="lab">Legende</div>
    <div style="display:flex;gap:18px;align-items:center;font-size:15px;color:#C9D3CE"><span style="display:flex;align-items:center;gap:6px">${markSvg(1, '#C9D3CE', 26)} 1 Treffer</span><span style="display:flex;align-items:center;gap:6px">${markSvg(2, '#C9D3CE', 26)} 2</span><span style="display:flex;align-items:center;gap:6px">${markSvg(3, '#C9D3CE', 26)} zu</span></div>
    <div style="font-size:14px;color:var(--muted);line-height:1.5">${a.variante === 'cutthroat' ? 'Cut-Throat: Punkte gehen an die Gegner, die das Feld noch offen haben. Wenig Punkte sind gut.' : a.variante === 'ohne' ? 'Ohne Punkte: Wer zuerst alles zu hat, gewinnt.' : 'Felder, die beide zu haben, sind grau durchgestrichen.'}</div></div>`;
  return [haupt, rechts];
}

// ---------- Around the Clock
function atcHtml(g) {
  const n = g.spieler.length, kompakt = n > 3;
  const karten = g.spieler.map((p, i) => {
    const z = p.ansicht.ziel;
    const kaest = Array.from({ length: 21 }, (_, k) => {
      const f = k + 1, cls = f < z ? 'ok' : f === z ? (i === g.dran ? 'jetzt' : 'e') : 'of';
      return `<div class="zf ${cls}${f === 21 ? ' bull' : ''}">${f === 21 ? 'BULL' : f}</div>`;
    }).join('');
    const quote = p.darts ? Math.round(100 * p.treffer / p.darts) : 0;
    return `<div class="card zk${i === g.dran ? ' an' : ''}" style="--f:${SPIELERFARBE[i % 8]}">
      <div style="display:flex;justify-content:space-between;align-items:center">${nameZeile(p, i, g)}<span style="font-size:14px;color:var(--muted)">${Math.min(z - 1, 21)} von 21 · Trefferquote ${quote} %${g.ziel_legs > 1 ? ' · Legs ' + p.legs : ''}</span></div>
      <div style="display:flex;align-items:center;gap:24px">${kompakt ? '' : `<div style="display:flex;flex-direction:column;align-items:center;width:130px"><span class="lab" style="font-size:11px">Ziel</span><span class="num" style="font-weight:800;font-size:${z >= 21 ? 64 : 104}px;line-height:1;color:${i === g.dran ? SPIELERFARBE[i % 8] : 'var(--text)'}">${z >= 21 ? 'BULL' : z}</span></div>`}
      <div class="zfelder${kompakt ? ' klein' : ''}">${kaest}</div></div></div>`;
  }).join('');
  const rechts = `<div class="card" style="padding:16px 20px;font-size:14px;color:var(--muted);line-height:1.5">${g.ansicht.springen ? 'Springen ist an: Double = 2 Felder weiter, Triple = 3.' : 'Jedes Feld der Zahl zählt, egal ob Single, Double oder Triple.'}</div>`;
  return [karten, rechts];
}

// ---------- Shanghai
function shanghaiHtml(g) {
  const a = g.ansicht;
  const runden = Array.from({ length: Math.max(a.runden, a.runde > 20 ? 20 : a.runde) }, (_, k) => k + 1);
  const kopf = `<div class="card" style="padding:16px 24px;display:flex;align-items:center;gap:24px"><div style="display:flex;flex-direction:column"><span class="lab">${a.verlaengerung ? 'Verlängerung' : `Runde ${a.runde} von ${a.runden}`}</span><span class="num" style="font-weight:800;font-size:22px;color:var(--muted)">Nur die ${a.ziel} zählt</span></div>
    <span class="num" style="font-weight:800;font-size:96px;line-height:1;color:var(--accent);margin-left:auto">${a.ziel}</span></div>`;
  const zeilen = g.spieler.map((p, i) => `<div class="card zk${i === g.dran ? ' an' : ''}" style="--f:${SPIELERFARBE[i % 8]};flex-direction:row;align-items:center;justify-content:space-between">
      <div style="display:flex;flex-direction:column;gap:6px">${nameZeile(p, i, g)}<span style="font-size:14px;color:var(--muted)">Trefferquote ${p.darts ? Math.round(100 * p.treffer / p.darts) : 0} %${g.ziel_legs > 1 ? ' · Legs ' + p.legs : ''}</span></div>
      <span class="num" style="font-weight:800;font-size:${g.spieler.length > 4 ? 52 : 80}px;line-height:1">${p.ansicht.punkte}</span></div>`).join('');
  const rechts = `<div class="card" style="padding:16px 20px;display:flex;flex-direction:column;gap:10px"><div class="lab">Runden</div><div class="zfelder klein">${runden.map((r) => `<div class="zf ${r < a.runde ? 'ok' : r === a.runde ? 'jetzt' : 'of'}">${r}</div>`).join('')}</div>
    <div style="font-size:14px;color:var(--muted);line-height:1.5">Single, Double und Triple der ${a.ziel} in einer Aufnahme = Shanghai, sofort gewonnen.</div></div>`;
  return [kopf + zeilen, rechts];
}

// ---------- Killer
function killerHtml(g) {
  const L = g.ansicht.leben;
  const karten = g.spieler.map((p, i) => {
    const a = p.ansicht;
    const leben = Array.from({ length: L }, (_, k) => `<span class="lb${k < a.leben ? ' an' : ''}"></span>`).join('');
    return `<div class="card kk${i === g.dran ? ' an' : ''}${a.raus ? ' raus' : ''}" style="--f:${SPIELERFARBE[i % 8]}">
      <div style="display:flex;flex-direction:column;align-items:flex-start;gap:8px;min-height:72px">${nameZeile(p, i, g)}${a.killer && !a.raus ? '<span class="killer">KILLER</span>' : `<span style="font-size:13px;color:var(--muted)">${a.raus ? 'raus' : 'noch kein Killer'}</span>`}</div>
      <div class="num" style="font-weight:800;font-size:${g.spieler.length > 4 ? 64 : 96}px;line-height:1;${a.raus ? 'text-decoration:line-through;' : ''}color:${i === g.dran ? SPIELERFARBE[i % 8] : 'var(--text)'}">${a.zahl}</div>
      <div style="font-size:14px;color:var(--muted)">Double ${a.zahl}${g.ziel_legs > 1 ? ' · Legs ' + p.legs : ''}</div>
      <div style="display:flex;gap:8px;margin-top:auto">${leben}</div></div>`;
  }).join('');
  const haupt = `<div style="display:grid;grid-template-columns:repeat(${Math.min(4, g.spieler.length)},minmax(0,1fr));gap:14px;align-items:start">${karten}</div>`;
  const rechts = `<div class="card" style="padding:16px 20px;font-size:14px;color:#C9D3CE;line-height:1.55"><div class="lab" style="margin-bottom:8px">So geht's</div>Erst die eigene Double treffen, dann ist man Killer. Ein Killer nimmt anderen mit deren Double ein Leben. Die eigene Double kostet einen Killer selbst ein Leben.</div>`;
  return [haupt, rechts];
}

// ---------- Bob's 27
function bobsHtml(g) {
  const kompakt = g.spieler.length > 3;
  const karten = g.spieler.map((p, i) => {
    const a = p.ansicht;
    const kaest = Array.from({ length: 21 }, (_, k) => {
      const f = k + 1, h = a.hits[k];
      const cls = h === undefined ? (f === a.pos && !a.aus ? (i === g.dran ? 'jetzt' : 'e') : 'of') : (h > 0 ? 'ok' : 'miss');
      return `<div class="zf ${cls}${f === 21 ? ' bull' : ''}">${f === 21 ? 'BULL' : 'D' + f}${h > 1 ? '<sup>×' + h + '</sup>' : ''}</div>`;
    }).join('');
    return `<div class="card zk${i === g.dran ? ' an' : ''}${a.aus ? ' raus' : ''}" style="--f:${SPIELERFARBE[i % 8]}">
      <div style="display:flex;justify-content:space-between;align-items:center">${nameZeile(p, i, g)}<span style="font-size:14px;color:${a.aus ? '#FF8A80' : 'var(--muted)'}">${a.aus ? 'unter 0 · raus' : a.fertig ? 'fertig' : 'Ziel ' + a.ziel} · Doppelquote ${p.darts ? Math.round(100 * p.treffer / p.darts) : 0} %</span></div>
      <div style="display:flex;align-items:center;gap:24px">${kompakt ? '' : `<div style="display:flex;flex-direction:column;align-items:center;width:130px"><span class="lab" style="font-size:11px">Punkte</span><span class="num" style="font-weight:800;font-size:88px;line-height:1;color:${a.score < 0 ? '#FF8A80' : i === g.dran ? SPIELERFARBE[i % 8] : 'var(--text)'}">${a.score}</span></div>`}
      <div class="zfelder${kompakt ? ' klein' : ''}">${kaest}</div>${kompakt ? `<span class="num" style="font-weight:800;font-size:48px;margin-left:auto">${a.score}</span>` : ''}</div></div>`;
  }).join('');
  const akt = g.spieler[g.dran].ansicht;
  const rechts = `<div class="sb-co"><div class="lab" style="color:var(--amber)">Jetzt</div><div class="num" style="font-weight:800;font-size:64px;line-height:1;color:var(--amber)">${esc(akt.ziel)}</div><div style="font-size:14px;color:#D9C9A6">Treffer +${akt.pos === 21 ? 50 : 2 * akt.pos} · kein Treffer −${akt.pos === 21 ? 50 : 2 * akt.pos}</div></div>`;
  return [karten, rechts];
}

// ---------- 121
function h121Html(g) {
  const zeilen = g.spieler.map((p, i) => {
    const a = p.ansicht;
    return `<div class="card zk${i === g.dran ? ' an' : ''}" style="--f:${SPIELERFARBE[i % 8]};flex-direction:row;align-items:center;gap:24px">
      <div style="display:flex;flex-direction:column;gap:6px;flex:1;min-width:0">${nameZeile(p, i, g)}<span style="font-size:15px;color:var(--muted)">Versuch ${a.versuch} von ${a.versuche} · geschafft ${a.erfolge} · höchstes Ziel ${a.hoechstes || '–'}</span></div>
      <div style="display:flex;flex-direction:column;align-items:center"><span class="lab" style="font-size:11px">Ziel</span><span class="num" style="font-weight:800;font-size:40px;line-height:1">${a.ziel}</span></div>
      <div style="display:flex;flex-direction:column;align-items:center"><span class="lab" style="font-size:11px">Darts übrig</span><span class="num" style="font-weight:800;font-size:40px;line-height:1">${a.darts_uebrig}</span></div>
      <span class="num" style="font-weight:800;font-size:${g.spieler.length > 3 ? 72 : 120}px;line-height:1;min-width:190px;text-align:right;color:${i === g.dran ? SPIELERFARBE[i % 8] : 'var(--text)'}">${p.rest}</span></div>`;
  }).join('');
  const fc = (t) => `<div class="fc ${t[0] === 'T' ? 't' : (t[0] === 'D' || t === 'BULL' ? 'd' : '')}">${esc(t)}</div>`;
  const rechts = g.bust ? `<div class="sb-co bust"><div class="lab" style="color:#FF8A80">No Score</div><div class="num" style="font-weight:800;font-size:40px;color:#FF8A80">Überworfen</div></div>`
    : g.checkout ? `<div class="sb-co"><div class="lab" style="color:var(--amber)">Checkout · ${g.spieler[g.dran].rest}</div><div class="fchips">${g.checkout.map(fc).join('')}</div></div>`
      : `<div class="sb-co leer"><div class="lab">Checkout</div><div style="font-size:16px;color:var(--muted)">${g.aufnahme.length >= 3 ? 'Darts ziehen' : 'Mit diesen Darts noch kein Finish'}</div></div>`;
  return [zeilen, rechts];
}

// ------------------------------------------------------------ Ende-Bildschirm (Tabelle aus den Zeilen des Modus)
function modusTabelle(st) {
  const n = st[0].zeilen.length;
  return Array.from({ length: n }, (_, k) => {
    const lab = st[0].zeilen[k].lab, best = st[0].zeilen[k].best;
    const vals = st.map((p) => p.zeilen[k].wert);
    const ziel = best === 'max' ? Math.max(...vals) : best === 'min' ? Math.min(...vals) : null;
    return `<tr><td>${esc(lab)}</td>${st.map((p) => `<td class="${st.length > 1 && ziel !== null && p.zeilen[k].wert === ziel ? 'best' : ''}">${esc(p.zeilen[k].text)}</td>`).join('')}</tr>`;
  }).join('');
}
