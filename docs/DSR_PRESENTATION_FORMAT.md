# DSR-presentatieformaat

## Doel

Iedere dagelijkse DSR wordt naast de volledige, controleerbare bronrapportage ook compact en besluitgericht gepresenteerd. Deze presentatie verandert geen enkele berekening, selectievoorwaarde of handelsregel.

## Vaste volgorde

De rapportage volgt de rubrieken van het gegenereerde DSR-rapport:

- Bovenaan: gegevensdatum, FULL/PARTIAL-status en DSR-kwaliteit (kernkwaliteit en datadekking afzonderlijk).
1. **Marktbeeld**
   - Toon SPX, QQQ en het marktregime op basis van beschikbare gegevens.
2. **justETF — Wereldwijde ETF Top 10 (1M)**
   - Toon de tien hoogste 1-maandsrendementen uit het volledige Top 100-universum, nadat dubbele ISIN's zijn verwijderd.
   - Toon een nieuwe Top 10-rang 1–10 op basis van 1-maandsrendement; het hoogste rendement staat bovenaan. Bij gelijke 1M-rendementen bepaalt de oorspronkelijke justETF-rang de volgorde.
   - Lijn alle kolommen van de justETF-tabel links uit.
   - Toon thematische raakvlakken met actuele DSR-tickers als subonderdeel van deze rubriek.
3. **Brondekking**
   - Vermeld de status, tickerdekking, laatste succesvolle update en eventuele bronproblemen.
   - Maak onderscheid tussen actuele gegevens en fallbackgegevens.
4. **Long-kandidaten**
   - Toon alle technisch gekwalificeerde Long-kandidaten; verberg geen kandidaten stilzwijgend.
   - Kandidaten met zowel HA = UP als Inside Day + Up Day = JA komen bovenaan. De bestaande volgorde binnen die groep en de volgorde van alle overige kandidaten blijven behouden.
   - Vermeld per kandidaat minimaal ticker, slotkoers, technische score, afstand tot EMA8, RVOL 5/21 en een korte onderbouwing.
   - Maak duidelijk onderscheid tussen volledig gekwalificeerd, watchlist en niet gekwalificeerd. De prioriteitsvolgorde is geen extra filter of automatische entryvoorwaarde.
   - Een EMA8-afstand van meer dan 5% is informatief en mag op zichzelf geen kandidaat blokkeren.
5. **Short**
   - Toon alle technisch gekwalificeerde Short-kandidaten afzonderlijk.
   - Vermeld HA-status, technische score en beschikbare borrow-informatie.
   - Een Short is niet bevestigd wanneer de geldende HA-voorwaarden niet zijn vervuld.
   - Maak duidelijk onderscheid tussen borrow-beschikbaarheid en een gegarandeerde locate.
   - Toon daarna het afzonderlijke, informatieve overzicht van tickers met zowel Inside Day als Up Day = JA.
6. **HA-signalen**
   - Toon de beschikbare Long- en Short-HA-signalen.
7. **Nieuws-/eventsignalen**
   - Toon relevante nieuws- en risicoinformatie en vermeld onbekende of nog te beoordelen gegevens.
8. **Nog niet volledig uitgevoerd**
   - Vermeld alle onderdelen die niet volledig zijn uitgevoerd en leg de oorzaak uit.

## Betrouwbaarheidsregels

- Gebruik uitsluitend waarden uit de actuele DSR-bestanden en controleer de gegevensdatum.
- Verzin geen koers, pivot, stop, koersdoel, nieuwsfeit of bronstatus.
- Houd Long en Short gescheiden.
- De vastgelegde DSR-entryvoorwaarden blijven leidend; deze presentatie mag ze niet wijzigen.
- De Long-prioriteit is een presentatievolgorde van kandidaten die door de bestaande technische selectie zijn gekomen. Ze mag een kandidaat niet alsnog goedkeuren of afkeuren.
- Bij PARTIAL moet de oorzaak zichtbaar blijven; noem de DSR niet FULL.
- Toon alle tickers uit de gecontroleerde dataset, ook wanneer er nul entrywaardige kandidaten zijn.

## Wat dit document niet wijzigt

Dit document wijzigt geen Python-code, workflow, tickerbronnen, filters, scores, HA-regels, SMA-regels, entryvoorwaarden, fundamentals, borrow-controles of nieuwscontroles. Het legt uitsluitend de gewenste vaste presentatie en de bijbehorende rapportagediscipline vast.
