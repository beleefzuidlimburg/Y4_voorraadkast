// Losse-app laag: vervangt de Claude-opslag en Claude-hulp door Supabase.
// De rest van de app praat via window.claude.use("db") / use("sample") alsof er niets veranderd is.
(function(){
"use strict";
const CFG = window.VOORRAAD_CONFIG || {};
const ingesteld = !!(CFG.supabaseUrl && CFG.supabaseAnonKey && !/JOUW|xxx/i.test(CFG.supabaseUrl + CFG.supabaseAnonKey));
let client = null, sessie = null;
let klaarZetten; const klaar = new Promise(r => klaarZetten = r);

function el(html){ const d = document.createElement("div"); d.innerHTML = html.trim(); return d.firstChild; }
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

// ---------- inloggen ----------
function toonLogin(melding){
  document.getElementById("login")?.remove();
  const box = el(`<div id="login" class="loginbox" role="dialog" aria-modal="true"><div class="loginkaart">
    <h1>Onze Voorraadkast</h1>
    <p class="sub">Log in met jullie gezinsaccount. Dan zien alle telefoons dezelfde voorraad.</p>
    ${melding ? `<div class="banner warn"><div>${esc(melding)}</div></div>` : ""}
    <form id="loginForm" class="loginform">
      <label class="f"><span>E-mailadres</span><input type="email" id="li-mail" autocomplete="username" required></label>
      <label class="f"><span>Wachtwoord</span><input type="password" id="li-ww" autocomplete="current-password" minlength="8" required></label>
      <button class="btn primary" type="submit" id="li-in">Inloggen</button>
      <button class="btn ghost" type="button" id="li-nieuw">Nieuw account maken</button>
    </form>
    <p class="small" id="li-uitleg">Nieuw account? Je krijgt een mail om je adres te bevestigen. Daarna log je hier in.</p>
  </div></div>`);
  document.body.append(box);
  const status = t => { document.getElementById("li-uitleg").textContent = t; };
  box.querySelector("#loginForm").addEventListener("submit", async ev => {
    ev.preventDefault();
    status("Bezig…");
    const {data, error} = await client.auth.signInWithPassword({email: box.querySelector("#li-mail").value.trim(), password: box.querySelector("#li-ww").value});
    if (error){ status(error.message.includes("confirm") ? "Bevestig eerst je e-mailadres via de mail die je kreeg." : "Inloggen lukte niet. Klopt het wachtwoord?"); return; }
    sessie = data.session; box.remove(); lidCheck();
  });
  box.querySelector("#li-nieuw").addEventListener("click", async () => {
    const mail = box.querySelector("#li-mail").value.trim(), ww = box.querySelector("#li-ww").value;
    if (!mail || ww.length < 8){ status("Vul een e-mailadres en een wachtwoord van minstens 8 tekens in."); return; }
    const {error} = await client.auth.signUp({email: mail, password: ww});
    status(error ? "Account maken lukte niet: " + error.message : "Gelukt. Open de mail en klik op de bevestigingslink. Kom daarna terug en log in.");
  });
}

async function start(){
  if (!ingesteld || !window.supabase){ klaarZetten(false); return; }
  client = window.supabase.createClient(CFG.supabaseUrl, CFG.supabaseAnonKey, {auth: {persistSession: true, autoRefreshToken: true}});
  const {data} = await client.auth.getSession();
  sessie = data.session;
  client.auth.onAuthStateChange((_e, s) => { sessie = s; });
  if (sessie) lidCheck(); else toonLogin();
}
// Hoort dit e-mailadres bij het huis? Anders zie je een lege voorraad, dus eerst duidelijk zeggen
async function lidCheck(){
  const mail = ((sessie && sessie.user && sessie.user.email) || "").toLowerCase();
  window.voorraadEmail = mail;
  try{
    const {data, error} = await client.from("leden").select("email").ilike("email", mail.replace(/[%_\\]/g, "\\$&")).limit(1).maybeSingle();
    if (!error && !data){ toonGeenLid(mail); return; }
  }catch{}
  klaarZetten(true);
}
function toonGeenLid(mail){
  document.getElementById("login")?.remove();
  const box = el(`<div id="login" class="loginbox" role="dialog" aria-modal="true"><div class="loginkaart">
    <h1>Nog geen toegang</h1>
    <p class="sub">Je bent ingelogd als <b>${esc(mail)}</b>, maar dit adres hoort nog niet bij jullie huis. Daarom zie je de voorraad, de boodschappen en het menu niet.</p>
    <p class="small">Open de app op een telefoon die al wel toegang heeft. Ga naar Instellingen (het tandwiel), zet dit adres bij <b>Toegang tot ons huis</b> en tik op Toegang geven. Kom daarna hier terug.</p>
    <div class="row"><button class="btn primary" id="gl-opnieuw">Opnieuw proberen</button><button class="btn ghost" id="gl-uit">Ander adres gebruiken</button></div>
  </div></div>`);
  document.body.append(box);
  box.querySelector("#gl-opnieuw").onclick = () => location.reload();
  box.querySelector("#gl-uit").onclick = async () => { await client.auth.signOut(); location.reload(); };
}
// Instellingen: een ander e-mailadres toegang geven
document.addEventListener("submit", async ev => {
  if (!ev.target || ev.target.id !== "lidForm") return;
  ev.preventDefault(); ev.stopImmediatePropagation();
  const inp = document.getElementById("lidIn"), uit = document.getElementById("lidUit");
  const mail = (inp.value || "").trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(mail)){ uit.textContent = "Dat lijkt geen e-mailadres."; return; }
  uit.textContent = "Bezig…";
  const {error} = await client.from("leden").insert({email: mail});
  if (!error || error.code === "23505"){ inp.value = ""; uit.textContent = mail + " heeft nu toegang. Log op die telefoon in met dit adres (of tik daar op Opnieuw proberen)."; return; }
  uit.innerHTML = "Dit moet nog één keer ingesteld worden in Supabase. Open Supabase &gt; SQL Editor, plak de regels uit <b>toegang.sql</b> en klik op Run. Of voeg het adres toe via Table Editor &gt; leden &gt; Insert row.";
}, true);

// ---------- opslag (zelfde vorm als de Claude-database) ----------
function maakDb(){
  const data = new Map();      // coll -> Map(id -> body)
  const geladen = new Set();
  const luisteraars = new Map(); // coll -> Set(fn)
  let kanaal = null;
  const snap = coll => {
    const m = data.get(coll) || new Map();
    const docs = [...m.entries()].map(([id, d]) => ({id, exists: true, data: () => d, metadata: {fromCache: false, hasPendingWrites: false}}));
    return {docs, size: docs.length, empty: !docs.length, docChanges: () => [], metadata: {fromCache: !geladen.has(coll), hasPendingWrites: false}};
  };
  const meld = coll => (luisteraars.get(coll) || new Set()).forEach(fn => { try{ fn(snap(coll)); }catch(e){ console.warn(e); } });
  async function laad(coll){
    const {data: rijen, error} = await client.from("docs").select("id,data").eq("coll", coll);
    if (error) throw {code: "unavailable", message: error.message};
    const m = new Map(); for (const r of rijen) m.set(r.id, r.data);
    data.set(coll, m); geladen.add(coll); meld(coll);
  }
  function zorgKanaal(){
    if (kanaal) return;
    kanaal = client.channel("docs-alles").on("postgres_changes", {event: "*", schema: "public", table: "docs"}, p => {
      const rij = p.eventType === "DELETE" ? p.old : p.new; if (!rij || !rij.coll) return;
      const m = data.get(rij.coll); if (!m) return;
      if (p.eventType === "DELETE") m.delete(rij.id); else m.set(rij.id, rij.data);
      meld(rij.coll);
    }).subscribe();
  }
  // iPhone zet de verbinding stil op de achtergrond: bij terugkomen alles opnieuw ophalen
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") for (const c of geladen) laad(c).catch(() => {}); });
  function collectie(coll){
    return {
      path: coll,
      onSnapshot(next, fout){
        if (!luisteraars.has(coll)) luisteraars.set(coll, new Set());
        luisteraars.get(coll).add(next); zorgKanaal();
        if (geladen.has(coll)) setTimeout(() => next(snap(coll)), 0); else laad(coll).catch(e => fout && fout(e));
        return () => luisteraars.get(coll).delete(next);
      },
      doc(id){ return document_(coll, id); }
    };
  }
  function document_(coll, id){
    return {
      id, path: coll + "/" + id,
      async set(body){
        const m = data.get(coll) || new Map(); data.set(coll, m); m.set(id, body); meld(coll);
        const {error} = await client.from("docs").upsert({coll, id, data: body, updated_at: new Date().toISOString()});
        if (error) throw {code: /permission|policy|row-level/i.test(error.message) ? "invalid_argument" : "unavailable", message: error.message};
      },
      async delete(){
        const m = data.get(coll); if (m){ m.delete(id); meld(coll); }
        const {error} = await client.from("docs").delete().eq("coll", coll).eq("id", id);
        if (error) throw {code: "unavailable", message: error.message};
      },
      onSnapshot(next, fout){
        return collectie(coll).onSnapshot(s => { const d = s.docs.find(x => x.id === id); next(d || {id, exists: false, data: () => undefined, metadata: s.metadata}); }, fout);
      }
    };
  }
  return {
    collection: collectie,
    doc(path){ const [c, i] = path.split("/"); return document_(c, i); }
  };
}

// ---------- Claude, alleen na een tik en toestemming ----------
function vraagToestemming(){
  try{ if (sessionStorage.getItem("vk.claudeOk") === "1") return Promise.resolve(true); }catch{}
  return new Promise(res => {
    const box = el(`<div class="loginbox" role="dialog" aria-modal="true"><div class="loginkaart">
      <h2>Claude om hulp vragen?</h2>
      <p>De foto of tekst wordt naar Claude gestuurd om te lezen. Dat kost ongeveer 2 tot 5 cent van jullie tegoed.</p>
      <label class="row small"><input type="checkbox" id="cl-onthoud"> Niet meer vragen tot ik de app sluit</label>
      <div class="row"><button class="btn primary" id="cl-ja">Ja, vraag Claude</button><button class="btn ghost" id="cl-nee">Nee</button></div>
    </div></div>`);
    document.body.append(box);
    box.querySelector("#cl-ja").onclick = () => { try{ if (box.querySelector("#cl-onthoud").checked) sessionStorage.setItem("vk.claudeOk", "1"); }catch{} box.remove(); res(true); };
    box.querySelector("#cl-nee").onclick = () => { box.remove(); res(false); };
  });
}
function naarBase64(blob){
  return new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(String(r.result).split(",")[1]); r.onerror = rej; r.readAsDataURL(blob); });
}
async function vraagClaude(input, opts){
  opts = opts || {};
  const prompt = Array.isArray(input) ? input.map(m => m.content).join("\n\n") : String(input);
  if (!(await vraagToestemming())) throw {code: "declined", message: "Niet gestuurd"};
  const beelden = [];
  for (const b of [].concat(opts.images || []).slice(0, 5)) beelden.push({media_type: b.type && /^image\/(jpeg|png|webp|gif)$/.test(b.type) ? b.type : "image/jpeg", data: await naarBase64(b)});
  const {data} = await client.auth.getSession(); const token = data.session && data.session.access_token;
  if (!token) throw {code: "session_expired", message: "Opnieuw inloggen"};
  let res;
  try{
    res = await fetch(CFG.supabaseUrl + "/functions/v1/claude", {
      method: "POST", signal: opts.signal,
      headers: {"Content-Type": "application/json", "Authorization": "Bearer " + token, "apikey": CFG.supabaseAnonKey},
      body: JSON.stringify({prompt, images: beelden, snel: opts.modelTier === "quick"})
    });
  }catch(e){ if (e && e.name === "AbortError") throw {code: "cancelled"}; throw {code: "upstream_error", message: String(e)}; }
  const j = await res.json().catch(() => ({}));
  if (!res.ok) throw {code: res.status === 429 ? "rate_limited" : res.status === 401 ? "session_expired" : res.status === 403 ? "not_granted" : j.code || "upstream_error", message: j.error || res.statusText};
  return String(j.text || "");
}
function leesJson(t){
  try{ return JSON.parse(t); }catch{}
  const f = t.match(/```(?:json)?\s*([\s\S]*?)```/); if (f){ try{ return JSON.parse(f[1]); }catch{} }
  const a = Math.min(...["{","["].map(c => { const i = t.indexOf(c); return i < 0 ? Infinity : i; }));
  const z = Math.max(t.lastIndexOf("}"), t.lastIndexOf("]"));
  if (a !== Infinity && z > a){ try{ return JSON.parse(t.slice(a, z + 1)); }catch{} }
  throw {code: "invalid_json", text: t};
}
function maakSample(){
  const s = async (input, opts) => ({text: await vraagClaude(input, opts), truncated: false, modelTierApplied: "default"});
  s.json = async (input, opts) => leesJson(await vraagClaude(input, opts));
  s.limits = async () => ({maxPromptBytes: 200000, images: {maxCount: 5, maxInputBytes: 20000000, mediaTypes: ["image/jpeg","image/png","image/webp"]}});
  return s;
}

// ---------- de brug die de app gebruikt ----------
let db = null, sample = null;
window.claude = {
  async use(naam){
    const ok = await klaar;
    if (!ok) return null;
    if (naam === "db") return db || (db = maakDb());
    if (naam === "sample") return CFG.claudeAan === false ? null : (sample || (sample = maakSample()));
    return null;
  }
};
// Recept van een website ophalen via de eigen Supabase-functie "recept" (gratis, zonder Claude)
window.receptOphalen = async url => {
  if (!(await klaar) || !client) throw {message: "Log eerst in. Dan kan de app recepten ophalen."};
  const {data} = await client.auth.getSession(); const token = data.session && data.session.access_token;
  if (!token) throw {message: "Log opnieuw in en probeer het nog eens."};
  // De functie heet "recept"; staat er in config.js een andere naam, dan proberen we die ook.
  const namen = [...new Set([CFG.receptFunctie, "recept"].filter(Boolean))];
  let res;
  for (const naam of namen){
    try{
      res = await fetch(CFG.supabaseUrl + "/functions/v1/" + encodeURIComponent(naam), {method: "POST",
        headers: {"Content-Type": "application/json", "Authorization": "Bearer " + token, "apikey": CFG.supabaseAnonKey},
        body: JSON.stringify({url})});
    }catch{ throw {message: "Geen verbinding. Probeer het zo nog eens."}; }
    if (res.status !== 404) break;
  }
  const j = await res.json().catch(() => ({}));
  if (res.status === 404) throw {message: "Het ophalen van recepten is nog niet ingesteld in Supabase (functie \"recept\", melding 404)."};
  if (!res.ok) throw {message: (j.error || j.msg || j.message || "Ophalen lukte niet.") + " (melding " + res.status + ")"};
  return j;
};
window.voorraadUitloggen = async () => { if (client){ await client.auth.signOut(); location.reload(); } };
start();
})();
