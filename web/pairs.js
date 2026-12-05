// ============================================================ Pairs-WM (World Cup of Darts)
let pairsCfg = null;
function pairsSetupStart() {
  const erster = (profilListe[0] && profilListe[0].name) || '';
  pairsCfg = { land: 'GER', format: 'kurz', staerke: 'angepasst', niveau: 60, spieler: [{ name: erster }, { name: '' }] };
}
function pairsSetupRendern() {
  if (!pairsCfg) pairsSetupStart();
  const c = pairsCfg;
  const formate = [['kurz', 'Kurz', 'Ein Abend', 'Doppel: First to 3 Legs<br>Finale: First to 4 Legs'],
    ['mittel', 'Mittel', 'Wie im TV', 'Doppel: First to 4 Legs<br>Finale: First to 5 Legs']];
  const karte = ([w, t, sub, det]) => `<button type="button" data-pfmt="${w}" style="display:flex;flex-direction:column;align-items:flex-start;gap:6px;padding:18px 20px;border-radius:10px;border:2px solid ${c.format === w ? 'var(--accent)' : 'var(--line)'};background:${c.format === w ? 'var(--tint)' : 'var(--panel2)'};color:var(--text);text-align:left">
    <span class="num" style="font-weight:800;font-size:32px;text-transform:uppercase">${t}</span><span style="font-size:14px;color:var(--muted)">${sub}</span><span style="font-size:13px;color:#C9D3CE;line-height:1.6">${det}</span></button>`;
  const landName = (LAENDER.find((l) => l[0] === c.land) || ['', ''])[1];
  $app.innerHTML = `<div class="seite">
    <div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab" style="color:var(--amber)">Neue Pairs-WM</div><div class="titel">World Cup of Darts</div></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap"><button type="button" class="knopf" id="pw-zurueck">← Menü</button><button type="button" class="knopf haupt" id="pw-start">Turnier starten →</button></div></div>
    <div class="zwei" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr))">
      <div class="card block">
        <div class="gruppe"><div class="lab">Euer Team</div>
          <button type="button" class="land-knopf" id="pw-land" style="min-height:56px;font-size:18px">${flagge(c.land, 36, 24)}<span>${esc(landName)}</span><span style="color:var(--dim)">▾</span></button>
          ${c.spieler.map((p, i) => `<div class="team-kopf"><span class="lab">Spieler ${i + 1}</span><input type="text" data-pwname="${i}" value="${esc(p.name || '')}" placeholder="Spieler ${i + 1}" maxlength="16" autocomplete="off" list="profilnamen"></div>`).join('')}
          <div style="font-size:14px;color:var(--muted);line-height:1.5">Ihr spielt für ${esc(landName)}. Die Profis dieses Landes sind dann nicht dabei.</div></div>
        <div class="gruppe"><div class="lab">Turnierlänge</div><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px">${formate.map(karte).join('')}</div></div>
        <div class="gruppe"><div class="lab">Stärke der Profis</div>
          <div class="chips">${chip('pwst', 'angepasst', c.staerke, 'An unser Niveau angepasst')}${chip('pwst', 'original', c.staerke, 'Original (wie im TV)')}</div>
          ${c.staerke === 'angepasst' ? `<div class="stepper"><span>Euer Average ungefähr</span><span style="display:flex;align-items:center;gap:14px"><button type="button" data-pniv="-5" aria-label="weniger">−</button><span class="wert">${c.niveau}</span><button type="button" data-pniv="5" aria-label="mehr">+</button></span></div>` : ''}</div>
      </div>
      <div class="card block">
        <div class="lab">So läuft's</div>
        <div class="pw-regeln">
          <div><b>16 Nationen</b> mit je zwei Spielern. Die anderen 15 Teams sind Profi-Paare aus eurer WM-Spielerliste.</div>
          <div><b>Achtelfinale &amp; Viertelfinale:</b> Doppel. Ein gemeinsamer Rest, ihr werft abwechselnd je eine Aufnahme.</div>
          <div><b>Halbfinale &amp; Finale:</b> wie im Original. Erst zwei Einzel (Spieler 1 gegen Spieler 1, Spieler 2 gegen Spieler 2). Steht es 1:1, entscheidet das Doppel.</div>
          <div>Computer-Spiele werden Dart für Dart simuliert. Ihr spielt nur eure eigenen Matches.</div>
        </div>
      </div>
    </div></div>`;
  if (!document.getElementById('profilnamen')) { const dl = document.createElement('datalist'); dl.id = 'profilnamen'; document.body.appendChild(dl); }
  document.getElementById('profilnamen').innerHTML = profilListe.map((p) => `<option value="${esc(p.name)}">`).join('');
  $app.querySelectorAll('[data-pwname]').forEach((el) => el.oninput = () => { c.spieler[+el.dataset.pwname].name = el.value; });
  $app.querySelectorAll('[data-pfmt]').forEach((el) => el.onclick = () => { c.format = el.dataset.pfmt; pairsSetupRendern(); });
  $app.querySelectorAll('[data-g=pwst]').forEach((el) => el.onclick = () => { c.staerke = el.dataset.w; pairsSetupRendern(); });
  $app.querySelectorAll('[data-pniv]').forEach((el) => el.onclick = () => { c.niveau = Math.max(30, Math.min(110, c.niveau + +el.dataset.pniv)); pairsSetupRendern(); });
  document.getElementById('pw-land').onclick = () => landWaehlen(c, pairsSetupRendern);
  document.getElementById('pw-zurueck').onclick = () => aktion('menue');
  document.getElementById('pw-start').onclick = () => {
    c.spieler.forEach((p, i) => { p.name = (p.name || '').trim() || 'Spieler ' + (i + 1); });
    aktion('pairs_neu', { config: c });
  };
}

function pairsTeam(t, stand, sieg, gross) {
  if (!t) return `<div class="pw-t leer"><span style="color:var(--dim)">–</span></div>`;
  return `<div class="pw-t${t.mensch ? ' du' : ''}${sieg === false ? ' raus' : ''}${sieg ? ' sieg' : ''}${gross ? ' gross' : ''}">${flagge(t.land, gross ? 36 : 27, gross ? 24 : 18)}
    <div class="pw-tn"><div class="pw-land">${esc(t.name)}</div>${gross ? `<div class="pw-sp">${t.spieler.map((n) => esc(nachname(n))).join(' &amp; ')}</div>` : ''}</div>
    ${stand !== null && stand !== undefined ? `<b class="num">${stand}</b>` : ''}</div>`;
}
function pairsSpiel(s, live, gross) {
  const ga = s.sieger ? s.sieger === (s.a && s.a.id) : null, gb = s.sieger ? s.sieger === (s.b && s.b.id) : null;
  const st = s.stand;
  const teile = s.teile && s.teile.length && gross ? `<div class="pw-teile">${s.teile.map((te) => `<span class="${te.sieger === null ? 'offen' : ''}">${te.art === 'einzel' ? 'E' + (te.nr + 1) : 'D'}${te.stand ? ' ' + te.stand.join(':') : ''}</span>`).join('')}</div>` : '';
  return `<div class="pw-spiel${live ? ' live' : ''}">${pairsTeam(s.a, st ? st[0] : null, ga, gross)}${pairsTeam(s.b, st ? st[1] : null, gb, gross)}${teile}${live ? '<div class="wl">NÄCHSTES</div>' : ''}</div>`;
}
function pairsRendern() {
  const p = Z.pairs;
  if (!p) { $app.innerHTML = ''; return; }
  const nx = p.naechst;
  const spalten = p.rundennamen.map((rn, r) => {
    const spiele = p.runden[r] || Array.from({ length: 8 >> r }, () => null);
    return `<div class="pw-spalte r${r}"><div class="lab" style="text-align:center">${esc(rn)}</div><div class="pw-spiele">${spiele.map((s, i) => s ? pairsSpiel(s, nx && nx.runde === r && nx.index === i, r >= 1) : `<div class="pw-spiel leer">${pairsTeam(null)}${pairsTeam(null)}</div>`).join('')}</div></div>`;
  }).join('');
  let hero;
  if (p.fertig && p.champion) {
    hero = `<div class="pw-hero gold">${POKAL(70, true)}<div><div class="lab" style="color:var(--amber)">Weltmeister im Doppel</div><div class="num" style="font-weight:800;font-size:46px;text-transform:uppercase">${flagge(p.champion.land, 42, 28)} ${esc(p.champion.name)}</div><div style="color:var(--muted)">${p.champion.spieler.map(esc).join(' &amp; ')}</div></div>
      <div style="margin-left:auto;display:flex;gap:10px"><button type="button" class="knopf" id="pw-neu">Neue Pairs-WM</button></div></div>`;
  } else if (nx) {
    const wer = nx.namen ? `${esc(nx.namen[0])} <span style="color:var(--muted)">vs</span> ${esc(nx.namen[1])}` : `${esc(nx.a.name)} <span style="color:var(--muted)">vs</span> ${esc(nx.b.name)}`;
    hero = `<div class="pw-hero"><div style="display:flex;flex-direction:column;gap:6px;min-width:0"><div class="lab" style="color:var(--amber)">Nächstes Match · ${esc(nx.rundenname)} · ${esc(nx.art)}${nx.stand ? ' · Stand ' + nx.stand.join(':') : ''}</div>
      <div class="num" style="font-weight:800;font-size:44px;text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${wer}</div><div style="color:var(--muted)">${esc(nx.format)}${nx.namen ? '' : ' · Doppel: abwechselnd je eine Aufnahme'}</div></div>
      <button type="button" class="knopf haupt" id="pw-spielen" style="margin-left:auto">Match spielen →</button></div>`;
  } else {
    hero = `<div class="pw-hero"><div><div class="lab">Ausgeschieden</div><div style="font-size:18px">Die restlichen Spiele werden simuliert.</div></div><button type="button" class="knopf haupt" id="pw-weiter" style="margin-left:auto">Turnier zu Ende simulieren →</button></div>`;
  }
  $app.innerHTML = `<div class="seite pw-seite">
    <div class="seitenkopf"><div style="display:flex;flex-direction:column;gap:6px"><div class="lab" style="color:var(--amber)">Pairs-WM</div><div class="titel">World Cup of Darts</div></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap"><button type="button" class="knopf" id="pw-menue">← Menü</button><button type="button" class="knopf" id="pw-loeschen" style="color:#FF8A80">Turnier löschen</button></div></div>
    ${hero}
    <div class="pw-baum">${spalten}</div>
  </div>`;
  const b = (id, f) => { const el = document.getElementById(id); if (el) el.onclick = f; };
  b('pw-menue', () => aktion('menue'));
  b('pw-spielen', () => aktion('pairs_spielen'));
  b('pw-weiter', () => aktion('pairs_zurueck'));
  b('pw-neu', () => { pairsSetupStart(); aktion('pairs_setup'); });
  b('pw-loeschen', () => {
    $modal.innerHTML = `<div class="card box"><div class="lab">Pairs-WM löschen?</div><div style="font-size:15px;color:#C9D3CE;line-height:1.5">Das laufende Turnier wird gelöscht. Das lässt sich nicht rückgängig machen.</div>
      <div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" class="knopf klein" id="pwl-nein">Abbrechen</button><button type="button" class="knopf klein" id="pwl-ja" style="background:#E0474C;border-color:#E0474C;color:#fff;font-weight:700">Löschen</button></div></div>`;
    $modal.hidden = false;
    document.getElementById('pwl-nein').onclick = () => { $modal.hidden = true; };
    document.getElementById('pwl-ja').onclick = () => { $modal.hidden = true; aktion('pairs_loeschen'); };
  });
}
