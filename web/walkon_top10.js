// Walk-on der Top 10: Intro-Effekte laufen genau so lange wie die MC-Ansage, mit dem Namen (Refrain)
// kommt der grosse Effekt, und zum Ende des Walk-ons blendet alles aus.
let t10Uhren = [];
function top10WalkonRendern(w) {
  let box = document.getElementById('t10');
  if (!box || box.dataset.nr !== String(w.nr)) {
    t10Uhren.forEach(clearTimeout); t10Uhren = [];
    $app.innerHTML = `<div class="t10w t10-rahmen" id="t10" data-nr="${w.nr}"><div class="buehne2 t10-st" id="t10-st"><div class="t10-warten">♪ Musik startet …</div></div>
      <div class="t10-knoepfe"><button type="button" class="knopf klein" id="wo-menue">Menü</button><button type="button" class="knopf klein" id="skip">Überspringen (Leertaste)</button></div></div>`;
    skalieren();
    document.getElementById('skip').onclick = () => aktion('walkon_skip');
    document.getElementById('wo-menue').onclick = verlassenDialog;
    box = document.getElementById('t10');
  }
  // Erst wenn die Musik wirklich laeuft, startet das Design (sonst laeuft die Animation der Musik davon)
  if (w.laeuft && !box.dataset.los) {
    box.dataset.los = '1';
    const cap = (w.ansage || '').replace(/^\s+|\s+$/g, '');
    const html = (T10_VORLAGEN[w.thema] || '')
      .replace('@@SONG@@', esc(w.titel || '')).replace('@@ARTIST@@', esc(w.artist || ''))
      .replace('@@CAP@@', esc(cap));
    document.getElementById('t10-st').innerHTML = html;
    // Die Entwuerfe sind auf 6 s Intro gebaut: auf die echte Laenge bis zum Namen strecken/stauchen
    const intro = 1.2 + Math.max(3, (w.mc_dauer || 6)) - 0.4;
    const k = Math.max(0.6, Math.min(3, intro / 6));
    requestAnimationFrame(() => {
      const st = document.getElementById('t10-st');
      if (!st || !st.getAnimations) return;
      st.getAnimations({ subtree: true }).forEach((a) => { a.playbackRate = 1 / k; });
    });
  }
  // Mit dem Namen (Refrain): grosser Effekt in normalem Tempo, am Ende ausblenden
  const st = document.querySelector('#t10-st .t10st');
  if (st && w.refrain && !st.classList.contains('ref')) {
    st.classList.add('ref');
    const rest = Math.max(4, (w.rest || 10) - Math.max(0, Date.now() / 1000 - w.refrain));
    t10Uhren.push(setTimeout(() => st.classList.add('aus'), Math.max(0, rest - 1.3) * 1000));
  }
}
