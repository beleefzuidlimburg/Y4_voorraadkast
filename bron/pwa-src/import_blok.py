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
function bonFlow(){
  const link = (window.VOORRAAD_CONFIG || {}).bonnenlezer || "";
  const sh = openSheet(sheetHead("Bonnen importeren") + `<div class="body">
    <ol class="small" style="margin:0 0 12px;padding-left:20px;line-height:1.6">
      <li>Open de Bonnenlezer in Claude${link ? "" : " (de link staat in jullie stappenplan)"}.</li>
      <li>Kies de foto's of screenshots van de bonnen. Dat mogen er meerdere tegelijk zijn.</li>
      <li>Tik daar op <b>Kopieer code</b>.</li>
      <li>Plak de code hieronder en tik op <b>Importeren</b>.</li>
    </ol>
    ${link ? `<div class="row" style="margin-bottom:12px"><a class="btn ghost" href="${esc(link)}" target="_blank" rel="noopener">Bonnenlezer openen</a></div>` : ""}
    <textarea id="bonCode" rows="5" placeholder="Plak hier de code (begint met VK1.)" aria-label="Code uit de Bonnenlezer"></textarea>
    <div class="row" style="margin-top:10px"><button class="btn ghost" type="button" id="bonPlak">Plakken</button><button class="btn primary" type="button" id="bonIn">Importeren</button></div>
    <p class="small" id="bonMsg"></p>
  </div>`);
  sh.querySelectorAll("[data-close]").forEach(b => b.onclick = closeSheet);
  $("#bonPlak", sh).onclick = async () => { try{ $("#bonCode", sh).value = await navigator.clipboard.readText(); }catch{ $("#bonMsg", sh).textContent = "Plakken lukte niet. Houd het vak ingedrukt en kies Plakken."; } };
  $("#bonIn", sh).onclick = () => {
    let bonnen = [];
    try{ bonnen = leesBonCode($("#bonCode", sh).value); }catch{ $("#bonMsg", sh).textContent = "Deze code klopt niet. Kopieer hem opnieuw in de Bonnenlezer, helemaal."; return; }
    if (!bonnen.length){ $("#bonMsg", sh).textContent = "Er stonden geen producten in deze code."; return; }
    const volgende = i => {
      if (i >= bonnen.length) return;
      const bon = bonnen[i];
      const titel = (bon.winkel || "") + (bonnen.length > 1 ? ` (bon ${i + 1} van ${bonnen.length})` : "");
      bonReview(bon.producten, titel.trim(), () => volgende(i + 1));
    };
    closeSheet(); setTimeout(() => volgende(0), 50);
  };
}
""" + s[b:]
rep('''    const bonWinkel = herkenWinkel(winkel) || (winkel ? String(winkel).trim().slice(0,24) : "");''',
    '''    const winkelKaal = String(winkel || "").replace(/\\s*\\(bon \\d+ van \\d+\\)$/, "");
    const bonWinkel = herkenWinkel(winkelKaal) || (winkelKaal ? winkelKaal.trim().slice(0,24) : "");''')
rep('''<strong>Kassabon scannen</strong><span>${ai ? "Claude leest de bon en zet alles klaar om toe te voegen." : "Werkt als je de app via Claude opent."}</span>''',
    '''<strong>Bonnen importeren</strong><span>Plak de code uit de Bonnenlezer. Alles staat dan klaar om toe te voegen.</span>''')
rep('''<span>Maak een foto van de streepjescode. Bekende producten gaan er meteen bij.</span>''',
    '''<span>Richt de camera op de streepjescode. Bekende producten gaan er meteen bij.</span>''')
