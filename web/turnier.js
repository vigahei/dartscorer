// Turnier-Übersicht im TV-Look (Karriere): Turnierbaum, Gruppen, Tabellen – jeweils im Design des Turniers.
// Außerdem: Liste der Spielstände für WM und Karriere.
'use strict';
let tafelReiter = null;

function tafelZu() {
  const el = document.getElementById('tafel');
  if (el) el.remove();
  document.removeEventListener('keydown', tafelTaste, true);
  if (window.tafelDesign) { window.tafelDesign = null; themaAnwenden(); }
}
function tafelTaste(e) { if (e.key === 'Escape' || e.key === 'Backspace') { e.preventDefault(); tafelZu(); } }

// Ein Match-Kästchen: a, b, Stand, Sieger
function tafelMatch(m, ich) {
  if (!m) return '<div class="tf-m"><div><span style="color:var(--dim)">?</span><b></b></div><div><span style="color:var(--dim)">?</span><b></b></div></div>';
  const z = (n, k) => `<div class="${m.sieger === n ? 's' : ''}${n === ich ? ' ich' : ''}"><span>${esc(n || '?')}</span><b>${m.stand ? m.stand[k] : ''}</b></div>`;
  return `<div class="tf-m${m.a === ich || m.b === ich ? ' du' : ''}">${z(m.a, 0)}${z(m.b, 1)}</div>`;
}

function tafelBaum(t, ich, frueh) {
  const feld = t.gruppen && t.gruppen.length && t.runden.length === 0 ? 8 : (t.runden[0] ? t.runden[0].length * 2 : 8);
  const R = Math.round(Math.log2(feld));
  const namen = t.rundennamen && t.rundennamen.length === R ? t.rundennamen : Array.from({ length: R }, (_, r) => ({ 1: 'Finale', 2: 'Halbfinale', 4: 'Viertelfinale', 8: 'Achtelfinale' })[feld >> (r + 1)] || 'Runde ' + (r + 1));
  const runden = Array.from({ length: R }, (_, r) => {
    const n = feld >> (r + 1);
    return Array.from({ length: n }, (_, i) => (t.runden[r] || [])[i] || null);
  });
  if (frueh) {   // frühe Runden (mehr als 8 Matches) als Raster
    const fr = runden.map((r, i) => [r, i]).filter(([r]) => r.length > 8);
    return fr.map(([r, i]) => `<div class="tf-sp" style="flex:1"><div class="tf-rt">${esc(namen[i])}</div>
      <div class="${r.length > 16 ? 'tf-klein' : ''}" style="display:grid;grid-template-columns:repeat(${r.length > 16 ? 4 : 2},minmax(0,1fr));gap:${r.length > 16 ? '6px 14px' : '10px 20px'}">${r.map((m) => tafelMatch(m, ich)).join('')}</div></div>`).join('');
  }
  const zeigen = runden.map((r, i) => [r, i]).filter(([r]) => r.length <= 8);
  return `<div class="tf-baum" style="grid-template-columns:repeat(${zeigen.length},minmax(0,1fr))">${zeigen.map(([r, i]) => `<div class="tf-sp"><div class="tf-rt">${esc(namen[i])}</div><div class="tf-sc">${r.map((m) => tafelMatch(m, ich)).join('')}</div></div>`).join('')}</div>`;
}

function tafelGruppen(t, ich) {
  return `<div class="tf-gr">${t.gruppen.map((g) => `<div class="tf-g"><div class="gk">GRUPPE ${esc(g.name)}</div>
    <div class="gz" style="font-size:11px;letter-spacing:2px;color:var(--dim)"><span></span><span>SPIELER</span><span style="text-align:center">S</span><span style="text-align:right">LEGS</span></div>
    ${g.tabelle.map((z, i) => `<div class="gz${i < 2 ? ' weiter' : ''}${z.name === ich ? ' ich' : ''}"><span>${i + 1}</span><span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(z.name)}</span><span style="text-align:center">${z.siege}</span><span style="text-align:right">${z.legs > 0 ? '+' : ''}${z.legs}</span></div>`).join('')}
    <div class="gs">${g.spiele.map((m) => `<span>${esc(m.a)} ${m.stand ? `<b style="color:var(--text)">${m.stand[0]} : ${m.stand[1]}</b>` : '–'} ${esc(m.b)}</span>`).join('')}</div></div>`).join('')}</div>
    <div style="font-size:14px;color:var(--muted)">Die ersten zwei jeder Gruppe kommen ins Viertelfinale.</div>`;
}

function tafelTabelle(kopf, zeilen, linie) {
  const cols = `50px minmax(0,1fr) repeat(${kopf.length}, ${kopf.length === 1 ? 220 : 130}px)`;
  return `<div class="tf-tab"><div class="tf-z kopfz" style="grid-template-columns:${cols}"><span></span><span>SPIELER</span>${kopf.map((k) => `<span style="text-align:center">${k}</span>`).join('')}</div>
    ${zeilen.map((z, i) => z.luecke ? '<div style="text-align:center;color:var(--dim)">…</div>' : `<div class="tf-z${z.ich ? ' ich' : ''}" style="grid-template-columns:${cols};${i === linie ? 'margin-top:10px' : ''}">
      <span class="p" style="color:${(linie && i < linie) || z.ich ? 'var(--accent)' : 'var(--dim)'}">${z.platz || i + 1}</span><span class="n">${z.land ? flagge(z.land, 36, 24) : ''}${esc(z.name)}</span>${z.werte.map((w, k) => `<span class="w"${k === z.werte.length - 1 ? ' style="color:var(--accent)"' : ''}>${esc(String(w))}</span>`).join('')}</div>`).join('')}</div>`;
}

// Ganze Rangliste (Weltrangliste / Pro Tour), während eines Turniers mit dem schon sicheren Preisgeld
function tafelRangliste(v, pro) {
  if (!v || !v.zeilen.length) return '<div style="color:var(--muted)">Noch keine Einträge.</div>';
  const cols = v.live ? '70px minmax(0,1fr) 260px 230px 80px' : '70px minmax(0,1fr) 230px 80px';
  const grenze = {};
  (v.grenzen || []).forEach((g) => { grenze[g.platz] = g.text; });
  const zeilen = v.zeilen.map((z) => {
    const diff = z.diff > 0 ? `<span style="color:var(--accent)">▲${z.diff}</span>` : z.diff < 0 ? `<span style="color:#FF8A80">▼${-z.diff}</span>` : '<span style="color:var(--dim)">–</span>';
    const st = v.live ? `<span style="text-align:right;font-size:17px;color:${z.plus != null && !String(z.status).startsWith('raus') ? 'var(--text)' : 'var(--dim)'}">${esc(z.status || '')}${z.plus ? ' <b style="color:var(--accent)">+' + geldText(z.plus) + '</b>' : ''}</span>` : '';
    return `<div class="tf-z${z.ich ? ' ich' : ''}"${z.ich ? ' id="tf-ich"' : ''} style="grid-template-columns:${cols};height:46px;flex:none">
      <span class="p" style="font-size:24px;color:${z.ich ? 'var(--accent)' : 'var(--dim)'}">${z.platz}</span><span class="n" style="font-size:24px">${z.land ? flagge(z.land, 30, 20) : ''}${esc(z.name)}</span>${st}
      <span class="w" style="text-align:right;font-size:24px">${geldText(z.geld)}</span><span style="text-align:right;font-family:var(--num);font-weight:800;font-size:20px">${diff}</span></div>`
      + (grenze[z.platz] ? `<div style="flex:none;margin:4px 0;padding:4px 18px;border-top:2px dashed var(--accent);font-size:13px;font-weight:800;letter-spacing:2px;color:var(--accent);text-transform:uppercase">${esc(grenze[z.platz])}</div>` : '');
  }).join('');
  const kopf = `<div class="tf-z kopfz" style="grid-template-columns:${cols};flex:none"><span>#</span><span>SPIELER</span>${v.live ? '<span style="text-align:right">IM TURNIER</span>' : ''}<span style="text-align:right">${v.live ? 'PREISGELD LIVE' : 'PREISGELD'}</span><span style="text-align:right">±</span></div>`;
  const unter = (pro ? 'Pro-Tour-Rangliste: nur Players Championships und European Tour dieser Saison.' : 'Weltrangliste: Preisgeld der letzten 2 Saisons.')
    + (v.live ? ` Live mit ${v.turnier}: „+“ ist schon sicher, auch bei einer Niederlage in der nächsten Runde. ± = Plätze seit Turnierbeginn.` : '');
  return `${kopf}<div class="tf-tab" id="tf-scroll" style="flex:1;min-height:0;overflow-y:auto;padding-right:8px">${zeilen}</div><div style="font-size:14px;color:var(--muted)">${esc(unter)}</div>`;
}

// Preisgeld pro Runde mit deinem Stand
function tafelPreisgeld(p) {
  if (!p) return '';
  const zaehlt = p.zaehlt.length ? 'zählt für ' + p.zaehlt.map((z) => `<span style="padding:4px 12px;border-radius:999px;border:1px solid var(--accent);color:var(--accent);font-size:15px;font-weight:700;margin-left:6px">${esc(z)}</span>`).join('') : '<span style="color:var(--muted)">zählt für keine Rangliste</span>';
  const kaesten = p.runden.map((r, i) => {
    const geschafft = (p.aktuell != null && i < p.aktuell) || (p.erreicht != null && i <= p.erreicht);
    const jetzt = p.aktuell === i;
    const raus = p.erreicht === i;
    return `<div style="flex:1;display:flex;flex-direction:column;gap:6px;align-items:center;padding:22px 8px;border-radius:var(--t-radius,8px);background:${geschafft ? 'var(--panel2)' : 'var(--panel)'};border:${jetzt || raus ? 'var(--t-rand-akt,2px solid var(--accent))' : 'var(--t-rand,1px solid var(--line))'}">
      <span style="font-size:14px;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:${geschafft ? 'var(--accent)' : 'var(--muted)'}">${esc(r.name)}</span>
      <span class="num" style="font-weight:800;font-size:38px;color:${jetzt || raus ? 'var(--accent)' : 'var(--text)'}">${r.betrag.toLocaleString('de-DE')} £</span>
      <span style="font-size:13px;color:var(--muted);height:16px">${jetzt ? 'du bist hier · sicher' : raus ? 'ausgeschieden' : geschafft ? '✓' : ''}</span></div>`;
  }).join('');
  const k = Z.karriere;
  const karte = (titel, wert, text, an) => `<div style="flex:1;display:flex;flex-direction:column;gap:8px;padding:20px 22px;border-radius:var(--t-radius,8px);background:var(--panel);border:${an ? 'var(--t-rand-akt,2px solid var(--accent))' : 'var(--t-rand,1px solid var(--line))'}">
    <span style="font-size:14px;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:${an ? 'var(--accent)' : 'var(--muted)'}">${titel}</span>
    <span class="num" style="font-weight:800;font-size:34px">${wert}</span><span style="font-size:15px;color:var(--muted);line-height:1.45">${text}</span></div>`;
  const ichIn = (v) => v && v.zeilen.find((z) => z.ich);
  const w = ichIn(k.voll && k.voll.welt), pr = ichIn(k.voll && k.voll.pro);
  const listen = [karte('Weltrangliste', w ? `#${w.platz} · ${geldText(w.geld)}` : 'ohne Tour Card', 'Preisgeld der letzten 2 Saisons aus Players Championships, European Tour, Majors und WM. Entscheidet über Premier League (Top 8), Matchplay & Grand Prix (Top 16) und die WM (Top 40).', p.zaehlt.includes('Weltrangliste')),
    karte('Pro Tour', pr ? `#${pr.platz} · ${geldText(pr.geld)}` : '–', 'Nur Players Championships und European Tour dieser Saison. Die Top 32 spielen die Players Championship Finals, die Besten füllen Grand Slam und WM auf.', p.zaehlt.includes('Pro Tour'))]
    .concat(!k.karte ? [karte('Challenge Tour', geldText(k.ct_geld || 0), 'Eigene Rangliste ohne Tour Card. Die zwei Besten bekommen am Saisonende die Tour Card.', p.art === 'ct')] : [])
    .concat([karte('Premier League', k.pl && k.pl.dabei ? 'dabei' : 'nicht dabei', 'Kein Preisgeld, sondern Punkte: Abendsieg 5, Finale 3, Halbfinale 2. Die Top 4 spielen die Play-offs.', p.art === 'pl' || p.art === 'plo')]);
  return `<div style="display:flex;align-items:center;gap:6px;font-size:20px;font-weight:700">${esc(p.turnier)} <span style="margin-left:14px;font-weight:400;font-size:17px">${zaehlt}</span></div>
    ${kaesten ? `<div style="display:flex;gap:12px">${kaesten}</div>` : ''}<div style="font-size:16px;color:var(--muted)">${esc(p.hinweis)}</div>
    <div style="font-size:13px;font-weight:800;letter-spacing:3px;color:var(--dim);padding-top:14px">SO ZÄHLT DAS PREISGELD · DEIN STAND</div>
    <div style="display:flex;gap:12px">${listen.join('')}</div>`;
}

var tafelDesign = null;   // Design der Tafel, wenn kein Turnier läuft (z. B. Rangliste im Karriere-Menü)
// Karriere: aktuelles Turnier groß zeigen; ohne laufendes Turnier nur Ranglisten und Preisgeld
function turnierbaumZeigen(reiter) {
  const k = Z.karriere, t = k && k.turnier;
  if (!k) return;
  const pg = k.preisgeld;
  const d0 = t ? t.design : pg && pg.design;
  const d = d0 && TURNIERE[d0] ? d0 : '';
  tafelDesign = t ? null : (d || null);
  const ich = k.name;
  const pl = t && (t.art === 'pl' || t.art === 'plo');
  const tabs = [];
  if (t) {
    if (t.gruppen && t.gruppen.length) tabs.push(['gruppen', 'Gruppen']);
    tabs.push(['baum', pl ? 'Abend' : 'Turnierbaum']);
    if (t.runden[0] && t.runden[0].length > 8) tabs.push(['frueh', 'Frühe Runden']);
    if (pl && k.pl) tabs.push(['pl', 'Tabelle']);
  }
  const live = k.voll && k.voll.welt.live;
  tabs.push(['rang', live ? 'Weltrangliste (live)' : 'Weltrangliste'], ['pro', 'Pro Tour']);
  if (pg && (pg.runden.length || pg.hinweis)) tabs.push(['preis', 'Preisgeld']);
  if (!tabs.some(([id]) => id === reiter)) reiter = tafelReiter && tabs.some(([id]) => id === tafelReiter) ? tafelReiter : (!t ? 'rang' : t.gruppen && !t.runden.length ? 'gruppen' : 'baum');
  tafelReiter = reiter;
  let inhalt;
  if (reiter === 'gruppen') inhalt = tafelGruppen(t, ich);
  else if (reiter === 'frueh') inhalt = `<div style="flex:1;display:flex;gap:24px;min-height:0;overflow:hidden">${tafelBaum(t, ich, true)}</div>`;
  else if (reiter === 'pl') inhalt = tafelTabelle(['LEGS', 'PUNKTE'], k.pl.tabelle.map((z) => ({ name: z.name, land: z.land, ich: z.ich, werte: [(z.legs > 0 ? '+' : '') + z.legs, z.punkte] })), 4)
    + `<div style="font-size:14px;color:var(--muted)">Nach Abend ${k.pl.abend} von 7 · die Top 4 spielen die Play-offs</div>`;
  else if (reiter === 'rang') inhalt = tafelRangliste(k.voll && k.voll.welt, false);
  else if (reiter === 'pro') inhalt = tafelRangliste(k.voll && k.voll.pro, true);
  else if (reiter === 'preis') inhalt = tafelPreisgeld(pg);
  else inhalt = tafelBaum(t, ich, false);
  const sub = t ? `${t.name} · ${t.fertig ? 'beendet' + (t.sieger ? ' · Sieger ' + t.sieger : '') : t.runde}` : `Saison ${k.saison} · als Nächstes ${pg ? pg.turnier : ''}`;
  let el = document.getElementById('tafel');
  if (!el) { el = document.createElement('div'); el.id = 'tafel'; document.body.appendChild(el); document.addEventListener('keydown', tafelTaste, true); }
  el.innerHTML = `<div class="tf"><div class="tf-kopf">${turnierMarke(sub, d) || `<div class="num" style="font-weight:800;font-size:34px;letter-spacing:2px;text-transform:uppercase">${esc(t ? t.name : 'Karriere · Saison ' + k.saison)}</div>`}
    <div class="tf-reiter">${tabs.map(([id, l]) => `<button type="button" data-tf="${id}" class="${id === reiter ? 'an' : ''}">${l}</button>`).join('')}<button type="button" class="zu" id="tf-zu">Schließen ✕</button></div></div>${inhalt}</div>`;
  el.querySelectorAll('[data-tf]').forEach((b) => b.onclick = () => turnierbaumZeigen(b.dataset.tf));
  document.getElementById('tf-zu').onclick = tafelZu;
  themaAnwenden();
  skalieren();
  const ichZ = document.getElementById('tf-ich'), sc = document.getElementById('tf-scroll');
  if (ichZ && sc) sc.scrollTop = Math.max(0, ichZ.offsetTop - sc.offsetTop - sc.clientHeight / 2 + 23);
}

// ------------------------------------------------------------ Spielstände (mehrere WMs / Karrieren)
function spielstaendeRendern() {
  const s = Z.slots;
  if (!s) return;
  const wm = s.art === 'wm';
  const datum = (ts) => { const d = new Date(ts * 1000); return d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' }) + ' · ' + d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }); };
  $app.innerHTML = `<div class="seite">
    <div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab" style="color:var(--amber)">${wm ? 'Darts-WM' : 'Karriere'} · Speicherstände</div><div class="titel">Spielstände</div></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap"><button type="button" class="knopf" id="ss-menue">← Menü</button><button type="button" class="knopf haupt" id="ss-neu">+ ${wm ? 'Neue WM' : 'Neue Karriere'} anlegen</button></div></div>
    <div class="card" style="padding:10px 22px;display:flex;flex-direction:column">
      ${s.liste.map((e) => `<div class="ss-zeile"><div style="display:flex;flex-direction:column;gap:4px;min-width:0">
          <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap"><span class="num" style="font-weight:800;font-size:30px;text-transform:uppercase">${esc(e.titel)}</span>${e.aktiv ? '<span class="pill" style="font-size:12px;padding:4px 10px;border-color:var(--accent);color:var(--accent)">zuletzt offen</span>' : ''}</div>
          <span style="font-size:14px;color:var(--muted)">${esc(e.sub)}</span><span style="font-size:15px;color:#C9D3CE">${esc(e.stand)} <span style="color:var(--dim)">· gespielt ${datum(e.zeit)}</span></span></div>
        <div style="display:flex;gap:10px"><button type="button" class="knopf haupt" data-ssw="${esc(e.id)}">Fortsetzen</button><button type="button" class="knopf" data-ssx="${esc(e.id)}" data-sst="${esc(e.titel)}" style="color:#FF8A80">Löschen</button></div></div>`).join('')}
    </div>
    <div style="font-size:14px;color:var(--muted)">Neue ${wm ? 'WMs' : 'Karrieren'} löschen die alten nicht mehr: alle bleiben hier gespeichert. Hast du nur einen Spielstand, geht es im Menü direkt hinein.</div></div>`;
  document.getElementById('ss-menue').onclick = () => aktion('menue');
  document.getElementById('ss-neu').onclick = () => aktion(wm ? 'wm_setup' : 'karriere_setup');
  $app.querySelectorAll('[data-ssw]').forEach((el) => el.onclick = () => aktion('slot_fortsetzen', { art: s.art, id: el.dataset.ssw }));
  $app.querySelectorAll('[data-ssx]').forEach((el) => el.onclick = () => {
    $modal.innerHTML = `<div class="card box"><div class="lab" style="color:#FF8A80">Spielstand löschen?</div><div style="font-size:16px;line-height:1.5">„${esc(el.dataset.sst)}“ wird endgültig gelöscht.</div>
      <div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="knopf klein" id="ssx-nein">Abbrechen</button><button type="button" class="knopf klein" id="ssx-ja" style="border-color:#FF8A80;color:#FF8A80">Löschen</button></div></div>`;
    $modal.hidden = false;
    document.getElementById('ssx-nein').onclick = () => { $modal.hidden = true; };
    document.getElementById('ssx-ja').onclick = () => { $modal.hidden = true; aktion('slot_loeschen', { art: s.art, id: el.dataset.ssx }); };
  });
}
