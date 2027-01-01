# DSR-presentatieformaat

## Doel

Iedere dagelijkse DSR wordt naast de volledige, controleerbare bronrapportage ook compact en besluitgericht gepresenteerd. Deze presentatie verandert geen enkele berekening, selectievoorwaarde of handelsregel.

## Vaste volgorde

1. **Gegevensdatum en volledigheid**
   - Toon de datum van de laatst voltooide Amerikaanse handelssessie.
   - Vermeld FULL/PARTIAL en leg iedere ontbrekende of verouderde bron uit.
   - Maak onderscheid tussen actuele gegevens en fallbackgegevens.

2. **Long-prioriteit**
   - Geef bovenaan de aandelen die volgens de bestaande DSR-selectie entrywaardig zijn.
   - Rangschik deze op de inhoudelijke prioriteit van ChatGPT.
   - Toon per aandeel minimaal ticker, slotkoers, technische score, afstand tot EMA8, RVOL 5/21 en een korte onderbouwing.
   - De prioriteitsvolgorde is een beoordeling, geen extra filter of automatische entryvoorwaarde.
   - Beoordeel onder meer technische sterkte, momentum, relatieve sterkte, volume, EMA8-afstand en relevante nieuws-/risico-informatie.
   - Een EMA8-afstand van meer dan 5% is informatief en mag op zichzelf geen kandidaat blokkeren.

3. **Overige Long-kandidaten**
   - Toon alle overige Long-kandidaten die de technische selectie hebben gehaald.
   - Vermeld ticker, technische score en bron(nen).
   - Benoem relevante aandachtspunten of redenen waarom een kandidaat niet bovenaan staat.
   - Verberg geen kandidaten stilzwijgend.

4. **Short-kant**
   - Toon alle technisch gekwalificeerde Short-kandidaten afzonderlijk.
   - Vermeld HA-status, technische score en beschikbare borrow-informatie.
   - Een Short is niet bevestigd wanneer de geldende HA-voorwaarden niet zijn vervuld.
   - Maak duidelijk onderscheid tussen borrow-beschikbaarheid en een gegarandeerde locate.

5. **Overige en onvolledige tickers**
   - Toon tickers met onvoldoende score, ontbrekende koersgegevens of onbekende status.
   - Vermeld kort waarom ze niet in de prioriteitslijsten staan.
   - ONBEKEND is nooit hetzelfde als PASS of FAIL.

6. **Marktbeeld en DSR-kwaliteit**
   - Toon SPX, QQQ en het marktregime op basis van beschikbare gegevens.
   - Toon aantallen voor unieke tickers, technische kandidaten, fundamentele beoordeling, entrywaardige Longs en Short-kandidaten.
   - Toon kernkwaliteit en datadekking afzonderlijk.
   - Benoem expliciet wat wel en niet is bijgewerkt.

7. **Eindconclusie**
   - Sluit af met een genummerde prioriteitenlijst.
   - Maak onderscheid tussen entrywaardig, watchlist en geen bevestigde entry.
   - Claim nooit een actuele koersrun wanneer alleen opgeslagen slotkoersen zijn gecontroleerd.

## Aanvullende vaste weergave (2027-01-01)

- In de Long-kandidatenlijst komen aandelen met zowel HA = UP als Inside Day + Up Day = JA bovenaan. De bestaande volgorde binnen die groep en de volgorde van alle overige kandidaten blijven behouden. Dit wijzigt geen selectie- of kwalificatieregel.
- justETF krijgt een eigen genummerde rubriek: **Wereldwijde ETF Top 10 (1M)**.
- De justETF-selectie wordt bepaald door de tien hoogste 1-maandsrendementen uit het volledige Top 100-universum, nadat dubbele ISIN's zijn verwijderd. Afzonderlijke ISIN's blijven afzonderlijke fondsen.
- Toon de oorspronkelijke justETF-rang (niet een nieuwe Top 10-rang) en sorteer de geselecteerde tien oplopend op dat oorspronkelijke rangnummer.
- Lijn alle kolommen van de justETF-tabel links uit.
- De thematische raakvlakken blijven gebaseerd op dezelfde actuele, ontdubbelde Top 10.

## Betrouwbaarheidsregels

- Gebruik uitsluitend waarden uit de actuele DSR-bestanden en controleer de gegevensdatum.
- Verzin geen koers, pivot, stop, koersdoel, nieuwsfeit of bronstatus.
- Houd Long en Short gescheiden.
- De vastgelegde DSR-entryvoorwaarden blijven leidend; deze presentatie mag ze niet wijzigen.
- De Long-prioriteit is een kwalitatieve rangschikking van kandidaten die de bestaande selectie al hebben doorstaan. Ze mag een kandidaat niet alsnog goedkeuren of afkeuren.
- Bij PARTIAL moet de oorzaak zichtbaar blijven; noem de DSR niet FULL.
- Toon alle tickers uit de gecontroleerde dataset, ook wanneer er nul entrywaardige kandidaten zijn.

## Wat dit document niet wijzigt

Dit document wijzigt geen Python-code, workflow, tickerbronnen, filters, scores, HA-regels, SMA-regels, entryvoorwaarden, fundamentals, borrow-controles of nieuwscontroles. Het legt uitsluitend de gewenste vaste presentatie en de bijbehorende rapportagediscipline vast.
