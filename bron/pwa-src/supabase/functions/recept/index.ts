// Supabase Edge Function "recept": haalt een recept op van een website (gratis, zonder Claude).
// Leest het recept dat de meeste receptensites voor Google in de pagina zetten (schema.org "Recipe").
// Alleen voor ingelogde gezinsleden uit de tabel "leden".
import { createClient } from "npm:@supabase/supabase-js@2";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const antwoord = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json" } });

// deno-lint-ignore no-explicit-any
type Obj = Record<string, any>;

const ontsnap = (t: string) =>
  t.replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/&#0?39;|&apos;/g, "'")
    .replace(/&lt;/g, "<").replace(/&gt;/g, ">")
    .replace(/&#(\d+);/g, (_, n) => String.fromCharCode(+n))
    .replace(/\s+/g, " ").trim();

function zoekRecept(x: unknown): Obj | null {
  if (!x || typeof x !== "object") return null;
  if (Array.isArray(x)) { for (const y of x) { const r = zoekRecept(y); if (r) return r; } return null; }
  const o = x as Obj;
  const t = o["@type"];
  if (t === "Recipe" || (Array.isArray(t) && t.includes("Recipe"))) return o;
  for (const k of ["@graph", "mainEntity", "itemListElement"]) { const r = zoekRecept(o[k]); if (r) return r; }
  return null;
}

function stappen(x: unknown): string[] {
  if (!x) return [];
  if (typeof x === "string") return ontsnap(x).split(/(?<=\.)\s+(?=[A-Z])/).filter(Boolean);
  if (Array.isArray(x)) return x.flatMap(stappen);
  const o = x as Obj;
  if (o["@type"] === "HowToSection") return stappen(o.itemListElement);
  if (o.text) return [ontsnap(String(o.text))];
  if (o.name) return [ontsnap(String(o.name))];
  return [];
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return antwoord({ error: "Alleen POST" }, 405);

  const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_ANON_KEY")!, {
    global: { headers: { Authorization: req.headers.get("Authorization") ?? "" } },
  });
  const { data: { user } } = await sb.auth.getUser();
  if (!user) return antwoord({ error: "Niet ingelogd" }, 401);
  const { data: lid } = await sb.from("leden").select("email").ilike("email", (user.email ?? "").toLowerCase().replace(/[%_\\]/g, "\\$&")).maybeSingle();
  if (!lid) return antwoord({ error: "Geen gezinslid" }, 403);

  let url: URL;
  try {
    const body = await req.json();
    url = new URL(String(body.url ?? "").trim());
  } catch { return antwoord({ error: "Dit is geen geldige link" }, 400); }
  if (url.protocol !== "https:" && url.protocol !== "http:") return antwoord({ error: "Dit is geen webpagina" }, 400);
  if (/^(localhost|127\.|10\.|192\.168\.|169\.254\.|\[)/.test(url.hostname) || url.hostname.endsWith(".internal")) {
    return antwoord({ error: "Dit adres kan niet" }, 400);
  }

  let html = "";
  try {
    const r = await fetch(url, {
      redirect: "follow",
      signal: AbortSignal.timeout(12000),
      headers: { "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1", "Accept-Language": "nl-NL,nl;q=0.9" },
    });
    if (!r.ok) return antwoord({ error: `De website gaf geen antwoord (${r.status})` }, 502);
    html = (await r.text()).slice(0, 3_000_000);
  } catch { return antwoord({ error: "De website is niet bereikbaar" }, 502); }

  let recept: Obj | null = null;
  for (const m of html.matchAll(/<script[^>]*application\/ld\+json[^>]*>([\s\S]*?)<\/script>/gi)) {
    try { recept = zoekRecept(JSON.parse(m[1].trim())); } catch { /* volgende */ }
    if (recept) break;
  }
  const titel = ontsnap((html.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1] || "");
  if (!recept || !Array.isArray(recept.recipeIngredient) || !recept.recipeIngredient.length) {
    return antwoord({ error: "Op deze pagina staat geen recept dat de app kan lezen", titel }, 422);
  }
  const yieldRaw = Array.isArray(recept.recipeYield) ? recept.recipeYield.join(" ") : String(recept.recipeYield ?? "");
  const personen = parseInt((yieldRaw.match(/\d+/) || [""])[0], 10) || null;
  const cat = [recept.recipeCategory, recept.keywords].flat().join(" ").toLowerCase();
  return antwoord({
    naam: ontsnap(String(recept.name ?? titel)).slice(0, 80),
    personen,
    soort: /bak|cake|taart|koek|vlaai|brood|dessert|gebak|muffin|cookie/.test(cat + " " + String(recept.name ?? "").toLowerCase()) ? "Bakken" : "Avondeten",
    ingredienten: recept.recipeIngredient.map((x: unknown) => ontsnap(String(x))).filter(Boolean).slice(0, 60),
    stappen: stappen(recept.recipeInstructions).slice(0, 40).map((s, i) => `${i + 1}. ${s}`).join("\n").slice(0, 6000),
    bron: url.toString(),
  });
});
