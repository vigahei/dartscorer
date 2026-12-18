// Weihnachtsmodus "Beat Rapid Ricky": Startseite, Levelbaum, Speicherpunkt, Niederlage, Gesamtsieg,
// Weihnachts-Walk-on, Level-Einblendung und Deko auf dem Scoreboard.

let rkSchluessel = null;
const rkFig = (pose, breite, stil = '') => `<div class="rk-fig" style="width:${breite}px;${stil}">${RICKY_FIG[pose]}</div>`;

function rkSchnee(n) {
  let s = '';
  for (let i = 0; i < n; i++) {
    const g = 2 + Math.random() * 5;
    s += `<i class="rk-flocke" style="left:${(Math.random() * 100).toFixed(1)}%;width:${g.toFixed(1)}px;height:${g.toFixed(1)}px;opacity:${(.3 + Math.random() * .6).toFixed(2)};animation-duration:${(6 + Math.random() * 8).toFixed(1)}s;animation-delay:-${(Math.random() * 14).toFixed(1)}s;--dx:${(Math.random() * 120 - 60).toFixed(0)}px"></i>`;
  }
  return `<div class="rk-schnee" aria-hidden="true">${s}</div>`;
}
function rkGirlande() {
  let s = '<path d="M0 6 Q100 40 200 6 T400 6 T600 6 T800 6 T1000 6 T1200 6 T1400 6 T1600 6" fill="none" stroke="#1E6B4A" stroke-width="6"/>';
  const c = ['#D7263D', '#F4C95D', '#2E8F64', '#4FA3FF'];
  for (let i = 0; i < 32; i++) { const x = 25 + i * 50, y = 6 + 34 * Math.abs(Math.sin((x / 200) * Math.PI)); s += `<circle cx="${x}" cy="${(y + 8).toFixed(0)}" r="7" fill="${c[i % 4]}" style="filter:drop-shadow(0 0 8px ${c[i % 4]})"/>`; }
  return `<svg class="rk-girlande" aria-hidden="true" viewBox="0 0 1600 60">${s}</svg>`;
}
const RK_DRIFT = '<svg class="rk-drift" aria-hidden="true" viewBox="0 0 1680 120" preserveAspectRatio="none"><path d="M0 80 C200 30 380 60 560 50 C760 40 900 80 1100 60 C1300 40 1480 70 1680 50 L1680 120 L0 120 Z" fill="#E9EEF5"/><path d="M0 95 C240 70 520 90 820 78 C1120 66 1400 90 1680 80 L1680 120 L0 120 Z" fill="#FFFFFF"/></svg>';
function rkLevelBar(jetzt, max = 19, sp = 3) {
  let s = '';
  for (let n = 1; n <= max; n++) s += `<i class="${n < jetzt ? 'ok' : n === jetzt ? 'jetzt' : ''}${n % sp === 0 && n < max ? ' sp' : ''}"></i>`;
  return `<div class="rk-lvbar">${s}</div>`;
}
function rkBestenliste(r, max = 5) {
  const l = (r.bestenliste || []).slice(0, max);
  if (!l.length) return '<div class="rk-bl-leer">Noch keine Rekorde – sei der Erste!</div>';
  return l.map((e) => `<div class="rk-bl-z${e.hier && e.name === r.name ? ' ich' : ''}"><span class="p">${e.platz}</span><span>${e.sieg ? '⭐ ' : ''}${esc(e.name)}</span><span class="lv">Level ${e.level}</span><span class="d">${esc(e.wann || '')}</span></div>`).join('');
}
const rkOnline = (r) => r.online === 'live' ? '<span style="color:#6BE39B;font-size:14px">● live</span>' : r.online === 'fehler' || r.online === 'getrennt' ? '<span style="color:var(--dim);font-size:14px">offline – lokale Liste</span>' : '<span style="color:var(--dim);font-size:14px">verbinde …</span>';
const rkSongHinweis = (r) => r.song_fehlt ? `<div class="rk-hinweis">🎵 Für Rickys Walk-on fehlt <b>„${esc(r.song.titel)}“ von ${esc(r.song.artist)}</b> in deiner Playlist „Walk-ons“${Z.musik_quelle === 'spotify' ? '' : ' – einmal in Apple Music hinzufügen'}. Ohne den Song startet das Spiel ohne Walk-on.</div>` : '';

function rickyRendern() {
  const r = Z.ricky;
  if (!r) return;
  const schl = JSON.stringify([Z.bildschirm, r, REMOTE, innerWidth > innerHeight]);
  if (schl === rkSchluessel && $app.querySelector('.rk')) return;
  rkSchluessel = schl;
  const b = Z.bildschirm;
  if (REMOTE) return rkHandy(r, b);
  const seite = { ricky: rkStart, ricky_baum: rkBaum, ricky_pause: rkPause, ricky_verloren: rkVerloren, ricky_sieg: rkSieg }[b];
  if (!seite) return;
  const h = seite(r);
  $app.innerHTML = `<div class="rk rk-rahmen"><div class="buehne2 rk-st">${h.girlande ? rkGirlande() : ''}${rkSchnee(h.schnee || 60)}${h.html}${RK_DRIFT}</div></div>`;
  skalieren();
  rkKnoepfe(r);
}

// ------------------------------------------------------------ Startseite
function rkNamenWahl(r) {
  const namen = [...new Set([...(r.profile || []), ...(r.name ? [r.name] : [])])];
  return `<div class="rk-namen">${namen.map((n) => `<button type="button" class="rk-name${n === r.name ? ' an' : ''}" data-rkname="${esc(n)}">${esc(n)}</button>`).join('')}<button type="button" class="rk-name neu" id="rk-neuname">+ Name</button></div>`;
}
function rkStart(r) {
  const weiter = r.gespeichert > 1;
  return { schnee: 70, html: `
    <button type="button" class="knopf klein rk-zurueck" id="rk-menue">← Menü</button>
    <button type="button" class="knopf klein" id="rk-wo-edit" style="position:absolute;right:40px;top:30px;z-index:4">♪ Rickys Walk-on</button>
    ${rkFig('zeigt', 440, 'position:absolute;left:70px;bottom:40px')}
    <div class="rk-blase" style="left:330px;top:120px;width:330px">Ho ho ho! Ich bin der Schnellste. Schaffst du alle ${r.level_max} Level?</div>
    <div style="position:absolute;left:720px;top:70px;right:70px">
      <div class="lab" style="color:var(--rk-gold)">🎄 Weihnachtsmodus</div>
      <div class="rk-titel" style="font-size:116px;margin-top:8px">Beat <span class="rk-gold">Rapid</span><br>Ricky</div>
      <div style="font-size:19px;color:var(--rk-muted);margin:14px 0 18px;line-height:1.5">1 Leg pro Level · Ricky wird jedes Leg stärker · du fängst an<br>Eine Niederlage = zurück auf Level 1 · alle ${r.set} Siege ein Speicherpunkt</div>
      ${rkNamenWahl(r)}
      <div class="rk-karte" style="padding:18px 22px;display:flex;align-items:center;justify-content:space-between;margin-top:14px">
        <div><div class="lab">${r.name ? 'Speicherstand · ' + esc(r.name) : 'Wähle zuerst deinen Namen'}</div><div class="num" style="font-size:42px;font-weight:800;margin-top:4px">Level ${r.gespeichert} <span style="color:var(--rk-muted);font-size:27px">· Ricky Ø ${r.avgs[r.gespeichert - 1]}</span></div>
          <div style="font-size:15px;color:var(--rk-muted)">${r.rekord ? `Dein Rekord: Level ${r.rekord}${r.sieg ? ' · ⭐ Gesamtsieger' : ''}` : 'Noch kein Rekord'}</div></div>
        <div style="display:flex;gap:14px">${weiter ? '<button type="button" class="rk-knopf leise" id="rk-neu">Neu</button>' : ''}<button type="button" class="rk-knopf" id="rk-weiter"${r.name ? '' : ' disabled'}>${weiter ? 'Weiter ▸' : 'Start ▸'}</button></div>
      </div>
      <div class="rk-karte" style="margin-top:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;padding:12px 18px"><span class="lab">🏆 Bestenliste · alle Geräte</span>${rkOnline(r)}</div>
        ${rkBestenliste(r, 4)}
      </div>
      ${rkSongHinweis(r)}
    </div>` };
}

// ------------------------------------------------------------ Levelbaum
function rkBaumSvg(r, jetzt) {
  const cx = 860, max = r.level_max;
  let h = '<path d="M860 80 L1130 330 L1050 330 L1220 560 L1130 560 L1300 820 L420 820 L590 560 L500 560 L670 330 L590 330 Z" fill="#1E6B4A"/><path d="M860 80 L1130 330 L1050 330 L1220 560 L1130 560 L1300 820 L860 820 Z" fill="#185A3E"/><rect x="825" y="820" width="70" height="60" fill="#6B4226"/>';
  const pos = [];
  for (let n = 1; n < max; n++) { const t = (n - 1) / (max - 2), y = 790 - t * 640, w = (1 - t) * 380 + 40; pos.push([cx + ((n % 2) ? -1 : 1) * w * 0.55 * (n % 4 < 2 ? 1 : 0.55), y, n]); }
  h += `<path d="M${pos.map((p) => p[0].toFixed(0) + ' ' + p[1].toFixed(0)).join(' L')} L860 70" fill="none" stroke="#F4C95D" stroke-opacity=".35" stroke-width="4" stroke-dasharray="2 10" stroke-linecap="round"/>`;
  const andere = (r.bestenliste || []).filter((e) => !(e.hier && e.name === r.name)).slice(0, 4);
  const farben = ['#4FA3FF', '#B48CFF', '#6BE39B', '#FFB547'];
  pos.forEach(([x, y, n]) => {
    const ok = n < jetzt, akt = n === jetzt, rechts = x > cx, f = ok ? '#F4C95D' : akt ? '#D7263D' : '#2A3A55';
    h += `<g${akt ? ` class="rk-puls" style="transform-origin:${x.toFixed(0)}px ${y.toFixed(0)}px"` : ''}><circle cx="${x.toFixed(0)}" cy="${y.toFixed(0)}" r="${akt ? 30 : 24}" fill="${f}" stroke="${ok ? '#FFE9A8' : akt ? '#FF8A9A' : '#3E5272'}" stroke-width="3"${akt ? ' style="filter:drop-shadow(0 0 16px #D7263D)"' : ''}/><rect x="${(x - 6).toFixed(0)}" y="${(y - (akt ? 38 : 32)).toFixed(0)}" width="12" height="9" rx="2" fill="#C9CDD4"/>
      <text x="${x.toFixed(0)}" y="${(y + 8).toFixed(0)}" text-anchor="middle" font-family="Barlow Condensed" font-weight="800" font-size="${akt ? 26 : 22}" fill="${ok ? '#3A2A06' : '#fff'}">${n}</text></g>`;
    h += `<text x="${(x + (rechts ? 40 : -40)).toFixed(0)}" y="${(y + 7).toFixed(0)}" text-anchor="${rechts ? 'start' : 'end'}" font-family="Barlow Condensed" font-weight="700" font-size="20" fill="${ok || akt ? '#fff' : '#6F7F96'}">Ø ${r.avgs[n - 1]}</text>`;
    if (n % r.set === 0 && n < max - 1) h += `<text x="${(x + (rechts ? -34 : 34)).toFixed(0)}" y="${(y - 20).toFixed(0)}" font-size="22" text-anchor="middle">🎁</text>`;
    let versatz = 100;
    andere.forEach((e, k) => {
      if (Math.min(e.level, max - 1) !== n) return;
      const bx = rechts ? x + versatz : x - versatz - 130;
      h += `<rect x="${bx.toFixed(0)}" y="${(y - 16).toFixed(0)}" width="130" height="32" rx="16" fill="#0E1A2E" stroke="${farben[k]}"/><text x="${(bx + 65).toFixed(0)}" y="${(y + 6).toFixed(0)}" text-anchor="middle" font-family="Inter" font-weight="600" font-size="15" fill="${farben[k]}">${esc(e.name.slice(0, 12))} · Rekord</text>`;
      versatz += 140;
    });
    if (akt) h += `<rect x="${(rechts ? x + 44 : x - 94).toFixed(0)}" y="${(y - 18).toFixed(0)}" width="50" height="36" rx="18" fill="#D7263D"/><text x="${(rechts ? x + 69 : x - 69).toFixed(0)}" y="${(y + 7).toFixed(0)}" text-anchor="middle" font-family="Barlow Condensed" font-weight="800" font-size="22" fill="#fff">DU</text>`;
  });
  h += `<path d="M860 30 L872 62 L906 63 L879 84 L889 118 L860 98 L831 118 L841 84 L814 63 L848 62 Z" fill="#F4C95D" style="filter:drop-shadow(0 0 22px #F4C95D)"/><text x="920" y="80" font-family="Barlow Condensed" font-weight="800" font-size="26" fill="#F4C95D">${max} · Ø ${r.avgs[max - 1]} · GESAMTSIEG</text>`;
  return `<svg class="rk-baum" aria-hidden="true" viewBox="0 0 1600 900">${h}</svg>`;
}
function rkBaum(r) {
  const L = r.lauf || {}, lv = L.level || r.gespeichert, naechsterSp = Math.min(r.level_max, Math.ceil(lv / r.set) * r.set);
  const top = (r.bestenliste || [])[0];
  const spruch = lv >= 15 ? 'Jetzt wird\'s ernst. Ich werf\' gleich schneller als du gucken kannst!' : lv >= 8 ? `Level ${lv}? Langsam werde ich warm!` : `Level ${lv}? Da bin ich noch am Aufwärmen!`;
  return { schnee: 50, html: `${rkBaumSvg(r, lv)}
    ${rkFig('zeigt', 270, 'position:absolute;right:10px;bottom:20px')}
    <div class="rk-blase" style="right:40px;top:150px;width:250px;font-size:21px">${esc(spruch)}</div>
    <div style="position:absolute;left:70px;top:90px;width:430px">
      <div class="lab" style="color:var(--rk-gold)">${esc(L.name || r.name)} · dein nächstes Level</div>
      <div class="rk-titel rk-gold" style="font-size:150px;margin-top:6px;white-space:nowrap">Level ${lv}</div>
      <div class="num" style="font-size:40px;font-weight:700;color:var(--rk-muted)">Ricky Ø ${r.avgs[lv - 1]}</div>
      <div class="rk-karte" style="padding:18px 20px;margin-top:28px;font-size:19px;line-height:1.7;color:var(--rk-muted)">
        🎁 Nächster Speicherpunkt: <b style="color:#fff">nach Level ${naechsterSp}</b><br>⭐ Dein Rekord: <b style="color:#fff">${r.rekord ? 'Level ' + r.rekord : '–'}</b>${top && !(top.hier && top.name === r.name) ? `<br>🏆 ${esc(top.name)} steht bei <b style="color:#fff">Level ${top.level}</b>` : ''}</div>
      <div style="display:flex;gap:14px;margin-top:28px"><button type="button" class="rk-knopf" id="rk-los">Los geht's ▸</button><button type="button" class="rk-knopf leise" id="rk-zurueck">Zurück</button></div>
    </div>` };
}

// ------------------------------------------------------------ Speicherpunkt
function rkPause(r) {
  const L = r.lauf || {}, e = L.ergebnis || {}, g = e.geschafft || [];
  const kaestchen = g.map((n) => `<div class="rk-karte" style="flex:1;padding:16px;text-align:center"><div class="lab">Level ${n}</div><div class="num" style="font-size:40px;font-weight:800;color:var(--rk-gold)">✓ Ø ${r.avgs[n - 1]}</div></div>`).join('');
  return { schnee: 80, girlande: true, html: `
    ${rkFig('zeigt', 400, 'position:absolute;right:70px;bottom:30px')}
    <div class="rk-blase" style="right:330px;top:140px;width:300px">Kurz Glühwein holen? Ich warte… schnell!</div>
    <div style="position:absolute;left:90px;top:110px;width:840px">
      <div class="lab" style="color:var(--rk-gold);font-size:18px">🎁 Speicherpunkt erreicht${e.neuer_rekord ? ' · ⭐ neuer Rekord' : ''}</div>
      <div class="rk-titel" style="font-size:150px;margin-top:8px">Set <span class="rk-gold">geschafft</span></div>
      <div style="display:flex;gap:18px;margin:26px 0">${kaestchen}</div>
      <div style="font-size:24px;color:var(--rk-muted)">Als Nächstes: <b style="color:#fff">Level ${L.level} · Ricky Ø ${r.avgs[L.level - 1]}</b></div>
      <div style="display:flex;gap:16px;margin-top:30px"><button type="button" class="rk-knopf" id="rk-fort">Weiter mit Level ${L.level} ▸</button><button type="button" class="rk-knopf leise" id="rk-speichern">Speichern &amp; ins Menü</button></div>
      <div style="font-size:16px;color:var(--rk-dim);margin-top:18px">Gespeichert ist Level ${L.level}. Auch danach gilt: Ein verlorenes Leg bedeutet zurück auf Level 1.</div>
    </div>` };
}

// ------------------------------------------------------------ Niederlage
function rkVerloren(r) {
  const L = r.lauf || {}, e = L.ergebnis || {};
  const spruch = ['Zu langsam! Frohe Weihnachten 😉', 'Ho ho ho – nächstes Mal vielleicht!', 'Rapid war heute zu rapid für dich!'][(e.level || 0) % 3];
  return { schnee: 90, html: `<div class="rk-glut"></div>
    ${rkFig('frech', 460, 'position:absolute;left:90px;bottom:30px')}
    <div class="rk-blase" style="left:380px;top:110px;width:290px">${esc(spruch)}</div>
    <div style="position:absolute;left:700px;top:110px;right:80px">
      <div class="lab" style="color:#FF8A9A;font-size:18px">Leg verloren</div>
      <div class="rk-titel" style="font-size:118px;margin-top:8px">Ricky hat dich<br><span style="color:var(--rk-rot)">gestoppt</span></div>
      ${e.neuer_rekord ? '<div class="rk-stempel num">⭐ NEUER REKORD</div>' : ''}
      <div style="display:flex;gap:18px;margin:30px 0">
        <div class="rk-karte" style="flex:1;padding:18px"><div class="lab">Erreicht</div><div class="num" style="font-size:56px;font-weight:800;color:var(--rk-gold)">Level ${e.level}</div></div>
        <div class="rk-karte" style="flex:1;padding:18px"><div class="lab">Ricky hatte</div><div class="num" style="font-size:56px;font-weight:800">Ø ${e.avg}</div></div>
        <div class="rk-karte" style="flex:1;padding:18px"><div class="lab">Bestenliste</div><div class="num" style="font-size:56px;font-weight:800">${e.platz ? 'Platz ' + e.platz : '–'}</div></div>
      </div>
      <div style="display:flex;gap:16px;align-items:center"><button type="button" class="rk-knopf" id="rk-revanche">Revanche ab Level 1</button><button type="button" class="rk-knopf leise" id="rk-zurueck">Menü</button></div>
      <button type="button" class="rk-link" id="rk-korr">Erkennungsfehler? Würfe korrigieren</button>
    </div>` };
}

// ------------------------------------------------------------ Gesamtsieg
function rkSieg(r) {
  const L = r.lauf || {};
  return { schnee: 160, girlande: true, html: `<div class="rk-goldlicht"></div>
    <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center">
      <svg width="170" height="170" viewBox="0 0 100 100" class="rk-puls" style="transform-origin:50% 50%"><path d="M50 4 L62 36 L96 37 L69 58 L79 92 L50 72 L21 92 L31 58 L4 37 L38 36 Z" fill="#F4C95D" stroke="#FFE9A8" stroke-width="2"/></svg>
      <div class="lab" style="font-size:20px;color:var(--rk-gold);margin-top:16px">Alle ${r.level_max} Level · Ricky Ø ${r.avgs[r.level_max - 1]}</div>
      <div class="rk-titel rk-gold" style="font-size:180px;margin-top:10px">Du hast Ricky<br>besiegt!</div>
      <div style="font-size:24px;color:var(--rk-muted);margin-top:20px">⭐ ${esc(L.name || r.name)} · Gesamtsieger Weihnachten ${new Date().getFullYear()}</div>
      <div style="display:flex;gap:16px;margin-top:30px"><button type="button" class="rk-knopf" id="rk-revanche">Nochmal von vorn</button><button type="button" class="rk-knopf leise" id="rk-zurueck">Menü</button></div>
    </div>
    ${rkFig('jubelt', 230, 'position:absolute;right:20px;bottom:20px;transform:scaleX(-1)')}` };
}

// ------------------------------------------------------------ Handy
function rkHandy(r, b) {
  const L = r.lauf || {}, e = L.ergebnis || {};
  let inhalt = '';
  if (b === 'ricky') {
    inhalt = `${rkFig('zeigt', 170, 'margin:0 auto')}
      <div class="rk-titel" style="font-size:52px;text-align:center">Beat <span class="rk-gold">Rapid</span> Ricky</div>
      <div style="text-align:center;color:var(--rk-muted);font-size:14px">1 Leg pro Level · Niederlage = Level 1</div>
      ${rkNamenWahl(r)}
      <div class="rk-karte" style="padding:14px 16px"><div class="lab">Speicherstand</div><div class="num" style="font-size:32px;font-weight:800">Level ${r.gespeichert} <span style="color:var(--rk-muted);font-size:20px">· Ø ${r.avgs[r.gespeichert - 1]}</span></div>
        <div style="display:flex;gap:10px;margin-top:10px">${r.gespeichert > 1 ? '<button type="button" class="rk-knopf leise klein" id="rk-neu">Neu</button>' : ''}<button type="button" class="rk-knopf klein" id="rk-weiter" style="flex:1"${r.name ? '' : ' disabled'}>${r.gespeichert > 1 ? 'Weiter ▸' : 'Start ▸'}</button></div></div>
      <div class="rk-karte"><div style="display:flex;justify-content:space-between;padding:10px 14px"><span class="lab">🏆 Bestenliste</span>${rkOnline(r)}</div>${rkBestenliste(r, 5)}</div>
      ${rkSongHinweis(r)}
      <button type="button" class="rk-knopf leise klein" id="rk-menue">← Menü</button>`;
  } else if (b === 'ricky_baum') {
    const lv = L.level || r.gespeichert;
    inhalt = `${rkLevelBar(lv, r.level_max, r.set)}<div class="lab" style="color:var(--rk-gold);text-align:center;margin-top:20px">${esc(L.name || r.name)} · nächstes Level</div>
      <div class="rk-titel rk-gold" style="font-size:96px;text-align:center">Level ${lv}</div><div class="num" style="font-size:28px;text-align:center;color:var(--rk-muted)">Ricky Ø ${r.avgs[lv - 1]}</div>
      ${rkFig('zeigt', 160, 'margin:10px auto')}<button type="button" class="rk-knopf" id="rk-los">Los geht's ▸</button><button type="button" class="rk-knopf leise klein" id="rk-zurueck">Zurück</button>`;
  } else if (b === 'ricky_pause') {
    inhalt = `<div class="lab" style="color:var(--rk-gold);text-align:center;margin-top:30px">🎁 Speicherpunkt erreicht</div><div class="rk-titel" style="font-size:64px;text-align:center">Set <span class="rk-gold">geschafft</span></div>
      ${rkFig('zeigt', 170, 'margin:10px auto')}<div style="text-align:center;color:var(--rk-muted)">Als Nächstes: <b style="color:#fff">Level ${L.level} · Ø ${r.avgs[L.level - 1]}</b></div>
      <button type="button" class="rk-knopf" id="rk-fort">Weiter mit Level ${L.level} ▸</button><button type="button" class="rk-knopf leise klein" id="rk-speichern">Speichern &amp; ins Menü</button>`;
  } else if (b === 'ricky_verloren') {
    inhalt = `${rkFig('frech', 220, 'margin:30px auto 0')}<div class="lab" style="color:#FF8A9A;text-align:center">Leg verloren</div>
      <div class="rk-titel" style="font-size:58px;text-align:center">Ricky hat dich <span style="color:var(--rk-rot)">gestoppt</span></div>
      <div class="num" style="font-size:44px;font-weight:800;color:var(--rk-gold);text-align:center">Level ${e.level}</div>
      <div style="text-align:center;color:var(--rk-muted);font-size:15px">${e.neuer_rekord ? '⭐ Neuer Rekord · ' : ''}${e.platz ? 'Platz ' + e.platz : ''}</div>
      <div style="flex:1"></div><button type="button" class="rk-knopf" id="rk-revanche">Revanche ab Level 1</button>
      <button type="button" class="rk-knopf leise klein" id="rk-korr">Würfe korrigieren</button><button type="button" class="rk-knopf leise klein" id="rk-zurueck">Menü</button>`;
  } else if (b === 'ricky_sieg') {
    inhalt = `<div class="rk-titel rk-gold" style="font-size:72px;text-align:center;margin-top:60px">Du hast Ricky besiegt!</div>${rkFig('jubelt', 200, 'margin:20px auto')}
      <div style="text-align:center;color:var(--rk-muted)">⭐ Alle ${r.level_max} Level geschafft</div><button type="button" class="rk-knopf" id="rk-revanche">Nochmal von vorn</button><button type="button" class="rk-knopf leise klein" id="rk-zurueck">Menü</button>`;
  }
  $app.innerHTML = `<div class="rk rk-handy">${rkSchnee(30)}<div class="rk-handy-in">${inhalt}</div></div>`;
  rkKnoepfe(r);
}

function rkKnoepfe(r) {
  const b = (id, f) => { const el = document.getElementById(id); if (el) el.onclick = f; };
  document.querySelectorAll('[data-rkname]').forEach((el) => { el.onclick = () => aktion('ricky_spieler', { name: el.dataset.rkname }); });
  b('rk-neuname', () => {
    $modal.innerHTML = `<div class="card box"><div class="lab">Dein Name</div><input id="rk-nm" maxlength="30" style="font-size:22px;padding:12px;border-radius:8px;border:1px solid var(--line);background:var(--panel2);color:var(--text)" placeholder="z. B. Vincent">
      <div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="knopf klein" id="rk-nm-ab">Abbrechen</button><button type="button" class="knopf klein haupt" id="rk-nm-ok">Übernehmen</button></div></div>`;
    $modal.hidden = false;
    const inp = document.getElementById('rk-nm'); inp.focus();
    const ok = () => { const v = inp.value.trim(); $modal.hidden = true; if (v) aktion('ricky_spieler', { name: v }); };
    document.getElementById('rk-nm-ok').onclick = ok; inp.onkeydown = (ev) => { if (ev.key === 'Enter') ok(); };
    document.getElementById('rk-nm-ab').onclick = () => { $modal.hidden = true; };
  });
  b('rk-menue', () => aktion('ricky_zurueck', { ziel: 'menue' }));
  b('rk-weiter', () => aktion('ricky_start', { name: r.name }));
  b('rk-neu', () => aktion('ricky_start', { name: r.name, neu: true }));
  b('rk-los', () => aktion('ricky_los'));
  b('rk-fort', () => aktion('ricky_weiter'));
  b('rk-speichern', () => aktion('ricky_zurueck', { ziel: 'menue' }));
  b('rk-revanche', () => aktion('ricky_revanche'));
  b('rk-zurueck', () => aktion(Z.bildschirm === 'ricky_baum' ? 'ricky_menue' : 'ricky_zurueck'));
  b('rk-korr', () => verlaufDialog());
  b('rk-wo-edit', () => rickyWalkonBearbeiten(r));
}

// ------------------------------------------------------------ Scoreboard-Deko waehrend des Legs
function rickySpielDeko() {
  const R = Z.ricky_match, sb = document.querySelector('.sb');
  if (!R || !sb || sb.querySelector('.rk-spiel-deko')) return;
  const d = document.createElement('div');
  d.className = 'rk-spiel-deko';
  d.innerHTML = `${rkSchnee(30)}<div class="rk-spiel-bar"><span class="rk-chip">🎄 Level <b>${R.level}</b>/${R.level_max} · Ricky Ø <b>${R.avg}</b></span>${rkLevelBar(R.level, R.level_max, R.set)}<span class="rk-kerzen" title="Siege bis zum Speicherpunkt">${[0, 1, 2].map((k) => `<i class="${k < R.im_set ? 'an' : ''}"></i>`).join('')}</span></div>`;
  sb.prepend(d);
}
function rickyHandySpielDeko() {
  const R = Z.ricky_match, oben = document.querySelector('.r-links .r-oben');
  if (!R || !oben || document.querySelector('.rk-handy-bar')) return;
  const d = document.createElement('div');
  d.className = 'rk-handy-bar';
  d.innerHTML = `<span class="rk-chip">Level ${R.level}/${R.level_max} · Ricky Ø ${R.avg}</span>${rkLevelBar(R.level, R.level_max, R.set)}`;
  oben.after(d);
}
const rickySub = () => { const R = Z.ricky_match; return R ? `Level ${R.level} / ${R.level_max} · Ricky Ø ${R.avg} · Speicherpunkt ${'●'.repeat(R.im_set)}${'○'.repeat(R.set - R.im_set)}` : 'Weihnachtsmodus'; };

// ------------------------------------------------------------ Level-Einblendung (Effekt)
function rickyLevelEffekt(e) {
  return `<div class="lab" style="font-size:20px;color:#F4C95D">✓ Level ${e.geschafft} geschafft</div>
    <div class="gross rk-gold" style="font-size:300px">Level ${e.level}</div>
    <div class="num" style="font-size:52px;font-weight:700">Ricky Ø ${e.avg} <span style="color:var(--muted)">· gleich geht's los</span></div>
    <div style="width:900px;margin-top:36px">${rkLevelBar(e.level, e.level_max, 3)}</div>`;
}

// ------------------------------------------------------------ Weihnachts-Walk-on
let rkWoUhren = [];
function rickyWalkonRendern(w) {
  const vorhanden = document.getElementById('rk-wo');
  if (!vorhanden || vorhanden.dataset.nr !== String(w.nr)) {
    rkWoUhren.forEach(clearTimeout); rkWoUhren = [];
    $app.innerHTML = w.thema === 'xmas_spieler' ? rkSpielerWalkonHtml(w) : rkRickyWalkonHtml(w);
    skalieren();
    document.getElementById('skip').onclick = () => aktion('walkon_skip');
    document.getElementById('wo-menue').onclick = verlassenDialog;
  }
  // Animation erst, wenn die Musik wirklich spielt (Apple Music/Spotify brauchen unterschiedlich lange)
  const box = document.getElementById('rk-wo');
  if (!w.laeuft || box.dataset.los) return;
  box.dataset.los = '1';
  box.classList.add('musik');
  if (w.thema === 'xmas_spieler') rkSpielerAblauf(w); else rkRickyAblauf(w);
}
const rkWoKnoepfe = '<div style="position:absolute;right:56px;top:70px;display:flex;gap:10px;z-index:5"><button type="button" class="knopf klein" id="wo-menue">Menü</button><button type="button" class="knopf klein" id="skip">Überspringen (Leertaste)</button></div>';
const rkWarten = '<div class="rk-warten">♪ Musik startet …</div>';
function rkRickyWalkonHtml(w) {
  return `<div class="rk rk-rahmen wo-xmas" id="rk-wo" data-nr="${w.nr}"><div class="buehne2 rk-st rk-wo">
    <div class="rk-spot"></div>${rkGirlande()}${rkSchnee(140)}
    <div class="rk-wo-fig">${RICKY_FIG.jubelt}${RICKY_DEKO}</div>
    <div class="rk-mc" id="rk-mc1"><small>MC</small>„And now… it wouldn't be Christmas without him.“</div>
    <div class="rk-mc" id="rk-mc2"><small>MC</small>„Time to welcome… the fastest player on this planet.“</div>
    <div class="rk-its" id="rk-its">IIIIIIIIIIIT'S</div>
    <div class="rk-rapid" id="rk-rapid">Rapid…</div>
    <div class="rk-wname" id="rk-wname">Ricky Evans</div>
    <div class="rk-song" id="rk-song">♪ <b>${esc(w.titel)}</b> · ${esc(w.artist)}</div>
    <div class="rk-wchips" id="rk-wchips">${Z.ricky_match ? `<span class="rk-chip">Level <b>${Z.ricky_match.level}</b></span><span class="rk-chip">Ricky Ø <b>${Z.ricky_match.avg}</b></span>` : ''}<span class="rk-chip">501 · <b>1 Leg</b></span></div>
    ${rkWarten}${rkWoKnoepfe}${RK_DRIFT}</div></div>`;
}
// Wie viel ist seit dem Musikstart (Serverzeit) schon vergangen? Gleicht die Abfrage-Verzoegerung aus.
function rkVorlauf(w) {
  const v = Date.now() - Number(w.laeuft) * 1000;
  return (v > 0 && v < 4000 ? v : 250) + 150;
}
function rkRickyAblauf(w) {
  const D = Math.max(6, w.mc_dauer || 10), t0 = 1200, vor = rkVorlauf(w);
  const zeit = (ms, f) => rkWoUhren.push(setTimeout(f, Math.max(0, ms - vor)));
  const an = (id, cls) => { const el = document.getElementById(id); if (el) el.classList.add(cls || 'an'); };
  const aus = (id) => { const el = document.getElementById(id); if (el) el.classList.remove('an'); };
  zeit(150, () => document.querySelector('.rk-wo') && document.querySelector('.rk-wo').classList.add('licht'));
  zeit(t0, () => an('rk-mc1'));
  zeit(t0 + D * 340, () => { aus('rk-mc1'); an('rk-mc2'); });
  zeit(t0 + D * 640, () => { aus('rk-mc2'); an('rk-its'); });
  zeit(t0 + D * 820, () => {
    aus('rk-its'); an('rk-rapid'); an('rk-wname');
    const st = document.querySelector('.rk-wo'); if (st) st.classList.add('knall');
    an('rk-wo', 'fig-da');
  });
  zeit(t0 + D * 820 + 1300, () => an('rk-wo', 'deko-da'));
  zeit(t0 + D * 820 + 2000, () => { an('rk-song'); an('rk-wchips'); });
}
// Spieler-Walk-on im Weihnachtsmodus: wie ein Geschenk, das aufgeht (rot/gold statt Ricky-Nachthimmel)
function rkSpielerWalkonHtml(w) {
  const gr = Math.max(110, Math.min(220, Math.floor(1300 / (Math.max(1, w.name.length) * 0.58))));
  const sterne = Array.from({ length: 46 }, (_, k) => { const x = (k * 347) % 1600, y = (k * 211) % 880, r = 1 + (k % 3); return `<circle cx="${x}" cy="${y}" r="${r}" fill="#F4C95D" opacity="${0.25 + (k % 4) * 0.15}"/>`; }).join('');
  const schleife = `<svg class="rk-schleife" viewBox="0 0 240 130" width="240" height="130" aria-hidden="true"><path d="M120 70 C60 -10 0 20 30 70 C50 100 100 85 120 70 Z" fill="#F4C95D"/><path d="M120 70 C180 -10 240 20 210 70 C190 100 140 85 120 70 Z" fill="#E0B248"/><path d="M112 70 L80 128 L100 122 L110 130 L120 76 Z" fill="#C99A2E"/><path d="M128 70 L160 128 L140 122 L130 130 L120 76 Z" fill="#C99A2E"/><circle cx="120" cy="70" r="16" fill="#FFE39A"/></svg>`;
  return `<div class="rk rk-rahmen wo-xmas" id="rk-wo" data-nr="${w.nr}"><div class="buehne2 rk-st rk-swo">
    <svg class="rk-sterne" width="1600" height="900" aria-hidden="true">${sterne}</svg>
    <div class="rk-band rk-band-v"></div><div class="rk-band rk-band-h"></div>
    ${rkSchnee(90)}
    <div class="rk-swo-mitte">
      <div class="rk-swo-lab" id="rk-s-lab">Der Herausforderer</div>
      ${schleife}
      ${w.spitzname ? `<div class="rk-swo-spitz" id="rk-s-spitz">„${esc(w.spitzname)}“</div>` : ''}
      <div class="rk-swo-name" id="rk-s-name" style="font-size:${gr}px">${esc(w.name)}</div>
      <div class="rk-swo-song" id="rk-s-song">♪ <b>${esc(w.titel)}</b> · ${esc(w.artist)}</div>
      <div class="rk-wchips rk-swo-chips" id="rk-s-chips">${Z.ricky_match ? `<span class="rk-chip">Level <b>${Z.ricky_match.level}</b></span><span class="rk-chip">gegen <b>Rapid Ricky</b></span>` : ''}</div>
    </div>
    <div class="rk-mc rk-swo-mc" id="rk-s-mc"><small>MC</small>„${esc(w.ansage || 'Ladies and gentlemen … ' + w.name + '!')}“</div>
    ${rkWarten}${rkWoKnoepfe}${RK_DRIFT}</div></div>`;
}
function rkSpielerAblauf(w) {
  const D = Math.max(5, w.mc_dauer || 8), t0 = 1200, vor = rkVorlauf(w);
  const zeit = (ms, f) => rkWoUhren.push(setTimeout(f, Math.max(0, ms - vor)));
  const st = () => document.querySelector('.rk-swo');
  zeit(100, () => st() && st().classList.add('baender'));
  zeit(t0, () => st() && st().classList.add('mc'));
  zeit(t0 + D * 860, () => st() && st().classList.add('auf'));
  zeit(t0 + D * 860 + 1400, () => st() && st().classList.add('fertig'));
}

// ------------------------------------------------------------ Menue
function rickyKachel() {
  const r = Z.ricky || {};
  const baum = '<svg viewBox="0 0 120 120"><path d="M60 8 L94 52 L80 52 L106 92 L14 92 L40 52 L26 52 Z" fill="#2E8F64"/><path d="M60 8 L60 92 L14 92 L40 52 L26 52 Z" fill="#1E6B4A"/><rect x="52" y="92" width="16" height="18" fill="#8B5A2B"/><circle cx="60" cy="8" r="6" fill="#F4C95D"/><circle cx="46" cy="44" r="5" fill="#D7263D"/><circle cx="72" cy="66" r="5" fill="#F4C95D"/><circle cx="40" cy="80" r="5" fill="#4FA3FF"/><circle cx="84" cy="84" r="5" fill="#D7263D"/></svg>';
  return `<button type="button" class="mk mk2 mk-ricky rk-kachel" id="m-ricky">${rkKappe()}<span class="mk-wz" aria-hidden="true">${baum}</span><span class="mk-chip" aria-hidden="true">${baum}</span>
    <span class="num mk-t">Beat Rapid Ricky</span><span class="mk-x">${r.rekord ? `Dein Rekord: Level ${r.rekord}${r.gespeichert > 1 ? ' · weiter ab Level ' + r.gespeichert : ''}` : 'Level für Level gegen Ricky Evans.'}</span><span class="mk-pf" aria-hidden="true">→</span></button>`;
}
function rkKappe() {
  return '<svg class="rk-kappe" viewBox="0 0 1220 26" preserveAspectRatio="none" aria-hidden="true"><path d="M0 0 H1220 V10 C1180 26 1150 12 1110 20 C1060 30 1030 12 980 18 C930 26 900 10 850 18 C800 26 770 12 720 20 C670 28 640 10 590 18 C540 26 510 12 460 20 C410 28 380 10 330 18 C280 26 250 12 200 20 C150 28 120 10 70 18 C40 24 20 16 0 20 Z" fill="#F7F3EE"/></svg>';
}
function rickyHero() {
  const m = new Date().getMonth();
  if (m !== 11 && m !== 0) return '';
  const r = Z.ricky || {}, top = (r.bestenliste || [])[0];
  const farben = ['#D7263D', '#F4C95D', '#3FBF7F', '#4FA3FF'];
  const lampen = Array.from({ length: 21 }, (_, i) => `<circle class="rk-lp" cx="${30 + i * 58}" cy="${14 + 10 * (i % 2)}" r="7" fill="${farben[i % 4]}" style="animation-delay:${((i * 0.37) % 1.6).toFixed(2)}s"/>`).join('');
  const kabel = 'M0 10 ' + Array.from({ length: 21 }, (_, i) => `Q${30 + i * 58 - 29} ${i % 2 === 0 ? 30 : 4} ${30 + i * 58} ${14 + 10 * (i % 2)}`).join(' ');
  const zweig = '<g fill="#1E6B4A"><path d="M0 0 L120 0 C90 18 70 40 60 70 C46 44 24 26 0 20 Z"/><path d="M0 0 L60 0 C40 30 20 50 0 56 Z" fill="#2E8F64"/></g><circle cx="58" cy="30" r="8" fill="#D7263D"/><circle cx="70" cy="40" r="7" fill="#D7263D"/><circle cx="48" cy="44" r="7" fill="#B81E33"/>';
  const baum = '<svg width="120" height="150" viewBox="0 0 120 150"><path d="M60 8 L98 64 L82 64 L110 112 L10 112 L38 64 L22 64 Z" fill="#2E8F64"/><path d="M60 8 L60 112 L10 112 L38 64 L22 64 Z" fill="#1E6B4A"/><rect x="52" y="112" width="16" height="18" fill="#8B5A2B"/><path d="M60 0 l4 9 10 1-8 6 3 10-9-6-9 6 3-10-8-6 10-1z" fill="#F4C95D"/><circle cx="48" cy="52" r="5" fill="#D7263D"/><circle cx="72" cy="80" r="5" fill="#F4C95D"/><circle cx="40" cy="98" r="5" fill="#4FA3FF"/><circle cx="84" cy="102" r="5" fill="#D7263D"/></svg>';
  const geschenk = (f, b, w, h) => `<svg width="${w}" height="${h + 16}" viewBox="0 0 ${w} ${h + 16}"><rect y="16" width="${w}" height="${h}" rx="4" fill="${f}"/><rect x="${w / 2 - 6}" y="16" width="12" height="${h}" fill="${b}"/><rect y="${16 + h * 0.3}" width="${w}" height="10" fill="${b}"/><path d="M${w / 2} 18 C${w / 2 - 24} -4 ${w / 2 - 30} 18 ${w / 2} 18 C${w / 2 + 30} 18 ${w / 2 + 24} -4 ${w / 2} 18Z" fill="${b}"/></svg>`;
  const flocken = Array.from({ length: 70 }, (_, i) => `<i class="rk-hfl" style="left:${(i * 53) % 1200}px;width:${2 + i % 4}px;height:${2 + i % 4}px;--dx:${(i % 7 - 3) * 8}px;animation-duration:${(3 + (i % 5) * 0.8).toFixed(1)}s;animation-delay:-${((i * 0.41) % 4).toFixed(2)}s;opacity:${(0.5 + (i % 3) * 0.2).toFixed(1)}"></i>`).join('');
  return `<button type="button" class="rk-hero" id="m-ricky2">${rkKappe()}
    <svg class="rk-lichter" viewBox="0 0 1200 40" preserveAspectRatio="none" aria-hidden="true"><path d="${kabel}" stroke="#1A2A1E" stroke-width="2" fill="none"/>${lampen}</svg>
    <svg class="rk-zw l" width="120" height="80" aria-hidden="true">${zweig}</svg><svg class="rk-zw r" width="120" height="80" aria-hidden="true">${zweig}</svg>
    <div class="rk-hfig">${RICKY_FIG.zeigt}<div class="rk-hdk">${RICKY_DEKO}</div></div>
    <span class="rk-htxt"><span class="rk-hlab">🎄 Weihnachtsmodus</span><span class="rk-ht">Beat <span>Rapid</span> Ricky</span>
      <span class="rk-hchips">${r.rekord ? `<span class="rk-hchip">Dein Rekord: <b>Level ${r.rekord}</b></span>` : ''}${top ? `<span class="rk-hchip">🏆 ${esc(top.name)} · <b>Level ${top.level}</b></span>` : ''}<span class="rk-hchip">19 Level · Ricky Ø 25 → 115</span></span></span>
    <span class="rk-szene" aria-hidden="true">${baum}${geschenk('#D7263D', '#F4C95D', 46, 38)}${geschenk('#2E8F64', '#F7F3EE', 38, 30)}${geschenk('#4F8FD6', '#D7263D', 30, 24)}</span>
    <span class="rk-hkn">Spielen ▸</span>
    <span class="rk-hschnee" aria-hidden="true">${flocken}</span>
    <svg class="rk-hboden" viewBox="0 0 1200 26" preserveAspectRatio="none" aria-hidden="true"><path d="M0 26 V14 C100 2 200 18 320 10 C440 2 560 20 700 12 C840 4 980 18 1200 8 V26 Z" fill="#F7F3EE" fill-opacity=".9"/></svg>
  </button>`;
}

// Rickys Weihnachts-Walk-on: Song und Ablauf bearbeiten (gleicher Editor wie bei den Spielern)
function rickyWalkonBearbeiten(r) {
  const editor = (w, songLaenge) => walkonEditor({
    name: 'Ricky Evans', spitz: 'Rapid', profi: true, ricky: true, kannSong: true, songLaenge, w,
    onOk: (neu) => { $modal.hidden = true; aktion('ricky_walkon', { walkon: neu }); },
    onZu: () => { $modal.hidden = true; },
  });
  const los = () => {
    const alt = r.walkon;
    if (alt && alt.id) return editor(Object.assign({}, alt));
    const so = (songs || []).find((x) => /merry christmas everyone/i.test(x.titel || ''));
    if (so) return editor(Object.assign({}, r.walkon_standard, { id: so.id, titel: so.titel, artist: so.artist }), so.dauer);
    songWahl('Ricky Evans', null, (s2) => { if (s2) editor(Object.assign({}, r.walkon_standard, { id: s2.id, titel: s2.titel, artist: s2.artist }), s2.dauer); else $modal.hidden = true; }, () => { $modal.hidden = true; });
  };
  if (songs === null) songsLaden().then(los); else los();
}
