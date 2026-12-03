// Online-Duell: Lobby (erstellen / beitreten) und die Spielansicht "Bei dir" / "Online".
'use strict';
let onCfg = null, onCode = '', letzteReaktion = null;
const REAKTIONEN = ['Gut geworfen', 'Glück gehabt', 'Wahnsinn!', '🎯', '🔥', '😅'];

function onlineLobbyStart() {
  const p = profilListe[0];
  onCfg = onCfg || { ich: { name: p ? p.name : '', spitzname: p ? p.spitzname || '' : '', land: p ? p.land || 'GER' : 'GER' },
    einstellungen: { modus: 'x01', start: 501, anzahl: 5, beginn: 'ausbullen' } };
  profileLaden().then(() => { if (!onCfg.ich.name && profilListe[0]) { onCfg.ich.name = profilListe[0].name; onCfg.ich.land = profilListe[0].land || 'GER'; if (Z && Z.bildschirm === 'online' && !Z.online) onlineLobbyRendern(); } });
}
function onlineEinstText(e) {
  return (e.modus === 'cricket' ? 'Cricket' : e.start + ' · Double Out') + ' · Best of ' + e.anzahl + ' Legs · ' + (e.beginn === 'ausbullen' ? 'Ausbullen' : 'Gastgeber beginnt');
}
function onlineLobbyRendern() {
  if (!onCfg) onlineLobbyStart();
  const o = Z.online, c = onCfg, e = c.einstellungen;
  const info = `<div class="card on-info"><div class="lab">Gut zu wissen</div>
    <div>Beide brauchen nur Internet, kein Konto. Übertragen werden nur die Würfe, keine Bilder.</div>
    <div>Video und Ton am besten nebenbei per WhatsApp- oder FaceTime-Anruf, Handy neben das Board stellen.</div>
    <div>Ansagen, Walk-ons und MC laufen auf jedem Rechner selbst – also auch Eriks Walk-on bei dir, wenn der Song in deiner Playlist ist.</div>
    <div>Bricht die Verbindung ab, geht es nach dem Neuverbinden an derselben Stelle weiter.</div></div>`;
  let links, rechts;
  if (!o) {
    const spielerChips = profilListe.slice(0, 8).map((p) => `<button type="button" class="chip${p.name === c.ich.name ? ' an' : ''}" data-op="${esc(p.name)}">${esc(p.name)}</button>`).join('');
    links = `<div class="card on-karte an"><div class="lab" style="color:var(--accent)">Duell erstellen</div>
      <div class="gruppe" style="gap:8px"><div class="lab">Spielmodus</div><div class="chips">${chip('oe-modus', 'x01-501', e.modus === 'x01' ? 'x01-' + e.start : 'cricket', '501')}${chip('oe-modus', 'x01-301', e.modus === 'x01' ? 'x01-' + e.start : 'cricket', '301')}${chip('oe-modus', 'cricket', e.modus === 'x01' ? 'x01-' + e.start : 'cricket', 'Cricket')}</div></div>
      <div class="gruppe" style="gap:8px"><div class="lab">Format</div><div class="chips">${[3, 5, 7, 9].map((n) => chip('oe-anzahl', n, e.anzahl, 'Best of ' + n)).join('')}</div></div>
      <div class="gruppe" style="gap:8px"><div class="lab">Wer beginnt</div><div class="chips">${chip('oe-beginn', 'ausbullen', e.beginn, 'Ausbullen')}${chip('oe-beginn', 'reihenfolge', e.beginn, 'Ich')}</div></div>
      <div style="font-size:15px;color:var(--muted)">Danach bekommst du einen Code, den du deinem Gegner schickst.</div>
      <button type="button" class="knopf haupt" id="on-erstellen" style="width:100%;margin-top:auto">Code erzeugen</button></div>`;
    rechts = `<div class="card on-karte"><div class="lab">Duell beitreten</div><div style="font-size:16px;color:#C9D3CE">Code vom Gegner eingeben:</div>
      <div style="display:flex;gap:10px"><input id="on-code" class="on-code" inputmode="numeric" maxlength="9" placeholder="DART-____" value="${esc(onCode)}" autocomplete="off"><button type="button" class="knopf haupt" id="on-beitreten" style="min-height:64px;padding:0 22px;font-size:20px">Beitreten</button></div></div>${info}`;
    $app.innerHTML = `<div class="seite"><div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab">Jeder an seinem eigenen Board, der Spielstand läuft live bei beiden</div><div class="titel">Online-Duell</div></div><button type="button" class="knopf" id="on-menue">← Menü</button></div>
      <div class="card" style="padding:16px 22px;display:flex;align-items:center;gap:14px;flex-wrap:wrap"><span class="lab">Du spielst als</span><div class="chips">${spielerChips}</div>
        <input id="on-name" class="on-name" value="${esc(c.ich.name)}" maxlength="16" placeholder="Name" autocomplete="off"></div>
      <div class="on-raster"><div>${links}</div><div style="display:flex;flex-direction:column;gap:20px">${rechts}</div></div></div>`;
    $app.querySelectorAll('[data-op]').forEach((el) => el.onclick = () => { const p = profilListe.find((x) => x.name === el.dataset.op); c.ich = { name: p.name, spitzname: p.spitzname || '', land: p.land || 'GER' }; onlineLobbyRendern(); });
    document.getElementById('on-name').oninput = (ev) => { c.ich = { name: ev.target.value, spitzname: '', land: c.ich.land || 'GER' }; };
    $app.querySelectorAll('[data-g^="oe-"]').forEach((el) => el.onclick = () => {
      const g = el.dataset.g, w = el.dataset.w;
      if (g === 'oe-modus') { if (w === 'cricket') e.modus = 'cricket'; else { e.modus = 'x01'; e.start = +w.split('-')[1]; } }
      else if (g === 'oe-anzahl') e.anzahl = +w; else if (g === 'oe-beginn') e.beginn = w;
      onlineLobbyRendern();
    });
    const code = document.getElementById('on-code');
    code.oninput = () => { onCode = code.value; };
    code.onkeydown = (ev) => { if (ev.key === 'Enter') document.getElementById('on-beitreten').click(); };
    document.getElementById('on-erstellen').onclick = () => { if (!(c.ich.name || '').trim()) return document.getElementById('on-name').focus(); aktion('online_erstellen', c); };
    document.getElementById('on-beitreten').onclick = () => {
      if (!(c.ich.name || '').trim()) return document.getElementById('on-name').focus();
      if ((onCode.match(/\d/g) || []).length < 4) return code.focus();
      aktion('online_beitreten', { code: onCode, ich: c.ich });
    };
    document.getElementById('on-menue').onclick = () => aktion('menue');
    return;
  }
  const g = o.gegner, host = o.rolle === 'host';
  const punkt = (farbe) => `<span style="width:12px;height:12px;border-radius:50%;background:${farbe};flex:0 0 auto"></span>`;
  const st = { verbinde: 'Verbinde mit dem Online-Dienst …', wartet: host ? 'Warte auf Gegner …' : 'Suche das Duell …', bereit: 'Verbunden', spiel: 'Spiel läuft', getrennt: 'Verbindung weg – verbinde neu …', verlassen: 'Gegner hat das Duell verlassen', fehler: o.fehler || 'Fehler' }[o.status] || o.status;
  const zeileIch = `<div class="on-sp">${punkt(o.status === 'fehler' || o.status === 'getrennt' ? '#FF8A80' : 'var(--accent)')}<span style="font-weight:600">${esc(o.ich_info.name)}</span><span style="color:var(--muted);font-size:14px">${host ? 'Gastgeber' : 'Gast'} · bereit</span></div>`;
  const zeileGegner = g ? `<div class="on-sp">${punkt(o.verbunden ? 'var(--accent)' : 'var(--amber)')}<span style="font-weight:600">${esc(g.name)}</span><span style="color:var(--muted);font-size:14px">${o.status === 'verlassen' ? 'hat verlassen' : o.verbunden ? 'verbunden' + (o.rtt !== null ? ' · ' + o.rtt + ' ms' : '') : 'keine Verbindung'}</span></div>`
    : `<div class="on-sp" style="border-style:dashed">${punkt('var(--amber)')}<span style="color:var(--muted)">${esc(st)}</span></div>`;
  const wa = 'https://wa.me/?text=' + encodeURIComponent(`Online-Darts? Code: DART-${o.code} (Dart-Scorer → Online-Duell → Beitreten)`);
  links = `<div class="card on-karte an"><div class="lab" style="color:var(--accent)">${host ? 'Duell erstellt' : 'Duell beitreten'}</div>
    ${host ? `<div style="font-size:17px;color:#C9D3CE">Schick ${g ? esc(g.name) : 'deinem Gegner'} diesen Code, zum Beispiel per WhatsApp:</div>` : `<div style="font-size:17px;color:#C9D3CE">${g ? 'Verbunden mit ' + esc(g.name) + '. Warte, bis ' + esc(g.name) + ' das Spiel startet.' : esc(st)}</div>`}
    <div class="num on-gross">DART-${esc(o.code)}</div>
    ${host ? `<div style="display:flex;gap:10px;flex-wrap:wrap"><button type="button" class="knopf klein" id="on-kopie">Code kopieren</button><a class="knopf klein" href="${wa}" target="_blank" rel="noopener">Per WhatsApp teilen</a></div>` : ''}
    <div style="padding-top:14px;border-top:1px solid var(--line);font-size:15px"><span class="lab" style="font-size:11px">Spiel</span><div style="font-weight:600;margin-top:4px">${esc(onlineEinstText(o.einstellungen || {}))}</div></div>
    <div style="display:flex;flex-direction:column;gap:10px;margin-top:auto">${zeileIch}${zeileGegner}</div>
    ${o.status === 'fehler' ? `<div style="color:#FF8A80;font-size:14px">${esc(o.fehler || '')}</div>` : ''}
    ${host ? `<button type="button" class="knopf haupt" id="on-start" style="width:100%" ${g && o.verbunden ? '' : 'disabled'}>${o.laeuft ? 'Neues Spiel starten' : 'Spiel starten'}</button>` : ''}
    ${o.laeuft && Z.spiel ? '<button type="button" class="knopf" id="on-zurueck" style="width:100%">Zurück zum Spiel</button>' : ''}</div>`;
  $app.innerHTML = `<div class="seite"><div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab">Jeder an seinem eigenen Board, der Spielstand läuft live bei beiden</div><div class="titel">Online-Duell</div></div><button type="button" class="knopf" id="on-weg" style="border-color:#FF8A80;color:#FF8A80">Duell verlassen</button></div>
    <div class="on-raster"><div>${links}</div><div style="display:flex;flex-direction:column;gap:20px">${info}</div></div></div>`;
  const b = (id, f) => { const el = document.getElementById(id); if (el) el.onclick = f; };
  b('on-weg', () => aktion('online_verlassen'));
  b('on-start', () => aktion('online_starten'));
  b('on-kopie', () => { try { navigator.clipboard.writeText('DART-' + o.code); document.getElementById('on-kopie').textContent = 'Kopiert ✓'; } catch (err) { /* egal */ } });
}

// ------------------------------------------------------------ Spielansicht
function onlineRendern() {
  const g = Z.spiel, o = Z.online, ich = o.ich, du = 1 - ich;
  const verb = o.status === 'verlassen' ? ['#FF8A80', 'Gegner hat das Duell verlassen'] : !o.verbunden ? ['#FF8A80', 'Verbindung weg – warte …'] : [o.rtt !== null && o.rtt > 400 ? 'var(--amber)' : 'var(--accent)', 'Verbindung gut' + (o.rtt !== null ? ' · ' + o.rtt + ' ms' : '')];
  const legs = g.spieler.map((p) => p.legs);
  const letzte = (name) => { const v = (g.leg_verlauf || []).filter((x) => x.name === name); return v.length ? v[v.length - 1] : null; };
  const kachel = (w, aktiv, farbe) => `<div class="on-d" style="${w ? `background:${farbe === 'amber' ? '#2A2213' : 'var(--panel2)'};color:${farbe === 'amber' ? 'var(--amber)' : 'var(--text)'}` : aktiv ? 'border:1px dashed #5E6E66;color:#5E6E66;font-family:var(--sans);font-size:22px;font-weight:500' : 'border:1px dashed var(--line)'}">${w ? esc(w) : aktiv ? '…' : ''}</div>`;
  const fc = (t) => `<div class="fc ${t[0] === 'T' ? 't' : (t[0] === 'D' || t === 'BULL' ? 'd' : '')}">${esc(t)}</div>`;
  const karte = (i) => {
    const p = g.spieler[i], dran = g.dran === i, lokal = i === ich, farbe = lokal ? 'var(--accent)' : 'var(--amber)';
    const lv = letzte(p.name);
    const darts = dran ? g.aufnahme : (lv ? lv.darts : []);
    const tiles = [0, 1, 2].map((k) => kachel(darts[k], dran && k === g.aufnahme.length, lokal ? 'gruen' : 'amber')).join('');
    let unten;
    if (dran && g.bust) unten = `<div class="sb-co bust" style="padding:12px 18px"><div class="num" style="font-weight:800;font-size:30px;color:#FF8A80">No Score</div></div>`;
    else if (dran && g.checkout) unten = `<div class="on-co"><span class="lab" style="color:var(--amber);font-size:12px">Checkout</span><div class="fchips">${g.checkout.map(fc).join('')}</div></div>`;
    else if (dran) unten = `<div class="on-hin">${lokal ? 'Du bist dran' : esc(p.name) + ' wirft gerade …'}</div>`;
    else unten = `<div class="on-hin">${lokal ? 'Warte auf ' + esc(g.spieler[du].name) + ' · Darts ziehen und durchatmen' : esc(p.name) + ' ist gleich wieder dran'}</div>`;
    const mini = (l, w) => `<div style="display:flex;flex-direction:column;gap:2px"><span class="lab" style="font-size:11px">${l}</span><span class="num" style="font-weight:800;font-size:32px;line-height:1">${w}</span></div>`;
    const werte = g.modus === 'cricket' ? mini('MPR', zahlDe(p.mpr, 2)) + mini('Marks', p.marks) : mini('180er', p.n180) + mini('140+', p.n140) + mini('Checkout', p.darts_auf_doppel ? Math.round(p.checkout_quote) + ' %' : '–') + mini('Bestes Leg', p.bestes_leg || '–');
    return `<div class="card on-sk${dran ? ' an' : ''}" style="--f:${farbe}">
      <div style="display:flex;justify-content:space-between;align-items:center"><div style="display:flex;flex-direction:column"><span style="font-size:26px;font-weight:700;color:${dran ? farbe : 'var(--text)'}">${dran ? '▸ ' : ''}${esc(p.name)}</span><span class="lab" style="font-size:12px">${lokal ? 'Bei dir' : 'Online' + (dran ? ' · wirft gerade' : '')}</span></div><span style="font-size:15px;color:var(--muted)">Ø ${zahlDe(p.avg, 1)}</span></div>
      <div class="num" style="font-weight:800;font-size:${g.modus === 'cricket' ? 150 : 190}px;line-height:.9;text-align:center;color:${dran ? farbe : 'var(--text)'}">${p.rest}</div>
      <div style="display:flex;flex-direction:column;gap:8px"><span class="lab" style="font-size:11px">${dran ? 'Live' : 'Letzte Aufnahme'}</span><div style="display:flex;gap:10px">${tiles}</div></div>
      <div style="display:flex;justify-content:space-between;gap:12px;padding:14px 4px 0;border-top:1px solid var(--line)">${werte}</div>
      <div style="margin-top:auto">${unten}</div></div>`;
  };
  const verlauf = [];
  const vA = (g.leg_verlauf || []).filter((x) => x.name === g.spieler[ich].name), vB = (g.leg_verlauf || []).filter((x) => x.name === g.spieler[du].name);
  for (let k = Math.max(0, Math.max(vA.length, vB.length) - 7); k < Math.max(vA.length, vB.length); k++) verlauf.push(`<span>${vA[k] ? (vA[k].bust ? 'Bust' : vA[k].punkte) : ''}</span><span style="color:var(--amber)">${vB[k] ? (vB[k].bust ? 'Bust' : vB[k].punkte) : ''}</span>`);
  $app.innerHTML = `<div class="buehne-rahmen"><div class="sb" style="gap:16px">
    <div class="sb-kopf" style="grid-template-columns:1fr auto"><div style="display:flex;align-items:center;gap:16px"><span class="pill" style="border-color:var(--accent);color:var(--accent);font-weight:700;font-size:13px;letter-spacing:2px">● ONLINE</span><span class="num" style="font-weight:800;font-size:30px;letter-spacing:1px;text-transform:uppercase">${esc(g.spieler[ich].name)} vs ${esc(g.spieler[du].name)} <span style="color:var(--dim)">· ${esc(g.format)}</span></span></div>
      <div style="display:flex;align-items:center;gap:12px"><span style="display:flex;align-items:center;gap:8px;font-size:14px;color:var(--muted)"><span style="width:10px;height:10px;border-radius:50%;background:${verb[0]}"></span>${verb[1]}</span><button type="button" class="knopf klein" id="sb-pause" style="min-height:36px;padding:0 14px;font-size:14px" aria-label="Pause">❚❚</button><button type="button" class="knopf klein" id="sb-menue" style="min-height:36px;padding:0 14px;font-size:14px">Menü</button></div></div>
    <div style="display:flex;justify-content:center;align-items:center;gap:28px;margin:-6px 0"><span class="num" style="font-weight:800;font-size:52px;color:var(--accent)">${legs[ich]}</span><span class="lab">Legs</span><span class="num" style="font-weight:800;font-size:52px;color:var(--amber)">${legs[du]}</span></div>
    <div style="display:flex;gap:22px;flex:1 1 auto;min-height:0;padding-bottom:20px">
      ${karte(ich)}${karte(du)}
      <div style="flex:0 0 290px;display:flex;flex-direction:column;gap:14px">
        <div class="card" style="padding:18px;display:flex;flex-direction:column;gap:10px"><span class="lab" style="font-size:12px">Verlauf dieses Leg</span><div class="on-verlauf">${verlauf.join('') || '<span style="color:var(--dim);grid-column:1 / -1;font-family:var(--sans);font-size:14px;font-weight:400">noch nichts</span>'}</div></div>
        <div class="card" style="padding:18px;display:flex;flex-direction:column;gap:10px"><span class="lab" style="font-size:12px">Reaktion schicken</span><div class="chips" style="gap:8px">${REAKTIONEN.map((r) => `<button type="button" class="chip" data-re="${esc(r)}" style="min-height:38px;padding:0 12px;font-size:14px">${esc(r)}</button>`).join('')}</div><span style="font-size:13px;color:var(--dim)">Erscheint kurz bei ${esc(g.spieler[du].name)} auf dem Bildschirm</span></div>
        ${Z.banner ? `<div class="banner"><b>${esc(Z.banner.text)}</b></div>` : ''}
        <div class="card" style="margin-top:auto;padding:14px 16px;background:var(--bg);font-size:13px;color:var(--muted);line-height:1.5">Korrigiert einer einen Wurf (Handy oder E), sieht der andere die Änderung sofort.</div>
      </div></div></div></div>`;
  skalieren();
  document.getElementById('sb-menue').onclick = verlassenDialog;
  document.getElementById('sb-pause').onclick = () => aktion('pause', { an: true });
  $app.querySelectorAll('[data-re]').forEach((el) => el.onclick = () => { aktion('online_reaktion', { text: el.dataset.re }); el.classList.add('an'); setTimeout(() => el.classList.remove('an'), 600); });
  pauseZeigen();
}
function reaktionZeigen() {
  const r = Z && Z.online && Z.online.reaktion;
  if (!r || r.id === letzteReaktion) return;
  const erst = letzteReaktion === null;
  letzteReaktion = r.id;
  if (erst && Date.now() / 1000 - r.id > 5) return;
  let el = document.getElementById('reaktion');
  if (!el) { el = document.createElement('div'); el.id = 'reaktion'; el.setAttribute('role', 'status'); document.body.appendChild(el); }
  el.innerHTML = `<b>${esc(r.name)}</b> ${esc(r.text)}`;
  el.className = 'zeigen';
  clearTimeout(el._t); el._t = setTimeout(() => { el.className = ''; }, 4000);
}
