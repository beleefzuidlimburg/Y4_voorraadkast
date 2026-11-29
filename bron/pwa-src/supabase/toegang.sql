-- Eenmalig plakken in Supabase > SQL Editor en klik op Run.
-- 1) Hoofdletters maken niet meer uit: alle adressen in leden worden kleine letters,
--    ook als je later iets met een hoofdletter invult (bijv. @Hotmail.com).
update public.leden set email = lower(trim(email)) where email <> lower(trim(email));
create or replace function public.leden_klein() returns trigger language plpgsql as $$
begin new.email := lower(trim(new.email)); return new; end $$;
drop trigger if exists leden_klein on public.leden;
create trigger leden_klein before insert or update on public.leden
  for each row execute function public.leden_klein();

-- 2) Gezinsleden mogen in de app (Instellingen > Toegang tot ons huis) een ander adres toegang geven
drop policy if exists "gezin voegt lid toe" on public.leden;
create policy "gezin voegt lid toe" on public.leden
  for insert to authenticated
  with check (exists (select 1 from public.leden l where l.email = lower(auth.jwt() ->> 'email')));
grant insert on public.leden to authenticated;
