# Wordt uitgevoerd vanuit build.py (deelt de variabele s en de functie rep).
# Vervangt "Kassabon scannen met Claude" door "Bonnen importeren" (code uit de Bonnenlezer).
a = s.index("function bonFlow(){"); b = s.index("function matchItem(naam){")
s = s[:a] + r"""function leesBonCode(tekst){
  tekst = String(tekst || "").trim();
  let data = null;
  const m = tekst.match(/VK1\.([A-Za-z0-9+\/=_-]+)/);
  if (m){
    const b64 = m[1].replace(/-/g, "+").replace(/_/g, "/");
    const bin = atob(b64); const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    data = JSON.parse(new TextDecoder().decode(bytes));
  } else {
    const a = tekst.indexOf("{"), z = tekst.lastIndexOf("}");
    if (a < 0 || z < a) throw new Error("geen code");
    data = JSON.parse(tekst.slice(a, z + 1));
  }
  let bonnen = Array.isArray(data && data.bonnen) ? data.bonnen : (data && Array.isArray(data.producten) ? [data] : []);
  bonnen = bonnen.map(x => ({winkel: x && x.winkel ? String(x.winkel).slice(0, 40) : "", datum: x && x.datum ? String(x.datum).slice(0, 10) : "",
    producten: Array.isArray(x && x.producten) ? x.producten.filter(p => p && p.naam).slice(0, 80) : []})).filter(x => x.producten.length);
  return bonnen;
}
// Gekopieerde bon-codes die later nagekeken worden (alleen op dit apparaat)
function bonnenLater(){ const l = lsGet("vk.bonLater", []); return Array.isArray(l) ? l : []; }
function laterHtml(){
  const l = bonnenLater(); if (!l.length) return "";
  return `<div class="panel" style="padding:12px;gap:8px;margin-bottom:12px"><div class="small" style="font-weight:700">Klaar om na te kijken</div>${l.map((x, j) => `<div class="row" style="justify-content:space-between;gap:6px"><span>${esc(x.titel || "Bon")}<span class="small" style="display:block">bewaard ${esc(x.wanneer || "")}</span></span><span class="row" style="gap:4px;flex-wrap:nowrap"><button class="btn small primary" type="button" data-bonlater="${j}">Nakijken</button><button class="btn small ghost" type="button" data-bonlaterweg="${j}" aria-label="Weggooien">${I.trash}</button></span></div>`).join("")}</div>`;
}
function bonnenNakijken(bonnen, naKlaar){
  const volgende = i => {
    if (i >= bonnen.length){ if (naKlaar) naKlaar(); return; }
    const bon = bonnen[i];
    const titel = (bon.winkel || "") + (bonnen.length > 1 ? ` (bon ${i + 1} van ${bonnen.length})` : "");
    bonReview(bon.producten.map(p => Object.assign({}, p, {datum: bon.datum || ""})), titel.trim(), () => volgende(i + 1));
  };
  closeSheet(); setTimeout(() => volgende(0), 50);
}
function bonFlow(){
  const link = (window.VOORRAAD_CONFIG || {}).bonnenlezer || "";
  const sh = openSheet(sheetHead("Bonnen importeren") + `<div class="body">
    <ol class="small" style="margin:0 0 12px;padding-left:20px;line-height:1.6">
      <li>Open de Bonnenlezer in Claude${link ? "" : " (de link staat in jullie stappenplan)"}.</li>
      <li>Kies de foto's of screenshots van de bonnen. Dat mogen er meerdere tegelijk zijn.</li>
      <li>Tik daar op <b>Kopieer code</b>.</li>
      <li>Plak de code hieronder en tik op <b>Nakijken en importeren</b>. Je ziet dan eerst de lijst. Pas als je op <b>In de voorraad zetten</b> tikt, gaat het erin.</li>
    </ol>
    <div class="banner info" style="margin-bottom:12px"><div><b>Nu geen tijd?</b><span>Maak gewoon een foto van de bon met de camera van je telefoon. Later kies je die foto in de Bonnenlezer. Heb je de code al gekopieerd maar wil je pas later nakijken? Plak hem hieronder en tik op <b>Bewaren voor later</b>.</span></div></div>
    ${laterHtml()}
    ${link ? `<div class="row" style="margin-bottom:12px"><a class="btn ghost" href="${esc(link)}" target="_blank" rel="noopener">Bonnenlezer openen</a></div>` : ""}
    <textarea id="bonCode" rows="5" placeholder="Plak hier de code (begint met VK1.)" aria-label="Code uit de Bonnenlezer"></textarea>
    <div class="row" style="margin-top:10px"><button class="btn ghost" type="button" id="bonPlak">Plakken</button><button class="btn ghost" type="button" id="bonLater">Bewaren voor later</button><button class="btn primary" type="button" id="bonIn">Nakijken en importeren</button></div>
    <p class="small" id="bonMsg"></p>
  </div>`);
  sh.querySelectorAll("[data-close]").forEach(b => b.onclick = closeSheet);
  $("#bonPlak", sh).onclick = async () => { try{ $("#bonCode", sh).value = await navigator.clipboard.readText(); }catch{ $("#bonMsg", sh).textContent = "Plakken lukte niet. Houd het vak ingedrukt en kies Plakken."; } };
  $("#bonIn", sh).onclick = () => {
    let bonnen = [];
    try{ bonnen = leesBonCode($("#bonCode", sh).value); }catch{ $("#bonMsg", sh).textContent = "Deze code klopt niet. Kopieer hem opnieuw in de Bonnenlezer, helemaal."; return; }
    if (!bonnen.length){ $("#bonMsg", sh).textContent = "Er stonden geen producten in deze code."; return; }
    bonnenNakijken(bonnen);
  };
  $("#bonLater", sh).onclick = () => {
    const code = $("#bonCode", sh).value.trim(); let bonnen = [];
    try{ bonnen = leesBonCode(code); }catch{ $("#bonMsg", sh).textContent = "Deze code klopt niet. Kopieer hem opnieuw in de Bonnenlezer, helemaal."; return; }
    if (!bonnen.length){ $("#bonMsg", sh).textContent = "Er stonden geen producten in deze code."; return; }
    const n = bonnen.reduce((t, b) => t + b.producten.length, 0);
    const titel = [...new Set(bonnen.map(b => b.winkel).filter(Boolean))].join(", ") || "Bon";
    const nu = new Date();
    lsSet("vk.bonLater", bonnenLater().concat({code, titel: `${titel} · ${n} product${n > 1 ? "en" : ""}`, wanneer: nu.getDate() + " " + MAANDEN[nu.getMonth()] + " " + String(nu.getHours()).padStart(2, "0") + ":" + String(nu.getMinutes()).padStart(2, "0")}).slice(-10));
    closeSheet(); toast("Bewaard. Je vindt hem terug bij Toevoegen, Kassabonnen.");
  };
  sh.addEventListener("click", ev => {
    const b = ev.target.closest("[data-bonlater],[data-bonlaterweg]"); if (!b) return;
    const l = bonnenLater();
    if (b.dataset.bonlaterweg != null){ l.splice(+b.dataset.bonlaterweg, 1); lsSet("vk.bonLater", l); closeSheet(); bonFlow(); return; }
    const j = +b.dataset.bonlater, x = l[j]; if (!x) return;
    let bonnen = []; try{ bonnen = leesBonCode(x.code); }catch{ toast("Deze bewaarde bon kon niet gelezen worden."); return; }
    l.splice(j, 1); lsSet("vk.bonLater", l);
    bonnenNakijken(bonnen);
  });
}
""" + s[b:]
rep('''    const bonWinkel = herkenWinkel(winkel) || (winkel ? String(winkel).trim().slice(0,24) : "");''',
    '''    const winkelKaal = String(winkel || "").replace(/\\s*\\(bon \\d+ van \\d+\\)$/, "");
    const bonWinkel = herkenWinkel(winkelKaal) || (winkelKaal ? winkelKaal.trim().slice(0,24) : "");''')
rep('''<strong>Kassabon</strong><span>${ai ? "Claude leest de bon" : "Werkt via Claude"}</span>''',
    '''<strong>Kassabonnen</strong><span>Code uit de Bonnenlezer</span>''')

