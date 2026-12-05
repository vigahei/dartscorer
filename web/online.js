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
  const mini = (l, w) => `<div style="display:flex;flex-direction:column;gap:2px"><span class="lab" style="font-size:11px">${l}</span><span class="num" style="font-weight:800;font-size:26px;line-height:1">${w}</span></div>`;
  const karte = (i) => {
    const p = g.spieler[i], dran = g.dran === i, lokal = i === ich, farbe = lokal ? 'var(--accent)' : 'var(--amber)';
    const werte = g.modus === 'cricket' ? mini('MPR', zahlDe(p.mpr, 2)) + mini('Marks', p.marks) : mini('Ø', zahlDe(p.avg, 1)) + mini('180er', p.n180) + mini('Checkout', p.darts_auf_doppel ? Math.round(p.checkout_quote) + ' %' : '–');
    return `<div class="card on-k${dran ? ' an' : ''}" style="--f:${farbe}">
      <div style="display:flex;flex-direction:column;gap:6px;min-width:0"><span class="lab" style="font-size:12px;color:${farbe}">${lokal ? 'Bei dir' : 'Online'}${dran ? ' · wirft gerade' : ''}</span>
        <span class="num" style="font-weight:800;font-size:40px;line-height:1;text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(p.name)}</span><div style="display:flex;gap:20px">${werte}</div></div>
      <div class="num" style="font-weight:800;font-size:${g.modus === 'cricket' ? 76 : 104}px;line-height:.9;color:${dran ? farbe : 'var(--text)'}">${p.rest}</div></div>`;
  };
  // aktuelle Aufnahme des Werfenden
  const werfer = g.dran, wl = werfer === ich, wfarbe = wl ? 'gruen' : 'amber';
  const tiles = [0, 1, 2].map((k) => kachel(g.aufnahme[k], k === g.aufnahme.length, wfarbe)).join('');
  let unten = '';
  if (g.bust) unten = `<div class="num" style="font-weight:800;font-size:28px;color:#FF8A80">No Score</div>`;
  else if (g.checkout) unten = `<div class="on-co"><span class="lab" style="color:var(--amber);font-size:12px">Checkout</span><div class="fchips">${g.checkout.map(fc).join('')}</div></div>`;
  const aufnahme = `<div class="card" style="padding:16px 18px;display:flex;flex-direction:column;gap:10px"><div style="display:flex;justify-content:space-between;align-items:center"><span class="lab" style="font-size:12px">Aufnahme ${esc(g.spieler[werfer].name)}</span><span class="num" style="font-weight:800;font-size:30px">${g.summe || 0}</span></div><div style="display:flex;gap:10px">${tiles}</div>${unten}</div>`;
  const verlauf = [];
  const vA = (g.leg_verlauf || []).filter((x) => x.name === g.spieler[ich].name), vB = (g.leg_verlauf || []).filter((x) => x.name === g.spieler[du].name);
  for (let k = Math.max(0, Math.max(vA.length, vB.length) - 6); k < Math.max(vA.length, vB.length); k++) verlauf.push(`<span>${vA[k] ? (vA[k].bust ? 'Bust' : vA[k].punkte) : ''}</span><span style="color:var(--amber)">${vB[k] ? (vB[k].bust ? 'Bust' : vB[k].punkte) : ''}</span>`);
  // Live-Trefferbild: die Scheibe des Gegners mit seinen Darts
  const gegnerDran = g.dran === du;
  const live = gegnerDran ? g.aufnahme.map((l, k) => [l, (g.aufnahme_pos || [])[k]]) : (vB.length ? vB[vB.length - 1].darts.map((l, k) => [l, (vB[vB.length - 1].pos || [])[k]]) : []);
  const frueher = (gegnerDran ? vB : vB.slice(0, -1)).flatMap((v) => v.darts.map((l, k) => [l, (v.pos || [])[k]]));
  const gross = Math.max(360, Math.min(640, window.innerHeight * 0.62));
  const b = brettSvg(gross);
  const punkt = ([l, pos]) => { const q = pos || feldPunkt(l); return q ? b.xy(q[0], q[1]) : null; };
  const alt = frueher.map(punkt).filter(Boolean).map(([x, y]) => `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5" fill="#FFB547" fill-opacity=".35"/>`).join('');
  const neuD = live.map((d, k) => { const q = punkt(d); if (!q) return ''; const [x, y] = q;
    return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="14" fill="#FFB547" fill-opacity=".25"/><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="7.5" fill="#FFB547" stroke="#06110B" stroke-width="2"/><text x="${(x + 13).toFixed(1)}" y="${(y - 10).toFixed(1)}" font-family="Inter, sans-serif" font-weight="700" font-size="15" fill="#F2F5F3">${k + 1}</text>`; }).join('');
  const ungenau = live.some((d) => !d[1] && d[0] !== '0');
  const brettKarte = `<div class="card on-brett"><div class="on-brett-kopf"><span class="lab" style="font-size:12px;color:var(--amber)">${esc(/[sxzß]$/i.test(g.spieler[du].name) ? g.spieler[du].name + '’' : g.spieler[du].name + 's')} Scheibe · live</span><span style="font-size:13px;color:var(--muted)">große Punkte = ${gegnerDran ? 'aktuelle' : 'letzte'} Aufnahme · kleine = vorher in diesem Leg${ungenau ? ' · ohne Kamera: Feldmitte' : ''}</span></div>
      <svg role="img" aria-label="Treffer von ${esc(g.spieler[du].name)}" width="${gross}" height="${gross}" viewBox="0 0 ${gross} ${gross}">${b.svg}${alt}${neuD}</svg>
      <div class="chips" style="gap:8px;justify-content:center">${REAKTIONEN.map((r) => `<button type="button" class="chip" data-re="${esc(r)}" style="min-height:40px;padding:0 14px;font-size:14px">${esc(r)}</button>`).join('')}</div></div>`;
  $app.innerHTML = `<div class="buehne-rahmen"><div class="sb" style="gap:16px">
    <div class="sb-kopf" style="grid-template-columns:1fr auto"><div style="display:flex;align-items:center;gap:16px"><span class="pill" style="border-color:var(--accent);color:var(--accent);font-weight:700;font-size:13px;letter-spacing:2px">● ONLINE</span><span class="num" style="font-weight:800;font-size:30px;letter-spacing:1px;text-transform:uppercase">${esc(g.spieler[ich].name)} vs ${esc(g.spieler[du].name)} <span style="color:var(--dim)">· ${esc(g.format)}</span></span></div>
      <div style="display:flex;align-items:center;gap:12px"><span style="display:flex;align-items:center;gap:8px;font-size:14px;color:var(--muted)"><span style="width:10px;height:10px;border-radius:50%;background:${verb[0]}"></span>${verb[1]}</span><span class="num" style="font-weight:800;font-size:30px"><span style="color:var(--accent)">${legs[ich]}</span> <span style="color:var(--dim);font-size:16px">LEGS</span> <span style="color:var(--amber)">${legs[du]}</span></span><button type="button" class="knopf klein" id="sb-pause" style="min-height:36px;padding:0 14px;font-size:14px" aria-label="Pause">❚❚</button><button type="button" class="knopf klein" id="sb-menue" style="min-height:36px;padding:0 14px;font-size:14px">Menü</button></div></div>
    <div class="on-raster2">
      <div style="display:flex;flex-direction:column;gap:14px;min-width:0">${karte(ich)}${karte(du)}${aufnahme}
        <div class="card" style="padding:16px 18px;display:flex;flex-direction:column;gap:8px"><span class="lab" style="font-size:12px">Verlauf dieses Leg</span><div class="on-verlauf">${verlauf.join('') || '<span style="color:var(--dim);grid-column:1 / -1;font-family:var(--sans);font-size:14px;font-weight:400">noch nichts</span>'}</div></div>
        ${Z.banner ? `<div class="banner"><b>${esc(Z.banner.text)}</b></div>` : ''}</div>
      ${brettKarte}</div></div></div>`;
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

// Feldmitte fuer Darts ohne Kameraposition (Hand-Eingabe)
function feldPunkt(label) {
  const t = String(label || '').toUpperCase();
  if (!t || t === '0') return null;
  if (t === 'BULL') return [0, 0];
  if (t === '25') return [0, -11];
  let r = 134, z = t;
  if (t[0] === 'T') { r = 103; z = t.slice(1); } else if (t[0] === 'D') { r = 166; z = t.slice(1); }
  const i = BRETT_ORDER.indexOf(+z); if (i < 0) return null;
  const a = i * 18 * Math.PI / 180;
  return [r * Math.sin(a), -r * Math.cos(a)];
}
