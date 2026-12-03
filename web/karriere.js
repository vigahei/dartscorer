// Karrieremodus: Einrichten, Übersicht (nächstes Match, Kalender, Order of Merit), Turnierbaum.
'use strict';
let karCfg = null;
const geldText = (g) => g >= 1e6 ? zahlDe(g / 1e6, 2) + ' Mio £' : g >= 1000 ? Math.round(g / 1000) + ' T £' : g + ' £';

function karriereSetupStart() {
  const p = profilListe[0];
  karCfg = { name: p ? p.name : '', spitzname: p ? p.spitzname || '' : '', land: p ? p.land || 'GER' : 'GER', schwierigkeit: 'mittel' };
  profileLaden().then(() => { if (Z && Z.bildschirm === 'karriere_setup' && !karCfg.name && profilListe[0]) { const q = profilListe[0]; Object.assign(karCfg, { name: q.name, spitzname: q.spitzname || '', land: q.land || 'GER' }); karriereSetupRendern(); } });
}
function karriereSetupRendern() {
  const c = karCfg;
  const stufen = [['leicht', 'Leicht', 'Profis werfen etwa 70 % ihrer echten Stärke (Littler ~ Ø 72)'], ['mittel', 'Mittel', 'etwa 80 % (Littler ~ Ø 83)'], ['schwer', 'Schwer', 'etwa 90 %'], ['echt', 'Echt', 'volle Stärke wie im Fernsehen']];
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
          <div style="font-size:14px;color:var(--muted)">Walk-on, MC-Vorstellung und Statistik kommen aus dem Spielerprofil.</div></div>
      </div>
      <div class="card block">
        <div class="gruppe"><div class="lab">Schwierigkeit</div>
          <div style="display:flex;flex-direction:column;gap:8px">${stufen.map(([k, t, x]) => `<button type="button" class="ks-stufe${c.schwierigkeit === k ? ' an' : ''}" data-ks="${k}"><b>${t}</b><span>${x}</span></button>`).join('')}</div></div>
        <div style="font-size:14px;color:var(--muted);line-height:1.55">Du startest ganz unten in der Order of Merit. Eine Saison hat 7 Turniere, vom Players Championship bis zur Weltmeisterschaft. Für den World Matchplay brauchst du die Top 16, für die WM die Top 32.</div>
      </div></div></div>`;
  document.getElementById('ks-menue').onclick = () => aktion('menue');
  document.getElementById('ks-name').oninput = (e) => { c.name = e.target.value; };
  document.getElementById('ks-spitz').oninput = (e) => { c.spitzname = e.target.value; };
  document.getElementById('ks-land').onclick = () => landWaehlen(c, karriereSetupRendern);
  $app.querySelectorAll('[data-kp]').forEach((el) => el.onclick = () => { const p = profilListe.find((x) => x.name === el.dataset.kp); Object.assign(c, { name: p.name, spitzname: p.spitzname || '', land: p.land || 'GER' }); karriereSetupRendern(); });
  $app.querySelectorAll('[data-ks]').forEach((el) => el.onclick = () => { c.schwierigkeit = el.dataset.ks; karriereSetupRendern(); });
  document.getElementById('ks-start').onclick = () => { if (!(c.name || '').trim()) { document.getElementById('ks-name').focus(); return; } aktion('karriere_neu', { config: c }); };
}

function karriereRendern() {
  const k = Z.karriere;
  if (!k) return;
  const nm = k.naechstes, t = k.turnier, v = k.vorschau;
  let karte;
  if (nm) {
    karte = `<div class="card kar-haupt"><div class="lab" style="color:var(--accent)">Nächstes Match · ${esc(nm.turnier)} · ${esc(nm.rundenname)}</div>
      <div style="display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:center;gap:16px"><span class="num kar-n">${esc(k.name)}</span><span style="color:var(--dim);font-size:18px">vs</span><span class="num kar-n" style="color:var(--amber);text-align:right">${esc(nm.gegner)}</span></div>
      <div style="display:flex;justify-content:space-between;font-size:15px;color:var(--muted)"><span>Platz ${k.rang} der Order of Merit</span><span>Bot-Stärke Ø ~${Math.round(nm.staerke)}</span></div>
      <div style="font-size:15px;color:#C9D3CE">First to ${nm.ziel} Legs (Best of ${2 * nm.ziel - 1}) · mit Walk-ons, MC und Ausbullen</div>
      <button type="button" class="knopf haupt" id="k-spielen" style="width:100%">Match starten</button></div>`;
  } else if (t && !t.fertig) {
    karte = `<div class="card kar-haupt"><div class="lab">${esc(t.name)} · ${esc(t.runde)}</div><div class="num kar-n" style="font-size:40px">${t.mensch ? 'Ausgeschieden' : 'Nicht qualifiziert'}</div>
      <div style="font-size:15px;color:var(--muted)">Der Rest des Turniers wird simuliert.</div><button type="button" class="knopf haupt" id="k-turnier" style="width:100%">Turnier zu Ende spielen lassen</button></div>`;
  } else if (t && t.fertig) {
    karte = `<div class="card kar-haupt"><div class="lab" style="color:var(--amber)">${esc(t.name)} beendet</div><div class="num kar-n" style="font-size:52px">${t.sieger === k.name ? '🏆 Turniersieg!' : 'Sieger: ' + esc(t.sieger)}</div>
      <div style="font-size:15px;color:var(--muted)">Du bist jetzt auf Platz ${k.rang}${k.rang_vorher && k.rang_vorher !== k.rang ? ` (vorher ${k.rang_vorher})` : ''}.</div><button type="button" class="knopf haupt" id="k-turnier" style="width:100%">Weiter zum nächsten Turnier</button></div>`;
  } else {
    karte = `<div class="card kar-haupt"><div class="lab" style="color:var(--accent)">Saison ${k.saison} · als Nächstes</div><div class="num kar-n" style="font-size:52px">${esc(v.name)}</div>
      <div style="font-size:15px;color:#C9D3CE">${v.feld} Spieler · ${esc(v.format)} · Siegprämie ${geldText(v.preis)}</div>
      ${v.dabei ? '' : `<div style="font-size:15px;color:var(--amber)">Nur die Top ${v.quali} sind dabei – du bist Platz ${k.rang}. Das Turnier läuft ohne dich.</div>`}
      <button type="button" class="knopf haupt" id="k-turnier" style="width:100%">${v.dabei ? 'Turnier starten' : 'Turnier simulieren'}</button></div>`;
  }
  const kal = k.kalender.map((e) => `<div class="kar-t ${e.art}"><span>${esc(e.name)}</span><span style="text-align:right;${e.sieg ? 'color:var(--amber);font-weight:700' : e.art === 'jetzt' ? 'color:var(--accent)' : ''}">${esc(e.status)}${e.betrag ? ' · +' + geldText(e.betrag) : ''}</span></div>`).join('');
  const tab = k.tabelle.map((z) => z.luecke ? '<div class="kar-r" style="color:var(--dim)"><span>…</span></div>'
    : `<div class="kar-r${z.ich ? ' ich' : ''}"><span class="num" style="font-weight:800;font-size:22px;color:${z.ich ? 'var(--accent)' : 'var(--muted)'}">${z.platz}</span><span>${esc(z.name)}</span><span style="text-align:right">${geldText(z.geld)}</span></div>`).join('');
  const diff = k.rang_vorher ? k.rang_vorher - k.rang : 0;
  $app.innerHTML = `<div class="seite">
    <div class="seitenkopf"><div style="display:flex;align-items:baseline;gap:18px;flex-wrap:wrap"><div class="titel">Karriere</div><div style="font-size:18px;color:var(--muted)">${esc(k.name)}${k.spitzname ? ' „' + esc(k.spitzname) + '“' : ''} · Saison ${k.saison}</div></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap"><span class="pill">Schwierigkeit: ${esc(k.schwierigkeit)}</span>${t ? '<button type="button" class="knopf klein" id="k-baum">Turnierbaum</button>' : ''}<button type="button" class="knopf klein" id="k-neu">Neue Karriere</button><button type="button" class="knopf klein" id="k-menue">← Menü</button></div></div>
    <div class="kar-raster">
      <div style="display:flex;flex-direction:column;gap:18px">${karte}
        <div class="card" style="padding:20px 24px;display:flex;flex-direction:column;gap:8px"><div class="lab">Saisonkalender</div>${kal}</div></div>
      <div class="card" style="padding:20px 24px;display:flex;flex-direction:column">
        <div style="display:flex;justify-content:space-between;align-items:center;padding-bottom:10px"><div class="lab">Order of Merit</div><div style="font-size:13px;color:var(--dim)">Preisgeld der letzten 2 Saisons</div></div>
        ${tab}
        <div style="display:flex;justify-content:space-between;padding-top:12px;font-size:15px;color:var(--muted)"><span>Dein Preisgeld: <b style="color:var(--text)">${geldText(k.geld)}</b></span>${diff ? `<span style="color:${diff > 0 ? 'var(--accent)' : '#FF8A80'}">${diff > 0 ? '▲' : '▼'} ${Math.abs(diff)} Plätze seit dem letzten Turnier</span>` : ''}</div>
        <div style="margin-top:auto;padding-top:16px;display:flex;gap:8px;flex-wrap:wrap">${k.erfolge.map((e) => `<span class="kar-e${e.erreicht ? ' an' : ''}">${e.erreicht ? '✓ ' : ''}${esc(e.name)}</span>`).join('')}</div>
        ${k.titel.length ? `<div style="padding-top:10px;font-size:14px;color:var(--amber)">Titel: ${k.titel.map((x) => esc(x.turnier) + ' (Saison ' + x.saison + ')').join(', ')}</div>` : ''}
      </div></div></div>`;
  const b = (id, f) => { const el = document.getElementById(id); if (el) el.onclick = f; };
  b('k-menue', () => aktion('menue'));
  b('k-spielen', () => aktion('karriere_spielen'));
  b('k-turnier', () => aktion('karriere_turnier'));
  b('k-baum', turnierbaumZeigen);
  b('k-neu', () => {
    $modal.innerHTML = `<div class="card box"><div class="lab" style="color:var(--amber)">Neue Karriere starten?</div><div style="font-size:16px;line-height:1.5">Die aktuelle Karriere (Saison ${k.saison}, Platz ${k.rang}) wird dabei gelöscht.</div>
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
  const spalten = t.runden.map((r, i) => `<div style="display:flex;flex-direction:column;gap:8px;min-width:200px"><div class="lab">${esc(t.rundennamen[i])}</div>${r.map((m) => {
    const z = (n, k) => `<div style="display:flex;justify-content:space-between;gap:8px;${m.sieger === n ? 'color:var(--text);font-weight:600' : 'color:var(--muted)'}${n === ich ? ';color:var(--accent)' : ''}"><span>${esc(n)}</span><span>${m.stand ? m.stand[k] : ''}</span></div>`;
    return `<div style="padding:8px 10px;border:1px solid var(--line);border-radius:6px;background:var(--bg);font-size:14px">${z(m.a, 0)}${z(m.b, 1)}</div>`;
  }).join('')}</div>`).join('');
  $modal.innerHTML = `<div class="card box" style="width:min(1300px,96vw)"><div class="lab">${esc(t.name)} · Turnierbaum</div><div style="display:flex;gap:16px;overflow:auto;max-height:70vh">${spalten}</div><button type="button" class="knopf klein" id="tb-zu">Schließen</button></div>`;
  $modal.hidden = false;
  document.getElementById('tb-zu').onclick = () => { $modal.hidden = true; };
}
