# Y4 Voorraadkast

De voorraad-app van ons gezin: wat ligt er in de kasten, wat is op, boodschappenlijst, weekmenu, recepten en allergieën per persoon.

- De app zelf: https://beleefzuidlimburg.github.io/Y4_voorraadkast/
- Op de iPhone: open de link in Safari, tik op de deelknop en kies **Zet op beginscherm**.
- Gegevens staan in Supabase en zijn alleen zichtbaar voor ingelogde gezinsleden (zie `bron/pwa-src/supabase/schema.sql`).
- `config.js` bevat alleen het openbare Supabase-adres en de *anon public* key. Zet hier nooit een geheime sleutel neer.

Bronbestanden staan in `bron/`. `bron/pwa-src/build.py` bouwt de app uit `bron/voorraad.html`.
