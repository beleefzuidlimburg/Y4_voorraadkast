#!/usr/bin/env python3
"""Bouwt de losse app (map ../pwa) uit dezelfde bron als de Claude-versie (../voorraad.html).
Gebruik: python3 build.py   -> schrijft ../pwa/index.html (+ shim.js, sw.js, manifest, iconen)."""
import os, re, shutil, json
HIER = os.path.dirname(os.path.abspath(__file__))
BRON = os.path.join(HIER, "..", "voorraad.html")
UIT = os.path.join(HIER, "..", "pwa")
os.makedirs(UIT, exist_ok=True)
s = open(BRON, encoding="utf8").read()

def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:80])
    s = s.replace(a, b)

# ---------- live camera + Open Food Facts ----------
a = s.index("function barcodeFlow(){"); b = s.index("async function handleEan(code){")
s = s[:a] + r'''let scanLezer = null;
function stopScan(){ try{ scanLezer && scanLezer.reset(); }catch{} scanLezer = null; }
function barcodeFlow(){
  const kanLive = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.ZXing && window.ZXing.BrowserMultiFormatReader);
  if (!kanLive) return barcodeFoto();
  const sh = openSheet(sheetHead("Barcode scannen") + `<div class="body">
    <div style="position:relative;border-radius:16px;overflow:hidden;background:#000;aspect-ratio:3/4;max-height:60vh">
      <video id="scanVideo" playsinline muted style="width:100%;height:100%;object-fit:cover"></video>
      <div style="position:absolute;left:10%;right:10%;top:42%;height:16%;border:3px solid rgba(255,255,255,.85);border-radius:12px"></div>
    </div>
    <p class="small" id="scanTxt">Houd de streepjescode in het kader.</p>
    <div class="row"><button class="btn ghost" id="scanFoto">${I.cam}Foto maken</button><button class="btn ghost" id="scanStop">Stoppen</button></div>
  </div>`);
  const sluit = () => { stopScan(); closeSheet(); };
  sh.querySelector(".head [data-close]").onclick = sluit;
  $("#scanStop", sh).onclick = sluit;
  $("#scanFoto", sh).onclick = () => { sluit(); barcodeFoto(); };
  $("#scrim").onclick = sluit;
  const Z = window.ZXing;
  const hints = new Map();
  hints.set(Z.DecodeHintType.POSSIBLE_FORMATS, [Z.BarcodeFormat.EAN_13, Z.BarcodeFormat.EAN_8, Z.BarcodeFormat.UPC_A, Z.BarcodeFormat.UPC_E]);
  scanLezer = new Z.BrowserMultiFormatReader(hints, 300);
  let klaar = false;
  scanLezer.decodeFromConstraints({video: {facingMode: "environment", width: {ideal: 1280}}}, "scanVideo", (res) => {
    if (!res || klaar) return;
    klaar = true;
    try{ navigator.vibrate && navigator.vibrate(60); }catch{}
    sluit(); handleEan(res.getText());
  }).catch(() => { if (!klaar){ $("#scanTxt", sh) && ($("#scanTxt", sh).textContent = "De camera mag niet gebruikt worden. Sta de camera toe in Instellingen, of maak een foto."); } });
}
function barcodeFoto(){
  pickFile("fileBarcode", async f => {
    const sh = openSheet(sheetHead("Barcode") + `<div class="body"><div class="thinking"><span class="spin"></span>Streepjescode zoeken…</div></div>`);
    sh.querySelector(".head [data-close]").onclick = closeSheet;
    let code = null;
    try{ code = await decodeBarcode(f); }catch{}
    if (!document.getElementById("sheet")) return;
    if (code){ closeSheet(); return handleEan(code); }
    $(".body", sh).innerHTML = `<p>Geen streepjescode gevonden. Houd de telefoon iets verder weg, zorg voor licht en probeer opnieuw. Of typ de cijfers in.</p>
      <div class="row"><button class="btn primary" id="again">${I.cam}Opnieuw</button>${S.sample && S.imagesOk ? `<button class="btn ghost" id="vraagC">Vraag Claude de cijfers te lezen</button>` : ""}</div>`;
    $("#again", sh).onclick = () => { closeSheet(); barcodeFlow(); };
    const vc = $("#vraagC", sh);
    if (vc) vc.onclick = async () => {
      vc.disabled = true;
      try{
        sheetCtl = new AbortController();
        const r = await S.sample.json(`Deze foto toont een streepjescode (EAN) op een product. Lees de cijfers onder de streepjes. Antwoord met alleen JSON: {"ean": "8710400123456"} of {"ean": null} als je het niet zeker kunt lezen.`, {images:[await scaledBlob(f, 1600)], modelTier:"quick", signal: sheetCtl.signal});
        if (r && typeof r.ean === "string" && /^\d{8,14}$/.test(r.ean)){ closeSheet(); return handleEan(r.ean); }
        toast("Claude kon de cijfers ook niet lezen.");
      }catch(e){ if (e && e.code !== "cancelled") toast(sampleFout(e)); }
      vc.disabled = false;
    };
  });
}
const OFF_AL = {gluten:"en:gluten", ei:"en:eggs", melk:"en:milk", pinda:"en:peanuts", noten:"en:nuts", soja:"en:soybeans", sesam:"en:sesame-seeds", vis:"en:fish"};
const OFF_CAT = [[/fruit|vegetable|groente/, "Groente & fruit"], [/bread|breakfast|cereal|brood|ontbijt/, "Brood & ontbijt"], [/dair|milk|cheese|yogurt|egg|zuivel/, "Zuivel & eieren"], [/meat|fish|vlees|vis/, "Vlees & vis"], [/pasta|rice|flour|rijst|bloem/, "Pasta, rijst & bakken"], [/sauce|canned|conserv|saus/, "Conserven & sauzen"], [/snack|sweet|candy|chocolate|biscuit|chip|snoep/, "Snacks & snoep"], [/beverage|drink|juice|water|dranken/, "Drinken"], [/frozen|diepvries/, "Diepvries"]];
async function zoekOFF(code){
  try{
    const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 8000);
    const r = await fetch(`https://world.openfoodfacts.org/api/v2/product/${encodeURIComponent(code)}.json?fields=product_name,product_name_nl,brands,allergens_tags,traces_tags,categories_tags,image_front_small_url,image_small_url,quantity,product_quantity,product_quantity_unit`, {signal: ctl.signal});
    clearTimeout(t);
    if (!r.ok) return null;
    const j = await r.json(); if (!j || j.status !== 1 || !j.product) return null;
    const p = j.product; const naam = (p.product_name_nl || p.product_name || "").trim(); if (!naam) return null;
    const al = {}, bevat = p.allergens_tags || [], sporen = p.traces_tags || [];
    for (const [k, tag] of Object.entries(OFF_AL)){ if (bevat.includes(tag)) al[k] = "bevat"; else if (sporen.includes(tag)) al[k] = "sporen"; else al[k] = "onbekend"; }
    if (/gluten ?free|glutenvrij|sans gluten/i.test(naam + " " + (p.categories_tags||[]).join(" ")) && al.gluten === "onbekend") al.gluten = "onbekend";
    const cats = (p.categories_tags || []).join(" ").toLowerCase();
    const cat = (OFF_CAT.find(([re]) => re.test(cats)) || [null, "Overig"])[1];
    const merk = String(p.brands || "").split(",")[0].trim();
    const foto = String(p.image_front_small_url || p.image_small_url || "");
    return {naam: naam.slice(0, 80), merk: merk.slice(0, 60), allergenen: al, cat, foto: /^https:\/\//.test(foto) ? foto.slice(0, 400) : "", inhoud: leesInhoud(p.quantity) || (p.product_quantity ? naarBasis(+p.product_quantity, p.product_quantity_unit || "g") : null)};
  }catch{ return null; }
}
''' + s[b:]
rep('''  editSheet(newItem({ean: code, id: "ean-" + code}), {titel:"Nieuw product", labelKnop:true});
  toast("Nog onbekend. Vul het één keer in, daarna herkent de app het.");''',
'''  toast("Opzoeken in Open Food Facts…");
  const off = await zoekOFF(code);
  if (off){
    const w = herkenWinkel(off.merk);
    editSheet(newItem({ean: code, id: "ean-" + code, naam: off.naam, merk: off.merk, cat: off.cat, allergenen: off.allergenen, bron: "off", winkel: w, foto: off.foto, inhoud: off.inhoud}), {titel:"Gevonden: controleer even", labelKnop:true});
    return;
  }
  editSheet(newItem({ean: code, id: "ean-" + code}), {titel:"Nieuw product", labelKnop:true});
  toast("Nog onbekend. Vul het één keer in, daarna herkent de app het.");''')

exec(open(os.path.join(HIER, "scan_blok.py"), encoding="utf8").read())
exec(open(os.path.join(HIER, "import_blok.py"), encoding="utf8").read())
exec(open(os.path.join(HIER, "recept_blok.py"), encoding="utf8").read())

# ---------- teksten voor de losse app ----------
s = s.replace('Kassabon lezen werkt alleen als je de app via Claude opent.', 'Kassabon lezen kan alleen met Claude. Log in en zet Claude aan.')
s = s.replace('Dit werkt als je de app via Claude opent.', 'Dit kan alleen met Claude. Log in en zet Claude aan.')
rep('''<b>Alleen op dit apparaat</b>Open de app via Claude om de voorraad met het hele gezin te delen.''',
    '''<b>Alleen op dit apparaat</b>De gedeelde opslag is nog niet ingesteld. Wat je nu invult, blijft alleen op deze telefoon.''')
s = s.replace('${I.cam}Foto van het etiket</button>', '${I.cam}Vraag Claude: foto van het etiket</button>')
# uitloggen op het gezinsscherm
rep('''  <div class="panel">
    <h2>Onze vervangers</h2>''', '''  ${window.voorraadUitloggen && S.mode === "gedeeld" ? `<div class="panel"><h2>Toegang tot ons huis</h2>
    <p class="small" style="margin:0">Ingelogd als <b>${esc(window.voorraadEmail || "")}</b>. Iedereen die hier is toegevoegd ziet dezelfde voorraad, boodschappenlijst, menu en recepten.</p>
    <form class="row" id="lidForm"><input type="email" id="lidIn" placeholder="ander e-mailadres" aria-label="E-mailadres toevoegen" autocomplete="off" style="flex:1 1 180px"><button class="btn small ghost" type="submit">${I.plus}Toegang geven</button></form>
    <div id="lidUit" class="small"></div>
    <div class="row"><button class="btn small ghost" onclick="voorraadUitloggen()">Uitloggen</button></div></div><div style="height:14px"></div>` : ""}
  <div class="panel">
    <h2>Onze vervangers</h2>''')


# ---------- versie ----------
VERSIES = json.load(open(os.path.join(HIER, "versies.json"), encoding="utf8"))
VERSIE = VERSIES[0]["versie"]
rep("""    <p class="small"><b>Rood met streep-cirkel</b> = niet eten.""", """    <p class="small"><b>Rood met streep-cirkel</b> = niet eten.""")
_eind = s.index("function viewGezin(){"); _eind = s.index("\n  </div>`;\n}", _eind)
s = s[:_eind] + """
  </div>
  <div class="panel">
    <h2>Versie ${APP_VERSIE}</h2>
    <p class="small" style="margin:0">Bijgewerkt op ${esc(APP_VERSIES[0].datum)}. Komt er een nieuwe versie, dan zie je bovenin een melding.</p>
    <details><summary><b>Wat is nieuw</b></summary>${APP_VERSIES.map(v => `<p class="small" style="margin:8px 0 2px"><b>${esc(v.versie)}</b> · ${esc(v.datum)}</p><ul class="small" style="margin:0;padding-left:18px">${v.nieuw.map(n => `<li>${esc(n)}</li>`).join("")}</ul>`).join("")}</details>""" + s[_eind:]
_a = s.index("function viewGezin(){")
s = s[:_a] + "const APP_VERSIE = " + json.dumps(VERSIE) + ";\nconst APP_VERSIES = " + json.dumps(VERSIES, ensure_ascii=False) + r""";
// Nieuwe versie online? Dan een melding om te verversen.
async function checkVersie(){
  try{
    const r = await fetch("versie.json?t=" + Date.now(), {cache: "no-store"}); if (!r.ok) return;
    const j = await r.json();
    if (j && j.versie && j.versie !== APP_VERSIE && !document.getElementById("nieuweVersie")){
      const d = document.createElement("div"); d.id = "nieuweVersie";
      d.setAttribute("style", "position:fixed;left:12px;right:12px;top:calc(env(safe-area-inset-top,0px) + 10px);z-index:90;background:var(--accent);color:var(--accent-fg);border-radius:14px;padding:12px 14px;display:flex;gap:10px;align-items:center;box-shadow:var(--shadow)");
      d.innerHTML = `<span style="flex:1">Versie ${esc(j.versie)} staat klaar.</span><button class="btn small" style="background:var(--surface);color:var(--fg)" onclick="location.reload()">Nu bijwerken</button>`;
      document.body.append(d);
    }
  }catch{}
}
setTimeout(checkVersie, 3000);
// In de kop van elk scherm: het versienummer, tik = wat is nieuw
function wasNieuw(){
  const sh = openSheet(sheetHead("Versie " + APP_VERSIE) + `<div class="body">${APP_VERSIES.slice(0, 4).map(v => `<div class="panel" style="padding:12px;gap:4px"><b>Versie ${esc(v.versie)}</b><span class="small">${esc(v.datum)}</span><ul class="small" style="margin:4px 0 0;padding-left:18px">${v.nieuw.map(n => `<li>${esc(n)}</li>`).join("")}</ul></div>`).join("")}<button class="btn primary" data-close>Oké</button></div>`);
  sh.querySelectorAll("[data-close]").forEach(b => b.onclick = closeSheet);
}
setTimeout(() => {
  const plek = document.getElementById("synctxt");
  if (plek && !document.getElementById("versieKnop")){
    const k = document.createElement("button"); k.id = "versieKnop"; k.type = "button";
    k.setAttribute("style", "border:0;background:none;color:var(--muted);font:inherit;font-size:12px;padding:2px 0 0;cursor:pointer;text-decoration:underline;display:block;margin-left:auto;white-space:nowrap");
    k.textContent = "Versie " + APP_VERSIE; k.onclick = wasNieuw;
    plek.parentElement.after(k);
  }
  let gezien = null; try{ gezien = localStorage.getItem("vk.versieGezien"); }catch{}
  if (gezien !== APP_VERSIE){ try{ localStorage.setItem("vk.versieGezien", APP_VERSIE); }catch{} if (!document.getElementById("sheet") && !document.getElementById("login")) wasNieuw(); }
}, 1500);
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") checkVersie(); });
""" + s[_a:]

# ---------- Y4-uiterlijk ----------
rep("""  <header class="top">
    <div>
      <h1 id="title">Voorraad</h1>
      <p class="sub" id="subtitle">Wat hebben we in huis?</p>
    </div>""", """  <header class="top">
    <div class="titel"><img class="logo" src="icon-192.png" alt="" width="44" height="44"><div>
      <h1 id="title">Voorraad</h1>
      <p class="sub" id="subtitle">Wat hebben we in huis?</p>
    </div></div>""")

# ---------- document opbouwen ----------
knip = s.index('<div class="wrap" id="app">')
kop, lijf = s[:knip], s[knip:]
kop = kop.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', '')
login_css = '''<style>
html,body{margin:0;-webkit-tap-highlight-color:transparent}
body{min-height:100vh}
img{max-width:100%}
.loginbox{position:fixed;inset:0;z-index:100;background:var(--bg);display:flex;align-items:center;justify-content:center;padding:24px max(16px,env(safe-area-inset-left,0px))}
.loginkaart{width:min(420px,100%);display:grid;gap:14px}
.loginform{display:grid;gap:10px}
.loginbox .row{gap:8px}
*{touch-action:manipulation}
html{-webkit-text-size-adjust:100%;text-size-adjust:100%}
header.top .titel{display:flex;gap:12px;align-items:center;min-width:0}
.logo{width:44px;height:44px;border-radius:12px;box-shadow:0 2px 10px rgba(0,0,0,.14);flex:0 0 auto}
@media (prefers-color-scheme: light){:root:not([data-theme="dark"]){--bg:#FBF8F0;--surface-2:#F3EEDF}}
nav.tabs button[aria-current="page"]{background:#FFE27A;color:#3A2C00}
@media (prefers-color-scheme: dark){nav.tabs button[aria-current="page"]{background:#4A3D0A;color:#FFE27A}}
nav.tabs button{min-height:54px}
.panel,.action,.item,.shop,.person{border-radius:18px}
.action .ic{background:#FFE27A!important;color:#3A2C00!important}
@media (prefers-color-scheme: dark){.action .ic{background:#4A3D0A!important;color:#FFE27A!important}}
.btn{min-height:46px}
</style>'''
head = f'''<!doctype html>
<html lang="nl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<meta name="theme-color" content="#0E6B5F">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="apple-mobile-web-app-title" content="Voorraad">
<link rel="manifest" href="manifest.webmanifest">
<link rel="apple-touch-icon" href="icon-180.png">
<link rel="icon" href="icon-192.png">
{kop.strip()}
{login_css}
</head>
<body>
<div id="splash" aria-hidden="true">
<style>
#splash{{position:fixed;inset:0;z-index:200;background:#FBF8F0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;transition:opacity .35s ease;font-family:system-ui,-apple-system,sans-serif}}
@media (prefers-color-scheme: dark){{#splash{{background:#15140F;color:#F4EFE2}}}}
#splash.weg{{opacity:0;pointer-events:none}}
#splash .slogo{{width:64px;height:64px;border-radius:16px;box-shadow:0 4px 16px rgba(0,0,0,.18);animation:sIn .4s ease both}}
#splash .kast{{position:relative;width:150px;height:168px;border-radius:14px;background:#FFD23F;border:4px solid #2B2410;box-sizing:border-box;perspective:520px;animation:sIn .4s .1s ease both}}
#splash .binnen{{position:absolute;inset:6px;border-radius:8px;background:#FFF6D6;display:grid;grid-template-rows:repeat(3,1fr);overflow:hidden}}
#splash .plank{{border-bottom:4px solid #2B2410;display:flex;align-items:flex-end;justify-content:center;gap:6px;padding:0 6px}}
#splash .plank:last-child{{border-bottom:0}}
#splash .pot{{width:16px;border-radius:4px 4px 2px 2px;opacity:0;animation:sPot .3s ease both}}
#splash .deur{{position:absolute;top:2px;bottom:2px;width:calc(50% - 3px);background:#FFC21A;border:3px solid #2B2410;border-radius:8px;box-sizing:border-box;animation-duration:.7s;animation-delay:.45s;animation-timing-function:cubic-bezier(.3,.7,.3,1);animation-fill-mode:both}}
#splash .deur::after{{content:"";position:absolute;top:50%;width:6px;height:18px;margin-top:-9px;border-radius:3px;background:#2B2410}}
#splash .links{{left:2px;transform-origin:left center;animation-name:sLinks}}
#splash .links::after{{right:8px}}
#splash .rechts{{right:2px;transform-origin:right center;animation-name:sRechts}}
#splash .rechts::after{{left:8px}}
#splash .stekst{{font-weight:700;font-size:1rem;animation:sIn .4s .3s ease both}}
#splash .sversie{{position:absolute;bottom:calc(24px + env(safe-area-inset-bottom,0px));font-size:.8rem;opacity:.6}}
#splash .stekst span{{display:inline-block;animation:sDot 1s infinite}}
#splash .stekst span:nth-child(2){{animation-delay:.2s}}#splash .stekst span:nth-child(3){{animation-delay:.4s}}
@keyframes sIn{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}
@keyframes sLinks{{to{{transform:rotateY(-72deg)}}}}
@keyframes sRechts{{to{{transform:rotateY(72deg)}}}}
@keyframes sPot{{from{{opacity:0;transform:translateY(-10px)}}to{{opacity:1;transform:none}}}}
@keyframes sDot{{0%,100%{{opacity:.2}}50%{{opacity:1}}}}
@media (prefers-reduced-motion: reduce){{#splash *{{animation-duration:.01s!important;animation-delay:0s!important}}}}
</style>
<img class="slogo" src="icon-192.png" alt="">
<div class="kast">
  <div class="binnen">
    <div class="plank"><i class="pot" style="height:26px;background:#E0533D;animation-delay:.9s"></i><i class="pot" style="height:20px;background:#3E8E5A;animation-delay:1s"></i><i class="pot" style="height:30px;background:#2F6FB5;animation-delay:1.1s"></i></div>
    <div class="plank"><i class="pot" style="height:22px;background:#F08A24;animation-delay:1s"></i><i class="pot" style="height:28px;background:#8C5BB8;animation-delay:1.1s"></i><i class="pot" style="height:18px;background:#E0533D;animation-delay:1.2s"></i></div>
    <div class="plank"><i class="pot" style="height:24px;background:#3E8E5A;animation-delay:1.1s"></i><i class="pot" style="height:16px;background:#2F6FB5;animation-delay:1.2s"></i><i class="pot" style="height:26px;background:#F08A24;animation-delay:1.3s"></i></div>
  </div>
  <div class="deur links"></div><div class="deur rechts"></div>
</div>
<div class="stekst">Voorraad bijwerken<span>.</span><span>.</span><span>.</span></div>
<div class="sversie">Versie {VERSIE}</div>
</div>
<script>
(function(){{
  var t0 = Date.now(), sp = document.getElementById("splash"); if (!sp) return;
  function klaar(){{ var st = document.getElementById("synctxt"); return st && !/Verbinden/.test(st.textContent); }}
  function weg(){{ clearInterval(iv); sp.classList.add("weg"); setTimeout(function(){{ sp.remove(); }}, 400); }}
  var iv = setInterval(function(){{ var t = Date.now() - t0; if ((t > 1700 && klaar()) || t > 3000) weg(); }}, 100);
  sp.addEventListener("click", weg);
}})();
</script>
'''''
scripts = '''<script src="config.js"></script>
<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.js"></script>
<script src="shim.js"></script>
<script>
// Geen in- of uitzoomen: knijpen en dubbel tikken uitzetten (iPhone/iPad)
["gesturestart","gesturechange","gestureend"].forEach(t => document.addEventListener(t, e => e.preventDefault(), {passive: false}));
document.addEventListener("touchmove", e => { if (e.touches && e.touches.length > 1) e.preventDefault(); }, {passive: false});
let laatsteTik = 0;
document.addEventListener("touchend", e => { const nu = Date.now(); if (nu - laatsteTik < 350 && !e.target.closest("input,textarea,select,button,a,label,summary,[data-open]")) e.preventDefault(); laatsteTik = nu; }, {passive: false});
</script>
<script>if ("serviceWorker" in navigator) addEventListener("load", () => navigator.serviceWorker.register("sw.js").catch(() => {}));</script>
'''
lijf = lijf.replace('<script src="https://unpkg.com/@zxing/library@0.21.3/umd/index.min.js"></script>', scripts + '<script src="https://unpkg.com/@zxing/library@0.21.3/umd/index.min.js"></script>')
html = head + lijf + "\n</body>\n</html>\n"
open(os.path.join(UIT, "index.html"), "w", encoding="utf8").write(html)
shutil.copy(os.path.join(HIER, "shim.js"), os.path.join(UIT, "shim.js"))
for f in ["sw.js", "manifest.webmanifest", "icon-180.png", "icon-192.png", "icon-512.png", "icon-maskable.png"]:
    shutil.copy(os.path.join(HIER, f), os.path.join(UIT, f))
open(os.path.join(UIT, "versie.json"), "w", encoding="utf8").write(json.dumps({"versie": VERSIE}) + "\n")
sw = open(os.path.join(HIER, "sw.js"), encoding="utf8").read()
open(os.path.join(UIT, "sw.js"), "w", encoding="utf8").write(re.sub(r'const CACHE = "[^"]*"', 'const CACHE = "voorraad-' + VERSIE + '"', sw))
if not os.path.exists(os.path.join(UIT, "config.js")):
    shutil.copy(os.path.join(HIER, "config.voorbeeld.js"), os.path.join(UIT, "config.js"))
print("klaar:", os.path.join(UIT, "index.html"), len(html), "tekens")
