-- Onze Voorraadkast: plak dit in Supabase > SQL Editor en klik op Run.
-- Vervang eerst de twee e-mailadressen onderaan door die van jullie.

create table if not exists public.leden (
  email text primary key
);

create table if not exists public.docs (
  coll text not null,
  id text not null,
  data jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now(),
  primary key (coll, id)
);

alter table public.leden enable row level security;
alter table public.docs enable row level security;

-- Een gezinslid mag alleen zien dat hij zelf lid is
drop policy if exists "eigen lidmaatschap" on public.leden;
create policy "eigen lidmaatschap" on public.leden
  for select to authenticated
  using (email = lower(auth.jwt() ->> 'email'));

-- Alleen gezinsleden lezen en schrijven de voorraad
drop policy if exists "gezin leest" on public.docs;
drop policy if exists "gezin schrijft" on public.docs;
create policy "gezin leest" on public.docs
  for select to authenticated
  using (exists (select 1 from public.leden l where l.email = lower(auth.jwt() ->> 'email')));
create policy "gezin schrijft" on public.docs
  for all to authenticated
  using (exists (select 1 from public.leden l where l.email = lower(auth.jwt() ->> 'email')))
  with check (exists (select 1 from public.leden l where l.email = lower(auth.jwt() ->> 'email')));

-- Toegang voor ingelogde gebruikers (de regels hierboven bepalen wie wat ziet)
grant usage on schema public to authenticated;
grant select, insert, update, delete on public.docs to authenticated;
grant select, insert on public.leden to authenticated;

-- Adressen altijd in kleine letters bewaren (hoofdletters maken dan niet uit)
create or replace function public.leden_klein() returns trigger language plpgsql as $$
begin new.email := lower(trim(new.email)); return new; end $$;
drop trigger if exists leden_klein on public.leden;
create trigger leden_klein before insert or update on public.leden
  for each row execute function public.leden_klein();

-- Gezinsleden mogen in de app een ander e-mailadres toegang geven
drop policy if exists "gezin voegt lid toe" on public.leden;
create policy "gezin voegt lid toe" on public.leden
  for insert to authenticated
  with check (exists (select 1 from public.leden l where l.email = lower(auth.jwt() ->> 'email'))));

-- Live bijwerken tussen telefoons
alter table public.docs replica identity full;
do $$ begin
  alter publication supabase_realtime add table public.docs;
exception when duplicate_object then null; end $$;

-- >>> Pas deze adressen aan (kleine letters) <<<
insert into public.leden (email) values
  ('naam1@voorbeeld.nl'),
  ('naam2@voorbeeld.nl')
on conflict do nothing;
