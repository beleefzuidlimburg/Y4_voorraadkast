-- Eenmalig: laat gezinsleden in de app zelf een ander e-mailadres toegang geven.
-- Plak dit in Supabase > SQL Editor en klik op Run.
drop policy if exists "gezin voegt lid toe" on public.leden;
create policy "gezin voegt lid toe" on public.leden
  for insert to authenticated
  with check (exists (select 1 from public.leden l where l.email = lower(auth.jwt() ->> 'email')) and email = lower(email));
grant insert on public.leden to authenticated;
