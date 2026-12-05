// Karrieremodus: Einrichten, Übersicht (nächstes Match, Kalender, Order of Merit), Turnierbaum.
'use strict';
let karCfg = null;
const geldText = (g) => g >= 1e6 ? zahlDe(g / 1e6, 2) + ' Mio £' : g >= 1000 ? Math.round(g / 1000) + ' T £' : g + ' £';

function karriereSetupStart() {
  const p = profilListe[0];
  karCfg = { name: p ? p.name : '', spitzname: p ? p.spitzname || '' : '', land: p ? p.land || 'GER' : 'GER', walkon: p ? p.walkon || null : null, schwierigkeit: 'angepasst', niveau: 60, einstieg: 'qschool' };
  if (songs === null) songsLaden().then(() => { if (Z && Z.bildschirm === 'karriere_setup') karriereSetupRendern(); });
  profileLaden().then(() => { if (Z && Z.bildschirm === 'karriere_setup' && !karCfg.name && profilListe[0]) { const q = profilListe[0]; Object.assign(karCfg, { name: q.name, spitzname: q.spitzname || '', land: q.land || 'GER', walkon: q.walkon || null }); karriereSetupRendern(); } });
}
function karriereSetupRendern() {
  const c = karCfg;
  const stufen = [['angepasst', 'An meinen Average angepasst', 'Profis werfen um deinen Average herum, Nachwuchs und Amateure darunter'], ['leicht', 'Leicht', 'Profis werfen etwa 70 % ihrer echten Stärke (Littler ~ Ø 72)'], ['mittel', 'Mittel', 'etwa 80 % (Littler ~ Ø 83)'], ['schwer', 'Schwer', 'etwa 90 %'], ['echt', 'Echt', 'volle Stärke wie im Fernsehen']];
  $app.innerHTML = `<div class="seite">
    <div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab">Neue Karriere</div><div class="titel">Auf die Tour</div></div>
      <div style="display:flex;gap:12px"><button type="button" class="knopf" id="ks-menue">← Menü</button><button type="button" class="knopf haupt" id="ks-start">Karriere starten →</button></div></div>
    <div class="zwei">
      <div class="card block">
        <div class="gruppe"><div class="lab">Dein Spieler</div>
          ${profilListe.length ? `<div class="chips">${profilListe.slice(0, 8).map((p) => `<button type="button" class="chip${p.name === c.name ? ' an' : ''}" data-kp="${esc(p.name)}">${esc(p.name)}</button>`).join('')}</div>` : ''}
          <div class="zwei" style="gap:12px;grid-template-columns:repeat(auto-fit,minmax(200px,1fr))">
            <label class="mu-label">NAME<input type="text" id="ks-name" value="${esc(c.name)}" maxlength="16" autocomplete="off"></label>
            <label class="mu-label">SPITZNAME<input type="text" id="ks-spitz" value="${esc(c.spitzname)}" maxlength="20" placeholder="optional" autocomplete="off" class="klein"></label>
            <label class="mu-label">LAND<button type="button" class="land-knopf" id="ks-land">${c.land ? flagge(c.land, 30, 20) : ''}<span>${esc((LAENDER.find((l) => l[0] === c.land) || ['', 'Kein Land'])[1])}</span><span style="color:var(--dim)">▾</span></button></label>
          </div>
          <div style="display:flex;flex-direction:column;gap:6px"><span class="lab">WALK-ON</span>${songs && !songFehler ? (c.walkon
            ? `<button type="button" class="wo-zeile" id="ks-walk"><span class="mini"><i style="height:10px"></i><i style="height:18px"></i><i style="height:13px"></i></span><b style="font-weight:600">${esc(c.walkon.titel)}</b><span style="color:var(--muted)">${esc(c.walkon.artist)} · ab ${zeit(c.walkon.start || 0)}</span><span style="margin-left:auto;color:var(--muted)">Ändern</span></button>`
            : '<button type="button" class="wo-zeile leer" id="ks-walk">♪ Walk-on wählen</button>') : `<div style="font-size:14px;color:var(--muted)">${songs === null ? 'Walk-on-Playlist wird geladen …' : 'Walk-on-Playlist nicht erreichbar.'}</div>`}</div>
          <div style="font-size:14px;color:var(--muted)">Walk-on, Spitzname und Land werden auch im Spielerprofil gespeichert.</div></div>
      </div>
      <div class="card block">
        <div class="gruppe"><div class="lab">Schwierigkeit</div>
          <div style="display:flex;flex-direction:column;gap:8px">${stufen.map(([k, t, x]) => `<button type="button" class="ks-stufe${c.schwierigkeit === k ? ' an' : ''}" data-ks="${k}"><b>${t}</b><span>${x}</span></button>`).join('')}</div>
          ${c.schwierigkeit === 'angepasst' ? `<div class="stepper"><span>Dein Average ungefähr</span><span style="display:flex;align-items:center;gap:14px"><button type="button" data-kniv="-5" aria-label="weniger">−</button><span class="wert">${c.niveau}</span><button type="button" data-kniv="5" aria-label="mehr">+</button></span></div>
          <div style="font-size:14px;color:var(--muted);line-height:1.5">Damit werfen etwa: Littler Ø ${Math.round(c.niveau + 7)}, Profis aus der Mitte Ø ${Math.round(c.niveau - 4)}, Tour-Nachwuchs Ø ${Math.round(c.niveau - 12)}, Q-School-Gegner Ø ${Math.round(c.niveau - 19)}. Lässt sich später in der Karriere ändern.</div>` : ''}</div>
        <div class="gruppe"><div class="lab">Einstieg</div><div class="chips">${chip('kein', 'qschool', c.einstieg, 'Über die Q-School')}${chip('kein', 'direkt', c.einstieg, 'Direkt auf die Tour')}</div>
          <div style="font-size:14px;color:var(--muted);line-height:1.55">${c.einstieg === 'direkt' ? 'Du startest mit Tour Card auf dem letzten Platz der Weltrangliste.' : 'Q-School light: zwei Turniertage mit je 64 Spielern. Erreichst du an einem Tag das Halbfinale, hast du die Tour Card. Sonst spielst du ein Jahr Challenge Tour.'}</div></div>
        <div style="font-size:14px;color:var(--muted);line-height:1.55">Eine Saison: 12 Turniere (Players Championships, European Tour, UK Open, Matchplay, Grand Prix, Grand Slam, Players Championship Finals, WM) und die Premier League für die Top 8. Wer nach 2 Saisons nicht in den Top 64 steht, verliert die Tour Card.</div>
      </div></div></div>`;
  document.getElementById('ks-menue').onclick = () => aktion('menue');
  document.getElementById('ks-name').oninput = (e) => { c.name = e.target.value; };
  document.getElementById('ks-spitz').oninput = (e) => { c.spitzname = e.target.value; };
  document.getElementById('ks-land').onclick = () => landWaehlen(c, karriereSetupRendern);
  const kw = document.getElementById('ks-walk'); if (kw) kw.onclick = () => pickerOeffnen(c, karriereSetupRendern);
  $app.querySelectorAll('[data-kniv]').forEach((el) => el.onclick = () => { c.niveau = Math.max(20, Math.min(110, c.niveau + +el.dataset.kniv)); karriereSetupRendern(); });
  $app.querySelectorAll('[data-kp]').forEach((el) => el.onclick = () => { const p = profilListe.find((x) => x.name === el.dataset.kp); Object.assign(c, { name: p.name, spitzname: p.spitzname || '', land: p.land || 'GER', walkon: p.walkon || null }); karriereSetupRendern(); });
  $app.querySelectorAll('[data-g=kein]').forEach((el) => el.onclick = () => { c.einstieg = el.dataset.w; karriereSetupRendern(); });
  $app.querySelectorAll('[data-ks]').forEach((el) => el.onclick = () => { c.schwierigkeit = el.dataset.ks; karriereSetupRendern(); });
  document.getElementById('ks-start').onclick = () => { if (!(c.name || '').trim()) { document.getElementById('ks-name').focus(); return; } aktion('karriere_neu', { config: c }); };
}

const KAR_ART = { pc: ['PLAYERS CH.', '#9AA8A1'], et: ['EURO TOUR', '#6FB7FF'], major: ['MAJOR', '#FFB547'], wm: ['WM', '#F2C14E'],
  pl: ['PREMIER LEAGUE', '#B98CFF'], plo: ['PREMIER LEAGUE', '#B98CFF'], qs: ['Q-SCHOOL', '#3DFF8A'], ct: ['CHALLENGE', '#9AA8A1'] };
let karTab = 'welt';
function karriereRendern() {
  const k = Z.karriere;
  if (!k) return;
  const nm = k.naechstes, t = k.turnier, v = k.vorschau;
  const artTag = (a) => { const [txt, f] = KAR_ART[a] || ['', 'var(--muted)']; return `<span style="font-size:11px;font-weight:800;letter-spacing:2px;color:${f}">${txt}</span>`; };
  let karte;
  if (nm) {
    const plFarbe = nm.art === 'pl' || nm.art === 'plo' ? '#B98CFF' : 'var(--accent)';
    karte = `<div class="card kar-haupt" style="border-color:${plFarbe}"><div class="lab" style="color:${plFarbe}">Nächstes Match · ${esc(nm.turnier)} · ${esc(nm.rundenname)}</div>
      <div style="display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:center;gap:16px"><span class="num kar-n">${esc(k.name)}</span><span style="color:var(--dim);font-size:18px">vs</span><span class="num kar-n" style="color:var(--amber);text-align:right">${esc(nm.gegner)}</span></div>
      <div style="display:flex;justify-content:space-between;font-size:15px;color:var(--muted)"><span>${k.karte ? 'Platz ' + k.rang + ' der Weltrangliste' : 'Ohne Tour Card'}</span><span>Gegner Ø ~${Math.round(nm.staerke)}</span></div>
      <div style="font-size:15px;color:#C9D3CE">First to ${nm.ziel} Legs${nm.double_in ? ' · <b style="color:var(--amber)">Double-In</b>' : ''} · mit Walk-ons, MC und Ausbullen</div>
      <button type="button" class="knopf haupt" id="k-spielen" style="width:100%">Match starten</button></div>`;
  } else if (t && !t.fertig) {
    karte = `<div class="card kar-haupt"><div class="lab">${esc(t.name)} · ${esc(t.runde)}</div><div class="num kar-n" style="font-size:40px">${t.mensch ? 'Ausgeschieden' : 'Nicht dabei'}</div>
      <div style="font-size:15px;color:var(--muted)">Der Rest wird simuliert.</div><button type="button" class="knopf haupt" id="k-turnier" style="width:100%">Zu Ende spielen lassen</button></div>`;
  } else if (t && t.fertig) {
    const sieg = t.sieger === k.name;
    karte = `<div class="card kar-haupt"><div class="lab" style="color:var(--amber)">${esc(t.name)} beendet</div><div class="num kar-n" style="font-size:48px">${sieg ? '🏆 Turniersieg!' : 'Sieger: ' + esc(t.sieger)}</div>
      ${k.karte && k.rang ? `<div style="font-size:15px;color:var(--muted)">Du bist jetzt Platz ${k.rang} der Weltrangliste${k.rang_vorher && k.rang_vorher !== k.rang ? ` (vorher ${k.rang_vorher})` : ''}.</div>` : ''}
      <button type="button" class="knopf haupt" id="k-turnier" style="width:100%">Weiter</button></div>`;
  } else {
    karte = `<div class="card kar-haupt"><div style="display:flex;gap:12px;align-items:center">${artTag(v.art)}<span class="lab" style="color:var(--muted)">Saison ${k.saison} · als Nächstes</span></div>
      <div class="num kar-n" style="font-size:48px">${esc(v.name)}</div>
      <div style="font-size:15px;color:#C9D3CE">${v.ort ? esc(v.ort) + ' · ' : ''}${v.feld} Spieler · ${esc(v.format)}${v.double_in ? ' · Double-In' : ''}${v.preis ? ' · Siegprämie ' + geldText(v.preis) : ''}</div>
      ${v.art === 'qs' ? `<div style="font-size:15px;color:var(--muted);line-height:1.5">Tag ${k.qs_tag} von 2. Wer an einem der Tage das Halbfinale erreicht, bekommt die Tour Card.</div>` : ''}
      ${v.hinweis ? `<div style="font-size:15px;color:${v.dabei ? 'var(--muted)' : 'var(--amber)'}">${esc(v.hinweis)}${v.dabei ? '' : ' Du bist nicht dabei, das Turnier läuft ohne dich.'}</div>` : (!v.dabei ? '<div style="font-size:15px;color:var(--amber)">Du bist nicht dabei, das Turnier läuft ohne dich.</div>' : '')}
      <button type="button" class="knopf haupt" id="k-turnier" style="width:100%">${v.dabei || (v.art === 'pc' || v.art === 'et') ? 'Starten' : 'Simulieren'}</button></div>`;
  }
  const meld = (k.meldungen || []).map((m) => `<div class="card" style="padding:14px 18px;border:2px solid var(--amber);color:var(--amber);font-weight:600">${esc(m)}</div>`).join('');
  const kal = k.phase === 'qschool'
    ? `<div class="kar-k jetzt"><i style="background:#3DFF8A"></i>${artTag('qs')}<span><b>Q-School light</b> <span style="color:var(--muted)">Tag ${k.qs_tag} von 2 · 64 Spieler · Halbfinale = Tour Card</span></span><span></span></div>`
      + k.kalender.map((e) => `<div class="kar-k offen"><i style="background:${(KAR_ART[e.art] || [])[1]}"></i>${artTag(e.art)}<span>${esc(e.name)}</span><span></span></div>`).join('')
    : k.kalender.map((e) => `<div class="kar-k ${e.stand}"><i style="background:${(KAR_ART[e.art] || [])[1]}"></i>${artTag(e.art)}<span><b>${esc(e.name)}</b>${e.ort && e.art !== 'pl' ? ` <span style="color:var(--muted)">${esc(e.ort)}</span>` : ''}</span>
      <span style="text-align:right;${e.sieg ? 'color:var(--amber);font-weight:700' : e.stand === 'jetzt' ? 'color:var(--amber);font-weight:800' : ''}">${esc(e.status || '')}${e.betrag ? ' · ' + geldText(e.betrag) : ''}</span></div>`).join('');
  const zeile = (z, wert) => z.luecke ? '<div class="kar-r" style="color:var(--dim)"><span></span><span>…</span></div>'
    : `<div class="kar-r${z.ich ? ' ich' : ''}"><span class="num" style="font-weight:800;font-size:22px;color:${z.ich ? 'var(--accent)' : 'var(--muted)'}">${z.platz}</span><span style="display:flex;align-items:center;gap:10px;min-width:0">${z.land ? flagge(z.land, 24, 16) : ''}<span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(z.name)}</span></span><span style="text-align:right">${wert}</span></div>`;
  const tabs = [['welt', 'Weltrangliste'], ['pro', 'Pro Tour']].concat(k.pl ? [['pl', 'Premier League']] : []).concat(k.ct ? [['ct', 'Challenge Tour']] : []);
  if (!tabs.some(([id]) => id === karTab)) karTab = 'welt';
  let liste, unter;
  if (karTab === 'welt') { liste = k.tabelle.map((z) => zeile(z, geldText(z.geld))).join(''); unter = 'Preisgeld der letzten 2 Saisons · entscheidet über Matchplay, Grand Prix, WM und Premier League'; }
  else if (karTab === 'pro') { liste = k.protour.map((z) => zeile(z, geldText(z.geld))).join(''); unter = 'Nur Players Championships und European Tour dieser Saison · Top 32 spielen die Players Championship Finals'; }
  else if (karTab === 'pl') {
    liste = k.pl.tabelle.map((z, i) => `<div class="kar-r${z.ich ? ' ich' : ''}" style="${i === 4 ? 'border-top:2px dashed #B98CFF' : ''}"><span class="num" style="font-weight:800;font-size:22px;color:${i < 4 ? '#B98CFF' : 'var(--muted)'}">${i + 1}</span><span style="display:flex;align-items:center;gap:10px">${z.land ? flagge(z.land, 24, 16) : ''}${esc(z.name)}</span><span style="text-align:right"><span style="color:var(--muted);font-size:14px;margin-right:14px">${z.legs > 0 ? '+' : ''}${z.legs}</span><b class="num" style="font-size:22px">${z.punkte}</b></span></div>`).join('');
    unter = k.pl.champion ? `Premier-League-Sieger: ${esc(k.pl.champion)}` : `Nach ${k.pl.abend} von 7 Abenden · Top 4 in die Play-offs${k.pl.dabei ? '' : ' · du bist diese Saison nicht dabei'}`;
  } else {
    liste = k.ct.map(([n, g], i) => `<div class="kar-r${n === k.name ? ' ich' : ''}"><span class="num" style="font-weight:800;font-size:22px;color:${i < 2 ? 'var(--accent)' : 'var(--muted)'}">${i + 1}</span><span>${esc(n)}</span><span style="text-align:right">${geldText(g)}</span></div>`).join('') || '<div style="color:var(--muted);padding:10px 0">Noch keine Challenge-Tour-Turniere gespielt.</div>';
    unter = 'Die zwei Besten bekommen am Saisonende eine Tour Card';
  }
  const stand = [[k.karte ? '#' + k.rang : '–', 'Weltrangliste', 'var(--accent)'], [k.protour_rang ? '#' + k.protour_rang : '–', 'Pro Tour', 'var(--text)']]
    .concat(k.pl && k.pl.dabei ? [[(k.pl.tabelle.findIndex((z) => z.ich) + 1) + '.', 'Premier League', '#B98CFF']] : [])
    .concat(!k.karte ? [[geldText(k.ct_geld || 0), 'Challenge Tour', 'var(--text)']] : []);
  const diff = k.rang_vorher && k.rang ? k.rang_vorher - k.rang : 0;
  $app.innerHTML = `<div class="seite">
    <div class="seitenkopf"><div style="display:flex;align-items:baseline;gap:18px;flex-wrap:wrap"><div class="titel">Karriere</div><div style="font-size:18px;color:var(--muted)">${esc(k.name)}${k.spitzname ? ' „' + esc(k.spitzname) + '“' : ''} · Saison ${k.saison}</div></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap"><span class="pill">${k.karte ? 'Tour Card' : 'Ohne Tour Card'}</span><button type="button" class="knopf klein" id="k-einst">${k.stufe === 'angepasst' ? 'Dein Ø ' + k.niveau : 'Schwierigkeit: ' + esc(k.schwierigkeit)} · Walk-on</button>${t ? '<button type="button" class="knopf klein" id="k-baum">Turnierbaum</button>' : ''}<button type="button" class="knopf klein" id="k-neu">Neue Karriere</button><button type="button" class="knopf klein" id="k-menue">← Menü</button></div></div>
    <div class="kar-raster">
      <div style="display:flex;flex-direction:column;gap:18px">${meld}${karte}
        <div class="card" style="padding:18px 20px;display:flex;flex-direction:column;gap:5px"><div class="lab" style="padding-bottom:6px">${k.phase === 'qschool' ? 'Q-School, danach die Saison' : 'Saisonkalender'}</div>${kal}</div></div>
      <div style="display:flex;flex-direction:column;gap:18px">
        <div class="card" style="padding:18px 22px;display:flex;gap:30px;align-items:flex-end;flex-wrap:wrap">${stand.map(([w, l, f]) => `<div style="display:flex;flex-direction:column;gap:2px"><span class="num" style="font-weight:800;font-size:44px;line-height:1;color:${f}">${w}</span><span style="font-size:12px;color:var(--muted)">${l}</span></div>`).join('')}
          ${diff ? `<span style="margin-left:auto;font-size:14px;color:${diff > 0 ? 'var(--accent)' : '#FF8A80'}">${diff > 0 ? '▲' : '▼'} ${Math.abs(diff)} Plätze</span>` : ''}</div>
        ${k.mc_titel && k.mc_titel.length ? `<div class="card" style="padding:14px 20px;display:flex;gap:14px;align-items:center"><span class="lab">MC beim Walk-on</span><span style="color:var(--amber);font-weight:700;letter-spacing:1px">„${esc(k.mc_titel.join(' … and '))}“</span></div>` : ''}
        <div class="card" style="padding:18px 22px;display:flex;flex-direction:column">
          <div class="chips" style="padding-bottom:10px">${tabs.map(([id, l]) => `<button type="button" class="chip${karTab === id ? ' an' : ''}" data-ktab="${id}">${l}</button>`).join('')}</div>
          <div style="font-size:13px;color:var(--dim);padding-bottom:8px">${unter}</div>
          ${liste}
          <div style="padding-top:16px;display:flex;gap:8px;flex-wrap:wrap">${k.erfolge.map((e) => `<span class="kar-e${e.erreicht ? ' an' : ''}">${e.erreicht ? '✓ ' : ''}${esc(e.name)}</span>`).join('')}</div>
          ${k.titel.length ? `<div style="padding-top:10px;font-size:14px;color:var(--amber)">${k.titel.length} ${k.titel.length === 1 ? 'Titel' : 'Titel'}: ${Object.entries(k.titel.reduce((o, x) => { const n = x.turnier.replace(/ \d+$/, ''); o[n] = (o[n] || 0) + 1; return o; }, {})).map(([n, z]) => (z > 1 ? z + '× ' : '') + esc(n)).join(' · ')}</div>` : ''}
        </div></div></div></div>`;
  const b = (id, f) => { const el = document.getElementById(id); if (el) el.onclick = f; };
  b('k-menue', () => aktion('menue'));
  b('k-spielen', () => aktion('karriere_spielen'));
  b('k-turnier', () => aktion('karriere_turnier'));
  b('k-baum', turnierbaumZeigen);
  b('k-einst', () => karriereEinstellungen(k));
  $app.querySelectorAll('[data-ktab]').forEach((el) => el.onclick = () => { karTab = el.dataset.ktab; karriereRendern(); });
  b('k-neu', () => {
    $modal.innerHTML = `<div class="card box"><div class="lab" style="color:var(--amber)">Neue Karriere starten?</div><div style="font-size:16px;line-height:1.5">Die aktuelle Karriere (Saison ${k.saison}) wird dabei gelöscht.</div>
      <div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="knopf klein" id="kn-nein">Abbrechen</button><button type="button" class="knopf klein" id="kn-ja" style="border-color:#FF8A80;color:#FF8A80">Löschen und neu</button></div></div>`;
    $modal.hidden = false;
    document.getElementById('kn-nein').onclick = () => { $modal.hidden = true; };
    document.getElementById('kn-ja').onclick = async () => { $modal.hidden = true; await aktion('karriere_loeschen'); aktion('karriere_setup'); };
  });
}
function turnierbaumZeigen() {
  const t = Z.karriere && Z.karriere.turnier;
  if (!t) return;
  const ich = Z.karriere.name;
  const gruppen = (t.gruppen || []).map((g) => `<div style="display:flex;flex-direction:column;gap:6px;min-width:220px"><div class="lab">Gruppe ${g.name}</div>${g.tabelle.map((z, i) => `<div style="display:flex;justify-content:space-between;gap:8px;font-size:14px;${z.name === ich ? 'color:var(--accent);font-weight:700' : i < 2 ? '' : 'color:var(--muted)'}"><span>${i + 1}. ${esc(z.name)}</span><span>${z.siege} S · ${z.legs > 0 ? '+' : ''}${z.legs}</span></div>`).join('')}</div>`).join('');
  const spalten = gruppen + t.runden.map((r, i) => `<div style="display:flex;flex-direction:column;gap:8px;min-width:200px"><div class="lab">${esc(t.rundennamen[i])}</div>${r.map((m) => {
    const z = (n, k) => `<div style="display:flex;justify-content:space-between;gap:8px;${m.sieger === n ? 'color:var(--text);font-weight:600' : 'color:var(--muted)'}${n === ich ? ';color:var(--accent)' : ''}"><span>${esc(n)}</span><span>${m.stand ? m.stand[k] : ''}</span></div>`;
    return `<div style="padding:8px 10px;border:1px solid var(--line);border-radius:6px;background:var(--bg);font-size:14px">${z(m.a, 0)}${z(m.b, 1)}</div>`;
  }).join('')}</div>`).join('');
  $modal.innerHTML = `<div class="card box" style="width:min(1300px,96vw)"><div class="lab">${esc(t.name)} · Turnierbaum</div><div style="display:flex;gap:16px;overflow:auto;max-height:70vh">${spalten}</div><button type="button" class="knopf klein" id="tb-zu">Schließen</button></div>`;
  $modal.hidden = false;
  document.getElementById('tb-zu').onclick = () => { $modal.hidden = true; };
}

function karriereEinstellungen(k) {
  const c = { stufe: k.stufe, niveau: k.niveau, name: k.name, spitzname: k.spitzname, walkon: k.walkon };
  const zeichnen = () => {
    $modal.innerHTML = `<div class="card box" style="width:min(640px,94vw)"><div class="lab">Karriere-Einstellungen</div>
      <div class="chips">${[['angepasst', 'An meinen Average'], ['leicht', 'Leicht'], ['mittel', 'Mittel'], ['schwer', 'Schwer'], ['echt', 'Echt']].map(([w, t]) => `<button type="button" class="chip${c.stufe === w ? ' an' : ''}" data-kst="${w}">${t}</button>`).join('')}</div>
      ${c.stufe === 'angepasst' ? `<div class="stepper"><span>Dein Average ungefähr</span><span style="display:flex;align-items:center;gap:14px"><button type="button" data-kn="-5" aria-label="weniger">−</button><span class="wert">${c.niveau}</span><button type="button" data-kn="5" aria-label="mehr">+</button></span></div>` : ''}
      <div style="display:flex;flex-direction:column;gap:6px"><span class="lab">Walk-on in der Karriere</span>${c.walkon ? `<button type="button" class="wo-zeile" id="ke-walk"><b style="font-weight:600">${esc(c.walkon.titel)}</b><span style="color:var(--muted)">${esc(c.walkon.artist)}</span><span style="margin-left:auto;color:var(--muted)">Ändern</span></button>` : '<button type="button" class="wo-zeile leer" id="ke-walk">♪ Walk-on wählen</button>'}</div>
      <div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="knopf klein" id="ke-nein">Abbrechen</button><button type="button" class="knopf klein haupt" id="ke-ok">Speichern</button></div></div>`;
    $modal.hidden = false;
    $modal.querySelectorAll('[data-kst]').forEach((el) => el.onclick = () => { c.stufe = el.dataset.kst; zeichnen(); });
    $modal.querySelectorAll('[data-kn]').forEach((el) => el.onclick = () => { c.niveau = Math.max(20, Math.min(110, c.niveau + +el.dataset.kn)); zeichnen(); });
    document.getElementById('ke-walk').onclick = async () => { if (songs === null) await songsLaden(); pickerOeffnen(c, zeichnen); };
    document.getElementById('ke-nein').onclick = () => { $modal.hidden = true; karriereRendern(); };
    document.getElementById('ke-ok').onclick = async () => { $modal.hidden = true; await aktion('karriere_einstellen', { stufe: c.stufe, niveau: c.niveau, walkon: c.walkon }); karriereRendern(); };
  };
  zeichnen();
}
