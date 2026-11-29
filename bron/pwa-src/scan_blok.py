# Wordt uitgevoerd vanuit build.py (deelt s). Nieuwe live-scanner: eigen camera-lus, werkt beter op iPhone/iPad.
# Het camerabeeld blijft op de telefoon: er wordt niets opgenomen, bewaard of verstuurd.
a = s.index("let scanLezer = null;"); b = s.index("function barcodeFoto(){")
s = s[:a] + r"""let scanStroom = null, scanTimer = null;
function stopScan(){
  clearTimeout(scanTimer); scanTimer = null;
  if (scanStroom){ scanStroom.getTracks().forEach(t => t.stop()); scanStroom = null; }
  const v = document.getElementById("scanVideo"); if (v) v.srcObject = null;
}
document.addEventListener("visibilitychange", () => { if (document.visibilityState !== "visible" && scanStroom){ stopScan(); closeSheet(); } });
function scanLezer(){
  const Z = window.ZXing; if (!Z) return null;
  const hints = new Map();
  hints.set(Z.DecodeHintType.POSSIBLE_FORMATS, [Z.BarcodeFormat.EAN_13, Z.BarcodeFormat.EAN_8, Z.BarcodeFormat.UPC_A, Z.BarcodeFormat.UPC_E]);
  const r = new Z.MultiFormatReader(); r.setHints(hints); return r;
}
async function barcodeFlow(){
  const kan = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  const lezer = scanLezer();
  const det = ("BarcodeDetector" in window) ? (() => { try{ return new window.BarcodeDetector({formats:["ean_13","ean_8","upc_a","upc_e"]}); }catch{ return null; } })() : null;
  if (!kan || (!lezer && !det)) return barcodeFoto();
  const sh = openSheet(sheetHead("Barcode scannen") + `<div class="body">
    <div style="position:relative;border-radius:16px;overflow:hidden;background:#000;aspect-ratio:4/3">
      <video id="scanVideo" playsinline muted autoplay disablepictureinpicture style="width:100%;height:100%;object-fit:cover;display:block"></video>
      <div style="position:absolute;left:8%;right:8%;top:32%;height:36%;border:3px solid rgba(255,255,255,.9);border-radius:12px;box-shadow:0 0 0 999px rgba(0,0,0,.35)"></div>
    </div>
    <p class="small" id="scanTxt">Houd de streepjescode in het kader, op ongeveer een hand afstand.</p>
    <p class="small" style="margin:0">Alleen kijken: er wordt niets opgenomen, bewaard of verstuurd.</p>
    <div class="row"><button class="btn ghost" id="scanFoto">${I.cam}Foto maken</button><button class="btn ghost" id="scanTyp">Cijfers intypen</button><button class="btn ghost" id="scanStop">Stoppen</button></div>
  </div>`);
  const sluit = () => { stopScan(); closeSheet(); };
  sh.querySelector(".head [data-close]").onclick = sluit;
  $("#scanStop", sh).onclick = sluit;
  $("#scanFoto", sh).onclick = () => { sluit(); barcodeFoto(); };
  $("#scanTyp", sh).onclick = () => { sluit(); S.tab = "toevoegen"; render(); setTimeout(() => { const i = document.getElementById("eanIn"); if (i){ i.scrollIntoView({block: "center"}); i.focus(); } }, 100); };
  $("#scrim").onclick = sluit;
  const txt = t => { const e = $("#scanTxt", sh); if (e) e.textContent = t; };
  const video = $("#scanVideo", sh);
  try{
    scanStroom = await navigator.mediaDevices.getUserMedia({audio: false, video: {facingMode: {ideal: "environment"}, width: {ideal: 1280}, height: {ideal: 720}}});
  }catch(e){
    txt(e && e.name === "NotAllowedError" ? "De app mag de camera niet gebruiken. Zet dit aan via Instellingen > Safari > Camera, of maak een foto." : "De camera start niet. Maak een foto of typ de cijfers in.");
    return;
  }
  if (!document.getElementById("sheet")){ stopScan(); return; }
  try{ if (screen.orientation && screen.orientation.lock) screen.orientation.lock("portrait").catch(() => {}); }catch{}
  video.srcObject = scanStroom;
  try{ await video.play(); }catch{}
  const Z = window.ZXing;
  const c = document.createElement("canvas"); const ctx = c.getContext("2d", {willReadFrequently: true});
  let pogingen = 0, laatste = "", zelfde = 0;
  const kijk = async () => {
    if (!scanStroom || !document.getElementById("sheet")) return stopScan();
    const w = video.videoWidth, h = video.videoHeight;
    if (w && h){
      // middelste strook van het beeld (waar het kader staat)
      const sw = Math.round(w * 0.84), sh2 = Math.round(h * 0.4), sx = Math.round((w - sw) / 2), sy = Math.round((h - sh2) / 2);
      const schaal = Math.min(1, 1000 / sw);
      c.width = Math.round(sw * schaal); c.height = Math.round(sh2 * schaal);
      ctx.drawImage(video, sx, sy, sw, sh2, 0, 0, c.width, c.height);
      let code = null;
      if (det){ try{ const r = await det.detect(c); if (r && r[0]) code = r[0].rawValue; }catch{} }
      if (!code && lezer){
        try{ code = lezer.decodeWithState(new Z.BinaryBitmap(new Z.HybridBinarizer(new Z.HTMLCanvasElementLuminanceSource(c)))).getText(); }catch{}
        lezer.reset && lezer.reset();
      }
      // twee keer hetzelfde gelezen = zeker
      if (code){ if (code === laatste) zelfde++; else { laatste = code; zelfde = 1; } }
      if (code && (zelfde >= 2 || /^\d{13}$/.test(code) && eanOk(code))){
        try{ navigator.vibrate && navigator.vibrate(60); }catch{}
        sluit(); return handleEan(code);
      }
      pogingen++;
      if (pogingen === 40) txt("Lukt het niet? Iets verder weg houden, meer licht, of tik op Foto maken.");
    }
    scanTimer = setTimeout(kijk, 120);
  };
  kijk();
}
function eanOk(code){
  const d = code.split("").map(Number); const chk = d.pop();
  const som = d.reduce((t, n, i) => t + n * (i % 2 ? 3 : 1), 0);
  return (10 - som % 10) % 10 === chk;
}
""" + s[b:]
