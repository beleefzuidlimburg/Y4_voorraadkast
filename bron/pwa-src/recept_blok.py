# Wordt uitgevoerd vanuit build.py (deelt s en rep).
# Recept van een website ophalen (Supabase-functie "recept") en zonder Claude nakijken op allergenen en voorraad.
a = s.index("function vervangVoorstellen(lines){")
s = s[:a] + r"""// ---------- recept nakijken zonder Claude ----------
// Per allergeen: woorden die het (vrijwel) zeker bevatten, en woorden waarbij je het etiket moet checken.
const NAKIJK = {
  gluten: {bevat: [/(^|[^a-zà-ÿ])(tarwe\w*|spelt\w*|rogge\w*|gerst\w*|haver(?!m)\w*|griesmeel|couscous|bulgur|freekeh|seitan|paneermeel|bloem|zelfrijzend\w*|meel|pasta|spaghetti|macaroni|penne|fusilli|tagliatelle|lasagne\w*|noedels|mie|brood\w*|beschuit|crackers?|bladerdeeg|deeg|cake|koek\w*|biscuit\w*|bier|mout\w*|wraps?|tortilla|pannenkoek\w*|stokbrood|croutons?)/],
           twijfel: [/(soja ?saus|ketjap|bouillon\w*|bakpoeder|worst\w*|gehakt|kruidenmix|jus|saus|chocola\w*|haverm\w*)/]},
  ei: {bevat: [/(^|[^a-zà-ÿ])(eieren|ei|eidooier\w*|eigeel|eiwit\w*|eipoeder|mayonaise|meringue|eiernoedels|mie|lange vingers)([^a-zà-ÿ]|$)/],
       twijfel: [/(pasta|noedels|tagliatelle|lasagne|cake|koek\w*|pannenkoek\w*|wafel\w*|remoulade|saus)/]},
  melk: {bevat: [/(melk\w*|room\w*|boter\w*|kaas|kazen|wei\w*|lactose|caseï\w*|casei\w*|yoghurt|karnemelk|ghee|kwark|crème fraîche|creme fraiche|mascarpone|ricotta|mozzarella|parmezaan|parmigiano|feta|zuivel\w*|vla|custard|bechamel|béchamel|melkchocola\w*)/],
         twijfel: [/(chocola\w*|bouillon\w*|worst\w*|pesto|saus|margarine)/]},
  pinda: {bevat: [/(pinda\w*|aardnoot|arachide|satésaus|satesaus)/], twijfel: [/(chocola\w*|notenmix|saus)/]},
  noten: {bevat: [/(hazelno\w*|amandel\w*|walno\w*|cashew\w*|pistache\w*|pecan\w*|macadamia\w*|paranoot|noten\w*|marsepein|frangipane|pesto|nougat)/], twijfel: [/(chocola\w*|muesli|granola)/]},
  soja: {bevat: [/(soja\w*|tofu|tempeh|edamame|ketjap|miso)/], twijfel: [/(chocola\w*|bouillon\w*|margarine)/]},
  sesam: {bevat: [/(sesam\w*|tahin\w*|hummus|humus)/], twijfel: [/(broodje\w*|crackers?)/]},
  vis: {bevat: [/(vis|ansjovis|tonijn|zalm|kabeljauw|makreel|haring|sardine\w*|vissaus|visfond|garnalen|schaaldier\w*|surimi|kibbeling)/], twijfel: [/(worcestershire|caesar|fond)/]}
};
// Wat "vrij" is, halen we eerst weg (glutenvrije bloem, havermelk, plantaardige room...)
const NAKIJK_WEG = {
  gluten: /(glutenvrij\w*|gv )\s*[a-zà-ÿ-]*|rijste?bloem|maïs\w*|mais\w*|boekweit\w*|amandelmeel|kokosmeel|aardappelzetmeel|maizena|tapioca\w*|rijstnoedels|rijstpasta|haverm\w*(?=.*glutenvrij)/g,
  ei: /eivrij\w*|zonder ei\w*|vegan\w*|ei-?vervanger\w*/g,
  melk: /(haver|soja|amandel|kokos|rijst|cashew|erwten|plantaardige?|vegan)[ -]?(melk|room|boter|yoghurt|kwark|kaas|drink)\w*|melkvrij\w*|lactosevrij(?=.*plantaardig)|kokosmelk|kokosroom|cacaoboter|pindakaas|notenboter|amandelboter|pindaboter|plantaardige margarine|margarine \(?plantaardig\)?|(?<![a-z])(zonder|geen) (melk|boter|room)\w*/g,
  vis: /visvrij/g, soja: /sojavrij/g, noten: /nootmuskaat|notenvrij|kokos\w*/g, pinda: /pindavrij/g, sesam: /sesamvrij/g
};
function nakijkRegel(line, k){
  const def = NAKIJK[k]; if (!def) return null;
  let t = " " + String(line).toLowerCase() + " ";
  if (NAKIJK_WEG[k]) t = t.replace(NAKIJK_WEG[k], " ");
  if (def.bevat.some(re => re.test(t))) return "bevat";
  if (def.twijfel.some(re => re.test(t))) return "twijfel";
  return null;
}
function receptNakijken(lines){
  const rank = {vrij:0, onbekend:1, twijfel:1, sporen:2, bevat:3};
  const regels = lines.map(line => {
    const pr = parseRegel(line); const it = ingrMatch(pr.naam);
    const per = {};
    for (const a of AL()){
      const opItem = it && it.allergenen && it.allergenen[a.k];
      if (opItem && opItem !== "onbekend") per[a.k] = opItem === "sporen" ? "twijfel" : opItem;   // jullie eigen product weet het beter
      else { const w = nakijkRegel(pr.naam || line, a.k); if (w) per[a.k] = w; else if (opItem === "onbekend") per[a.k] = "twijfel"; }
    }
    return {line, it, thuis: !!(it && (it.aantal||0) > 0), per};
  });
  const personen = (S.settings.personen || []).map(p => {
    let niveau = "ok"; const nee = [], twijfel = [];
    for (const a of AL()){
      if (!(p.allergie && p.allergie[a.k])) continue;
      for (const r of regels){
        const v = r.per[a.k]; if (!v || v === "vrij") continue;
        if (v === "bevat"){ niveau = "nee"; nee.push(a.label.toLowerCase() + " (" + parseRegel(r.line).naam + ")"); }
        else { if (niveau === "ok") niveau = "twijfel"; twijfel.push(a.label.toLowerCase() + " (" + parseRegel(r.line).naam + ")"); }
      }
    }
    return {p, niveau, nee: [...new Set(nee)], twijfel: [...new Set(twijfel)]};
  });
  return {regels, personen};
}
// Tekst van een foto lezen op de telefoon zelf (Tesseract, gratis, er gaat niets naar Claude)
function laadScript(src){ return new Promise((ok, nee) => { if ([...document.scripts].some(x => x.src === src)) return ok(); const el = document.createElement("script"); el.src = src; el.onload = ok; el.onerror = nee; document.head.append(el); }); }
const OCR_VAK = {key: "_ocrPag", out: "#r-urlout", nog: "r-fotolees", lees: "r-ocrlees", weg: "ocrweg"};
async function leesFotoTekst(file, voortgang){
  await laadScript("https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js");
  const blob = await scaledBlob(file, 2200);
  const w = await window.Tesseract.createWorker("nld", 1, {logger: m => { if (m && m.status === "recognizing text" && voortgang) voortgang(Math.round((m.progress || 0) * 100)); }});
  try{ const r = await w.recognize(blob); return (r && r.data && r.data.text) || ""; }
  finally{ try{ await w.terminate(); }catch{} }
}
function tekstNaarRecept(t){
  const regels = String(t || "").split(/\n+/).map(x => x.replace(/^[\s•\-*·▢☐□○●◦]+/, "").trim()).filter(Boolean);
  if (regels.length < 2) return null;
  // Met kopjes (Ingrediënten / Bereiding) uit een kookboek of papiertje
  const iI = regels.findIndex(x => /^(ingredi[eë]nten|benodigdheden|nodig|boodschappen)\b/i.test(x));
  const iB = regels.findIndex(x => /^(bereiding|werkwijze|zo maak je het|aan de slag|instructies)\b/i.test(x));
  if (iI >= 0){
    const eind = iB > iI ? iB : regels.length;
    const ingrK = regels.slice(iI + 1, eind).filter(x => x.length < 90);
    const stappenK = iB > iI ? regels.slice(iB + 1) : regels.slice(eind).filter(x => x.length > 40);
    const naamK = regels.slice(0, iI).find(x => x.length < 70 && parseRegel(x).aantal == null) || "";
    if (ingrK.length) return {naam: naamK.slice(0, 80), ingredienten: ingrK.slice(0, 40), stappen: stappenK.map((x, i) => (/^\d+[.)]/.test(x) ? x : (i + 1) + ". " + x)).join("\n").slice(0, 4000)};
  }
  const ingr = regels.filter(x => x.length < 90 && parseRegel(x).aantal != null);
  if (!ingr.length) return null;
  const naam = regels.find(x => x.length < 70 && parseRegel(x).aantal == null) || "";
  const rest = regels.filter(x => !ingr.includes(x) && x !== naam && x.length > 40);
  return {naam: naam.slice(0, 80), ingredienten: ingr.slice(0, 40), stappen: rest.map((x, i) => (i + 1) + ". " + x).join("\n").slice(0, 4000)};
}
// Bij plakken van een link meteen ophalen
document.addEventListener("paste", ev => {
  const veld = ev.target && ev.target.id === "r-url" ? ev.target : null; if (!veld) return;
  setTimeout(() => { const knop = document.getElementById("r-ophalen"); if (knop && veld.value.trim()) knop.click(); }, 50);
});
function nakijkHtml(lines, kort){
  lines = lines.map(x => String(x).trim()).filter(Boolean);
  if (!lines.length) return `<p class="small" style="margin-top:10px">Vul eerst de ingrediënten in.</p>`;
  const {regels, personen} = receptNakijken(lines);
  const kop = {nee: "Niet zonder aanpassen", twijfel: "Etiket checken", ok: "Geen allergenen gezien"};
  const kl = {nee: "nee", twijfel: "sporen", ok: "ok"};
  const groep = new Map();
  for (const x of personen){ const k = x.niveau + "|" + x.nee.join() + "|" + x.twijfel.join(); if (!groep.has(k)) groep.set(k, Object.assign({}, x, {namen: []})); groep.get(k).namen.push(x.p.naam); }
  const pers = [...groep.values()].map(x => `<div class="verdict ${kl[x.niveau]}" style="margin-top:8px"><strong>${esc(x.namen.length === personen.length && personen.length > 1 ? "Iedereen" : x.namen.join(", "))}: ${kop[x.niveau]}</strong>${x.nee.length ? `<span class="small">Bevat: ${esc(x.nee.join(", "))}</span>` : ""}${x.twijfel.length ? `<span class="small">Kan erin zitten: ${esc(x.twijfel.join(", "))}</span>` : ""}</div>`).join("");
  const thuis = regels.filter(r => r.thuis).length;
  const mist = regels.filter(r => !r.thuis).map(r => parseRegel(r.line).naam);
  const eigen = vervangVoorstellen(lines);
  return `<div style="margin-top:10px">${pers}
    ${kort ? "" : `<div class="panel" style="padding:12px;gap:6px;margin-top:10px"><div class="small" style="font-weight:700">In huis: ${thuis} van ${regels.length}</div>${mist.length ? `<span class="small">Nog nodig: ${esc(mist.slice(0, 20).join(", "))}</span>` : `<span class="small">Alles is in huis.</span>`}</div>`}
    ${!kort && eigen.length ? `<div class="panel" style="padding:12px;gap:8px"><div class="small" style="font-weight:700">Jullie eigen vervangers</div>${eigen.map(v => `<span class="small">${esc(v.oud)} → <b>${esc(v.nieuw)}</b></span>`).join("")}<button class="btn small primary" type="button" id="r-eigenvv">Deze vervangers toepassen</button></div>` : ""}
    <p class="small">De app kijkt naar de woorden in het recept en naar jullie eigen producten. Check altijd het etiket van wat je koopt.</p></div>`;
}
""" + s[a:]

rep('''    <label class="f"><span>Bereiding (mag leeg)</span><textarea id="r-stappen" rows="5">''',
    '''    <button class="btn ghost" type="button" id="r-nakijk">${I.check}Nakijken op allergieën en voorraad</button>
    <div id="r-check"></div>
    <label class="f"><span>Bereiding (mag leeg)</span><textarea id="r-stappen" rows="5">''')
rep('''    <label class="checkrij" style="display:flex;flex-direction:row;align-items:center;gap:10px"><input type="checkbox" id="r-pakket"''',
    '''    ${window.receptOphalen ? `<div class="panel" style="padding:12px;gap:8px"><div class="small" style="font-weight:700">Recept van een website</div>
      <p class="small" style="margin:0">Kopieer in Safari de link van het recept (of de tekst) en tik op Plakken. De app vult alles in en kijkt het na. Daarna hoef je alleen nog aan te passen.</p>
      <div class="row"><textarea id="r-url" rows="2" autocomplete="off" placeholder="Link of tekst van het recept" aria-label="Link of tekst van het recept" style="flex:1 1 200px"></textarea><button class="btn small ghost" type="button" id="r-urlplak">Plakken</button></div>
      <div class="row"><button class="btn primary" type="button" id="r-ophalen">Invullen en nakijken</button><button class="btn ghost" type="button" id="r-fotolees">${I.cam}Foto's van recept</button><button class="btn ghost" type="button" id="r-scanhulp">Live scannen</button></div>
      <div id="r-scanuitleg" hidden class="small" style="line-height:1.55"><b>Zo scan je een recept uit een boek of van een briefje:</b><br>1. Tik in het vak hierboven.<br>2. Kies <b>Tekst scannen</b>. Zie je dat niet, houd het vak dan even ingedrukt.<br>3. Richt de camera op het recept, wacht tot de tekst geel omlijnd is en tik op <b>Voeg in</b>.<br>4. Tik op <b>Invullen en nakijken</b>.<br>Lukt <b>Foto's van recept</b> niet goed? Open de foto in Foto's, houd de tekst ingedrukt, kies <b>Selecteer alles</b> en <b>Kopieer</b>, en tik hier op Plakken.</div>
      <div id="r-urlout"></div></div>` : ""}
    <label class="checkrij" style="display:flex;flex-direction:row;align-items:center;gap:10px"><input type="checkbox" id="r-pakket"''')
rep('''    if (b.id === "r-claude") return claudeRecept(sh, b);''',
    '''    if (b.id === "r-claude") return claudeRecept(sh, b);
    if (b.id === "r-fotolees"){ pickFiles("fileMulti", fs => { sh._ocrPag = [...(sh._ocrPag || []), ...fs.map(f => ({f, url: URL.createObjectURL(f)}))].slice(0, 5); paginaVak(sh, OCR_VAK); }); return; }
    if (b.dataset.ocrweg){ (sh._ocrPag || []).splice(+b.dataset.ocrweg, 1); paginaVak(sh, OCR_VAK); return; }
    if (b.id === "r-ocrlees"){
      const fs = (sh._ocrPag || []).map(p => p.f); if (!fs.length) return; sh._ocrPag = [];
      const out = $("#r-urlout", sh); const fb = $("#r-fotolees", sh); if (fb) fb.disabled = true;
      out.innerHTML = `<div class="thinking" style="margin-top:8px"><span class="spin"></span><span id="r-ocrtxt">Tekst op de foto lezen… de eerste keer duurt dit even.</span></div>`;
      try{
        const delen = [];
        for (let i = 0; i < fs.length; i++){
          const pre = fs.length > 1 ? "Pagina " + (i + 1) + " van " + fs.length + ": " : "";
          delen.push(await leesFotoTekst(fs[i], pct => { const e = document.getElementById("r-ocrtxt"); if (e) e.textContent = pre + "tekst lezen… " + pct + "%"; }));
          if (!document.getElementById("sheet")) return;
        }
        const tekst = delen.map(x => (x || "").trim()).filter(Boolean).join("\\n");
        if (tekst.length < 20){ out.innerHTML = `<p class="small" style="margin-top:8px">Er stond weinig leesbare tekst op de foto. Probeer een scherpere foto, recht van boven en met goed licht.</p>`; return; }
        $("#r-url", sh).value = tekst; $("#r-url", sh).rows = 6;
        $("#r-ophalen", sh).click();
      }catch(e){ console.warn(e); out.innerHTML = `<p class="small" style="margin-top:8px">De foto lezen lukte niet${navigator.onLine ? "" : " (geen internet)"}. Probeer Live scannen.</p>`; }
      finally{ if (fb) fb.disabled = false; }
      return;
    }
    if (b.id === "r-scanhulp"){ const u = $("#r-scanuitleg", sh); u.hidden = !u.hidden; if (!u.hidden){ const v = $("#r-url", sh); v.rows = 6; v.focus(); } return; }
    if (b.id === "r-nakijk"){ $("#r-check", sh).innerHTML = nakijkHtml(splitsSpullen($("#r-ingr", sh).value.split("\\n")).ingr); return; }
    if (b.id === "r-urlplak"){ try{ $("#r-url", sh).value = (await navigator.clipboard.readText()).trim(); $("#r-ophalen", sh).click(); }catch{ toast("Plakken lukte niet. Houd het vak ingedrukt en kies Plakken."); } return; }
    if (b.id === "r-ophalen"){
      const u = (($("#r-url", sh).value.match(/https?:\\/\\/[^\\s"'<>]+/) || [])[0] || "");
      const out = $("#r-urlout", sh);
      if (!u){
        const t = $("#r-url", sh).value;
        const r = tekstNaarRecept(t);
        if (!r){ out.innerHTML = `<p class="small" style="margin-top:8px">Plak een link die begint met https://, of de tekst van het recept.</p>`; return; }
        if (r.naam && !$("#r-naam", sh).value.trim()) $("#r-naam", sh).value = r.naam;
        const sp = splitsSpullen(r.ingredienten); r.ingredienten = sp.ingr;
        $("#r-ingr", sh).value = sp.ingr.join("\\n");
        if (sp.spullen.length) $("#r-spullen", sh).value = sp.spullen.join("\\n");
        if (r.stappen && !$("#r-stappen", sh).value.trim()) $("#r-stappen", sh).value = r.stappen;
        out.innerHTML = `<p class="small" style="margin-top:8px">Ingevuld uit de geplakte tekst. Kijk even of alle ingrediënten erin staan.</p>`;
        $("#r-check", sh).innerHTML = nakijkHtml(r.ingredienten);
        return;
      }
      b.disabled = true; out.innerHTML = `<div class="thinking" style="margin-top:8px"><span class="spin"></span>Recept ophalen…</div>`;
      try{
        const r = await window.receptOphalen(u);
        if (!document.getElementById("sheet")) return;
        if (r.naam && !$("#r-naam", sh).value.trim()) $("#r-naam", sh).value = r.naam;
        if (r.soort === "Bakken" || r.soort === "Avondeten") $("#r-soort", sh).value = r.soort;
        if (+r.personen > 0) $("#r-pers", sh).value = Math.min(40, Math.round(+r.personen));
        const sp = splitsSpullen(r.ingredienten || []); r.ingredienten = sp.ingr;
        $("#r-ingr", sh).value = sp.ingr.slice(0, 40).join("\\n");
        $("#r-spullen", sh).value = sp.spullen.join("\\n");
        if (r.stappen) $("#r-stappen", sh).value = String(r.stappen).slice(0, 4000);
        $("#r-bron", sh).value = String(r.bron || u).slice(0, 500);
        out.innerHTML = `<p class="small" style="margin-top:8px">Opgehaald: <b>${esc(r.naam || "recept")}</b>. Hieronder staat de controle.</p>`;
        $("#r-check", sh).innerHTML = nakijkHtml(r.ingredienten || []);
        $("#r-check", sh).scrollIntoView({behavior: "smooth", block: "start"});
      }catch(e){
        if (!document.getElementById("sheet")) return;
        out.innerHTML = `<p class="small" style="margin-top:8px">${esc((e && e.message) || "Ophalen lukte niet.")} Je kunt de ingrediënten ook zelf overnemen en op Nakijken tikken.</p>`;
        if (!$("#r-bron", sh).value) $("#r-bron", sh).value = u.slice(0, 500);
      }finally{ b.disabled = false; }
      return;
    }''')

rep('''      <div id="verdict">${verdictHtml({allergenen: info.al})}</div>''',
    '''      <div id="verdict">${info.onbekendeIngr ? `<div class="small" style="font-weight:700">Nagekeken op de woorden in het recept</div>${nakijkHtml(r.ingredienten || [], true)}` : verdictHtml({allergenen: info.al})}</div>''')
