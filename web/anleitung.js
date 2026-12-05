// Spielanleitungen: Schritt für Schritt, erreichbar über „So geht's“ beim Einrichten
const ANLEITUNG = {
  x01: { dauer: '1 bis 8 Spieler · 501 dauert ca. 10 Minuten pro Leg', schritte: [
    ['Ziel', 'Jeder startet mit 501 Punkten (oder 101 bis 1001) und muss als Erster genau auf null kommen.'],
    ['Werfen', 'Pro Aufnahme wirfst du 3 Darts. Alle Treffer werden von deinem Rest abgezogen. Triple zählt dreifach, Double doppelt.'],
    ['Auschecken', 'Der letzte Dart muss ein Double treffen (Double Out). Bull zählt als Double 25. Die App zeigt dir oben rechts einen Checkout-Weg.'],
    ['Überworfen', 'Kommst du unter null, auf genau 1 oder ohne Double auf null, ist die Aufnahme „Bust“: alles zählt nicht, der Rest bleibt.'],
    ['Gewinnen', 'Wer zuerst auf null checkt, gewinnt das Leg. Wer die vereinbarten Legs (oder Sets) holt, gewinnt das Match.']],
    beispiel: ['Rest 40, du wirfst D20: genau null, Leg gewonnen.', 'Rest 40, du wirfst 20, 18: Rest 2 bleibt, du brauchst D1.', 'Rest 32, du wirfst 20 und 13: unter null, Bust, Rest bleibt 32.'] },
  cricket: { dauer: '2 Spieler oder mehr · ca. 10 Minuten', schritte: [
    ['Ziel', 'Du musst die 15 bis 20 und das Bull schließen und dabei mindestens so viele Punkte haben wie dein Gegner.'],
    ['Zahlen treffen', 'Jede Zahl braucht 3 Treffer. Single zählt 1, Double 2, Triple 3. Ein Triple 20 schließt die 20 also auf einen Schlag.'],
    ['Punkte machen', 'Ist eine Zahl bei dir zu, beim Gegner aber noch offen, bekommst du für jeden weiteren Treffer ihren Wert als Punkte.'],
    ['Zahl zumachen', 'Hat auch der Gegner die Zahl geschlossen, ist sie tot. Treffer darauf zählen dann nicht mehr.'],
    ['Gewinnen', 'Wer zuerst alles geschlossen hat und gleich viele oder mehr Punkte hat, gewinnt das Leg.']],
    beispiel: ['Strich = 1 Treffer, Kreuz = 2, Kreis = geschlossen.', 'Variante „Ohne Punkte“: nur schließen, wer zuerst alles zu hat, gewinnt.', 'Variante „Cut-Throat“: deine Punkte werden dem Gegner aufgeschrieben, wenig Punkte ist gut.'], cricket: true },
  atc: { dauer: 'Allein oder zu mehreren · ca. 5 Minuten', schritte: [
    ['Ziel', 'Der Reihe nach die 1 bis 20 treffen und zum Schluss das Bull.'],
    ['Werfen', 'Pro Aufnahme 3 Darts. Triffst du deine aktuelle Zahl, geht es mit der nächsten weiter, auch noch im selben Wurf.'],
    ['Springen (Option)', 'Ist „Double/Triple springt weiter“ an, bringt ein Double 2 Zahlen weiter und ein Triple 3.'],
    ['Gewinnen', 'Wer zuerst das Bull trifft, gewinnt. Allein spielst du gegen deine Bestzeit in Darts.']],
    beispiel: ['Du bist bei der 7 und triffst 7, 8, 3: weiter bei der 9.', 'Mit Springen: T7 bringt dich direkt zur 10.'] },
  shanghai: { dauer: 'Allein oder zu mehreren · ca. 7 Minuten', schritte: [
    ['Ziel', 'Am Ende die meisten Punkte haben.'],
    ['Runden', 'In Runde 1 zählt nur die 1, in Runde 2 nur die 2 und so weiter, je nach Einstellung 7 oder 20 Runden.'],
    ['Punkte', 'Single zählt die Zahl einfach, Double doppelt, Triple dreifach. Alles andere zählt nichts.'],
    ['Shanghai', 'Triffst du in einer Aufnahme Single, Double und Triple der Rundenzahl, ist das ein Shanghai: sofort gewonnen.'],
    ['Gewinnen', 'Ohne Shanghai gewinnt nach der letzten Runde, wer die meisten Punkte hat.']],
    beispiel: ['Runde 5: S5, T5, 12 = 5 + 15 = 20 Punkte.', 'Runde 3: S3, D3, T3 = Shanghai, Spiel vorbei.'] },
  killer: { dauer: '2 bis 8 Spieler · ca. 10 Minuten', schritte: [
    ['Deine Zahl', 'Jeder bekommt zu Beginn eine eigene Zahl, sie steht auf dem TV neben deinem Namen.'],
    ['Killer werden', 'Triff das Double deiner eigenen Zahl. Dann bist du Killer.'],
    ['Leben nehmen', 'Als Killer nimmst du anderen mit dem Double ihrer Zahl ein Leben. Nur Doubles zählen, Single und Triple nicht.'],
    ['Vorsicht', 'Triffst du als Killer dein eigenes Double, verlierst du selbst ein Leben.'],
    ['Gewinnen', 'Wer keine Leben mehr hat, ist raus. Der Letzte, der übrig bleibt, gewinnt.']],
    beispiel: ['Erik hat die 14, du die 9. Du triffst D9: du bist Killer.', 'Danach D14: Erik verliert ein Leben.'] },
  bobs27: { dauer: 'Training allein · ca. 10 Minuten', schritte: [
    ['Start', 'Du beginnst mit 27 Punkten.'],
    ['Runden', 'In jeder Runde wirfst du 3 Darts auf ein Double: erst D1, dann D2 und so weiter bis D20, zum Schluss Bull.'],
    ['Treffer', 'Jeder Treffer bringt den Wert des Doubles, also bei D8 je 16 Punkte.'],
    ['Daneben', 'Triffst du in einer Runde gar nicht, wird der Wert des Doubles einmal abgezogen.'],
    ['Ende', 'Fällst du unter 0, ist Schluss. Schaffst du alle Runden, zählt dein Endstand, je höher, desto besser.']],
    beispiel: ['Runde D3 (Wert 6): zwei Treffer = +12.', 'Runde D10 (Wert 20): kein Treffer = −20.'] },
  121: { dauer: 'Checkout-Training · allein oder zu mehreren', schritte: [
    ['Ziel', 'Checke 121 mit höchstens 9 Darts aus, also in 3 Aufnahmen, mit Double zum Schluss.'],
    ['Geschafft', 'Klappt es, ist dein nächstes Ziel eine Zahl höher: 122.'],
    ['Nicht geschafft', 'Klappt es nicht, geht es eine Zahl runter, aber nie unter 121.'],
    ['Gewinnen', 'Nach allen Versuchen gewinnt, wer die höchste Zahl ausgecheckt hat.']],
    beispiel: ['121: T20, 11, Bull, schon nach 3 Darts geschafft.', 'Beliebter Weg für 121: T17, T10, D20.'] },
};
function anleitungZeigen(m) {
  const a = ANLEITUNG[m] || ANLEITUNG.x01, info = MODI[m] || MODI.x01;
  const reiter = MODUS_REIHE.map((k) => `<button type="button" class="chip${k === m ? ' an' : ''}" data-anl="${k}">${esc(MODI[k].titel)}</button>`).join('');
  const marks = (n) => n === 0 ? '<span style="width:28px"></span>' : `<svg aria-hidden="true" width="28" height="28" viewBox="0 0 28 28">${n >= 1 ? '<path d="M7 21 L21 7" stroke="#3DFF8A" stroke-width="3.5" stroke-linecap="round"/>' : ''}${n >= 2 ? '<path d="M7 7 L21 21" stroke="#3DFF8A" stroke-width="3.5" stroke-linecap="round"/>' : ''}${n >= 3 ? '<circle cx="14" cy="14" r="11" fill="none" stroke="#3DFF8A" stroke-width="3"/>' : ''}</svg>`;
  const cricket = a.cricket ? `<div class="anl-cricket">${[['20', 3, 1], ['19', 2, 3], ['18', 3, 3], ['17', 1, 0], ['16', 0, 2], ['15', 0, 0], ['B', 0, 0]].map(([z, x, y]) => `<div>${marks(x)}<b class="num">${z}</b>${marks(y)}</div>`).join('')}</div>` : '';
  modalSetzen(`<div class="anl" role="dialog" aria-label="Spielanleitung ${esc(info.titel)}">
    <div class="anl-kopf"><div><div class="lab" style="color:var(--accent)">So geht's</div><div class="num anl-titel">${esc(info.titel)}</div><div style="font-size:15px;color:var(--muted)">${esc(a.dauer)}</div></div>
      <button type="button" id="anl-zu" aria-label="Schließen" class="anl-x">✕</button></div>
    <div class="chips">${reiter}</div>
    <div class="anl-raster"><ol class="anl-schritte">${a.schritte.map(([t, x], i) => `<li><span class="num">${i + 1}</span><div><b>${esc(t)}</b><div>${esc(x)}</div></div></li>`).join('')}</ol>
      <div class="anl-bsp"><div class="lab">Beispiel</div>${cricket}${a.beispiel.map((b) => `<div class="anl-b">${esc(b)}</div>`).join('')}</div></div>
    <div style="display:flex;justify-content:flex-end"><button type="button" class="knopf" id="anl-ok" style="background:var(--accent);border-color:var(--accent);color:var(--ink);font-weight:700">Verstanden, los geht's</button></div></div>`);
  $modal.hidden = false;
  const zu = () => { $modal.hidden = true; };
  document.getElementById('anl-zu').onclick = zu;
  document.getElementById('anl-ok').onclick = zu;
  $modal.querySelectorAll('[data-anl]').forEach((el) => el.onclick = () => anleitungZeigen(el.dataset.anl));
}
document.addEventListener('click', (e) => { const b = e.target.closest && e.target.closest('[data-anleitung]'); if (b) { e.preventDefault(); anleitungZeigen(b.dataset.anleitung); } });
