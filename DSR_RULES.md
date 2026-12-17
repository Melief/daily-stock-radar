# Daily Stock Radar (DSR) — bindende werkspecificatie

Status: afgesproken werkwijze; nog niet volledig in software geïmplementeerd.
Doel: een betrouwbare, compacte dagelijkse beleggingsanalyse. De markt, kandidaten en beslissingen hebben prioriteit boven workflow-onderhoud.

## 1. Algemene uitvoeringsregels

1. Gebruik de laatst voltooide reguliere Amerikaanse handelssessie. Vermeld de datum van de koersgegevens.
2. Gebruik uitsluitend daadwerkelijk beschikbare en controleerbare gegevens. Verzin geen koers, score, pivot, sector, industry, volume, SW-score of short-beschikbaarheid.
3. Maak onderscheid tussen: ingelezen, technisch gecontroleerd, fundamenteel gecontroleerd en SW-gecontroleerd.
4. Ontbrekende of onbetrouwbare gegevens worden expliciet als ONBEKEND vermeld. Onbekend is nooit hetzelfde als akkoord.
5. Een ontbrekende controle mag de rest van het rapport niet stilzwijgend goedkeuren. Rapporteer de beperking en geef geen definitief positief actieadvies waarvoor de controle ontbreekt.
6. Wijzig bestaande bronbestanden, berekeningen, instellingen en uitvoerfrequenties niet zonder aantoonbare noodzaak en voorafgaande analyse.
7. Geen SMA200-filter of SMA200-weergave.

## 2. Vaste tickerbronnen

De DSR-universum wordt gevormd door deze zes bronnen, samengevoegd en ontdubbeld:

1. Sector Top Tickers — `tickers.txt`
2. FV Momentum Darvas — `finviz_tickers.csv` en `finviz_url.txt`; bestandsnamen/URL niet hernoemen
3. Blue Sky — `data/blue_sky_tickers.csv` en `blue_sky_url.txt`
4. VYUS holdings — `data/vyus_tickers.csv`
5. Simpel Monsters — `data/simpel_monsters_tickers.csv`
6. Follow Thrue — `data/follow_thrue_tickers.csv`

Geen TradingView-bron toevoegen. Blue Sky is de expliciet afgesproken zesde bron en wordt als afzonderlijke bron getoond; het is geen vervanging van FV Momentum Darvas.

Blue Sky wordt afzonderlijk ververst via `scripts/test_blue_sky.py` en daarna samen met de andere vijf bronnen opgenomen in de HA-merge via `data/dsr_ticker_sources.json`. De bronbestanden blijven gescheiden; de gecombineerde tickerlijst wordt ontdubbeld en behoudt per ticker alle bronvermeldingen.

Toon per ticker altijd de bron of alle bronnen waaruit de ticker afkomstig is. Gebruik in de presentatie de namen **FV Momentum Darvas** en **Blue Sky** voor de twee afzonderlijke Finviz-bronnen.

Toon per ticker altijd:
- Ticker
- Bron(nen)
- Sector
- Industry

Ontbrekende sector- of industrygegevens worden als ONBEKEND getoond, niet weggelaten of geraden.

Broncontrole vermeldt aantallen per bron, totaal ingelezen tickers, aantal unieke tickers na ontdubbelen, overlaps en eventuele bronfouten. Als één bron faalt, ga door met de overige bronnen en markeer de DSR als onvolledig.

### Bronactualiteit en volledigheid

- Iedere automatisch ververste bron heeft een afzonderlijk statusbestand onder `data/source_status/` met laatste poging, resultaat, laatste succesvolle verversing en foutmelding.
- De maximale ouderdom voor automatische bronnen is configureerbaar per bron; de huidige grens is 96 uur.
- Een ontbrekende status wordt `UNKNOWN`: een bestaand bronbestand mag alleen als expliciete fallback worden gebruikt en maakt de DSR PARTIAL.
- Na een mislukte verversing mag de vorige succesvolle brondata alleen worden gebruikt zolang die binnen de ingestelde ouderdomsgrens valt; de DSR blijft dan PARTIAL.
- Een verlopen of nooit succesvol opgehaalde automatische bron wordt uitgesloten. Andere geldige bronnen blijven verwerkt.
- Sector Top Tickers is handmatig beheerd en wordt als `MANUAL` weergegeven; er wordt geen automatische verversingstijd verzonnen.
- `data/dsr_source_status.csv` rapporteert bronactualiteit; `data/dsr_run_status.json` rapporteert afzonderlijk bronstatus, HA-pipeline, technische analysebeschikbaarheid en de DSR-status.
- Zolang marktcontext, volledige Long-/Short-selectie, SW-controle, short-risicocontrole, nieuwscontrole en het geconsolideerde dagrapport niet zijn geïmplementeerd, blijft de totale DSR-status PARTIAL. Een volledig geslaagde HA-pipeline mag nooit als VOLLEDIGE DSR worden aangeduid.
- De VYUS-verversing loopt op werkdagen om 03:45 Amsterdam (01:45 UTC in de zomer, 02:45 UTC in de winter). De definitieve DSR-ochtendrun loopt om 04:00 Amsterdam (02:00 UTC in de zomer, 03:00 UTC in de winter). Beide tijden worden DST-veilig gecontroleerd; de frequentie blijft op werkdagen dagelijks. De VYUS scheduled workflow triggert niet afzonderlijk een extra HA-run; de 04:00 DSR-snapshot verwerkt de vernieuwde of expliciet mislukte VYUS-status.

## 3. Marktbeeld

Begin het rapport met een korte marktconclusie op basis van SPX en QQQ:
- trend en positie ten opzichte van SMA20 en SMA50;
- momentum en relevante steun-/weerstandsniveaus;
- relatieve sterkte/zwakte en algemene risk-on/risk-off-context.

Voor SPX en QQQ worden steun en weerstand bepaald met bevestigde vijf-sessie swing-pivots (twee voltooide candles links en rechts), binnen een lookback van 126 voltooide sessies. Toon de dichtstbijzijnde bevestigde swing-steun onder de slotkoers en weerstand erboven, inclusief pivotdatum. Dit zijn referentieniveaus, geen zelfstandige entrysignalen.

Gebruik de meest recente voltooide sessie. Maak duidelijk wanneer een marktindicator niet is gecontroleerd. De marktcontext beïnvloedt de terughoudendheid en timing van adviezen, maar vervangt de individuele aandelentoets niet.

## 4. Technische basis voor Long en Short

- Technische beoordeling op een schaal van 3/5 tot en met 5/5 voor kandidaten die de selectie halen.
- De vijf technische scoreonderdelen zijn:
  1. Trend: Long 1 punt als de slotkoers boven SMA20 én SMA50 ligt; Short 1 punt als de slotkoers onder beide ligt. De onderlinge verhouding SMA20/SMA50 levert voor deze score geen extra eis of punt op.
  2. Momentum: Long 1 punt bij positief 21-sessiesmomentum; Short 1 punt bij negatief 21-sessiesmomentum.
  3. Relatieve sterkte: Long 1 punt als het 21-sessiesrendement hoger is dan QQQ; Short 1 punt als het lager is dan QQQ. SPX blijft onderdeel van de marktcontext, maar niet van deze scorecomponent.
  4. Volume: 1 punt bij RVOL 5/21 >=1,25.
  5. Structuur: Long 1 punt bij hogere toppen én hogere bodems; Short 1 punt bij lagere toppen én lagere bodems. Vergelijk de laatste 10 voltooide sessies met de voorafgaande 10 sessies.
- De technische score is de som van deze vijf afzonderlijke binaire controles. Een ontbrekende controle blijft ONBEKEND en wordt niet als 0 gerekend; bij ontbrekende invoer wordt geen definitieve score gepubliceerd.
- Alleen scores van 3/5 t/m 5/5 kwalificeren technisch als kandidaat. De overige Long-/Short-criteria blijven afzonderlijke filters en worden niet door de score vervangen.
- Consolidatiepivot Long: bepaal de meest recente bevestigde swing low (gewone OHLC; twee voltooide candles links en rechts). De daaropvolgende consolidatieperiode bestaat uit minimaal 5 en maximaal 21 voltooide handelsdagen. De hoogste gewone High binnen die periode is het pivot. Short is gespiegeld: bevestigde swing high als oorsprong, minimaal 5 en maximaal 21 voltooide handelsdagen, en de laagste gewone Low als pivot.
- De laatste voltooide sessie wordt niet gebruikt om het pivotniveau te bepalen; die sessie wordt afzonderlijk getoetst. Een breakout/breakdown is pas bevestigd wanneer de officiële voltooide slotkoers boven het Long-pivot respectievelijk onder het Short-pivot sluit. Leg datum, officiële slotkoers en dagvolume vast. Zonder bevestigde swing-oorsprong of voldoende periode blijft het pivot ONBEKEND. De 52-weeks high en ATH blijven afzonderlijke referenties.
- SMA20 en SMA50 gebruiken; SMA200 niet gebruiken.
- RVOL-maatstaf is uitsluitend RVOL 5/21: gemiddelde dagomzet over de laatste 5 voltooide sessies gedeeld door het gemiddelde over de laatste 21 voltooide sessies.
- RVOL-duiding: <1 zwak; 1–<1,25 neutraal; 1,25–<1,50 positief; 1,50–2 sterk; >2 zeer sterk.
- De afzonderlijke indicator voor drie opeenvolgende dagen stijgend volume blijft apart staan. RSI verlaagt de technische score niet.
- Sector en industry worden per ticker vermeld.
- 52-weeks high en ATH zijn afzonderlijke referenties; gebruik split-aangepaste gegevens en vermeld ONBEKEND als betrouwbare verificatie ontbreekt.
- 52-week high/low wordt berekend uit de 252 voltooide handelsdagen vóór de laatste sessie; ATH uit de volledige beschikbare split-adjusted High-reeks vóór de laatste sessie. De laatste slotkoers wordt met deze voorafgaande referenties vergeleken, zodat een uitbraak boven 100% zichtbaar blijft. Toon afstand tot 52-week high en ATH afzonderlijk. Bij minder dan 252 sessies blijft de 52-weekwaarde ONBEKEND; een beschikbare ATH kan afzonderlijk worden getoond.
- 52-weeks-high-balk: groen >100%, oranje 95–100%, rood <95%.
- ATH-balk: groen >=90%, oranje 85–<90%, rood <85%.

### Heikin-Ashi-signalen

Gebruik voor HA-condities uitsluitend Heikin-Ashi-OHLC; gebruik gewone slotkoers alleen voor de SMA20/SMA50-voorwaarde.

- HA Long: HA Close > HA Open, HA Low = HA Open en gewone slotkoers > SMA20 én SMA50.
- HA Short: HA Close < HA Open, HA High = HA Open en gewone slotkoers < SMA20 én SMA50.
- Toon in de HA-lijst uitsluitend signalen die aan alle voorwaarden voldoen.
- Sorteer UP- en DOWN-signalen afzonderlijk oplopend op afstand tot HA Low/HA High volgens de bestaande afgesproken afstandsmaatstaf. Toon afstand op één decimaal en signaalleeftijd.
- Maak HA UP/DOWN en HA Low=Open/HA High=Open expliciet zichtbaar. Verwar gewone candles niet met HA-candles.
- De HA UP/DOWN-signaallijsten blijven een afzonderlijke technische observatie en bepalen niet langer de Long-selectie.
- Volume en RVOL spelen bij de afzonderlijke HA-signaallijsten geen rol in selectie, score, rangschikking of uitsluiting. De algemene technische volumescore voor Long- en Short-kandidaten blijft ongewijzigd.
- Een HA-signaal alleen is geen koop- of shortadvies.

## 5. Long-selectie — verplicht

### Voorselectie en kwaliteit

Momentum-breakoutbenadering, gebaseerd op Darvas, Minervini, O'Neil en IBD.

Algemene screeningsrichtlijnen:
- marktkapitalisatie minimaal USD 2 miljard;
- gemiddeld dagvolume minimaal 500.000 aandelen;
- koers boven SMA50;
- positieve operationele marge;
- ROE >10%;
- positieve omzetgroei op kwartaalbasis;
- debt/equity <1 waar betrouwbaar beschikbaar.
- Vermijd biotech-ontwikkelaars met klinisch/pijplijnrisico; leveranciers en dienstverleners aan biotech/healthcare zijn niet automatisch uitgesloten.
- NVDA blijft een expliciete uitzondering op de algemene terughoudendheid tegenover Mag7. Volg daarnaast MU, SK Hynix, Samsung/HBM en CGNX.

Ontbrekende fundamentele gegevens worden niet als geslaagd beschouwd. Maak zichtbaar welke criteria daadwerkelijk zijn gecontroleerd.

De automatische eerste controle gebruikt Yahoo Finance quoteSummary-velden: marketCap, averageVolume, operatingMargins, returnOnEquity, revenueGrowth en debtToEquity. Yahoo's debtToEquity wordt als percentage ontvangen en door 100 gedeeld om de afgesproken ratio (<1) te toetsen. Voor financiële instellingen wordt debt/equity als NVT vastgelegd in plaats van als een onbetrouwbare uitsluitingsgrond. Ontbrekende velden blijven ONBEKEND. Een biotech-industry wordt gemarkeerd voor afzonderlijke klinische-/nieuwscontrole, niet automatisch uitgesloten.

### Aanvullende verplichte Long-entryvoorwaarden

Een Long-kandidaat moet gelijktijdig aan alle onderstaande voorwaarden voldoen op basis van de laatst voltooide reguliere sessie en gewone OHLC-candles:
- De hoogste High uit de volledige beschikbare koershistorie (ATH) is ten minste eenmaal bereikt in de laatste 21 voltooide handelsdagen.
- Close > Open (up day).
- Open = Low.
- De bestaande technische gate blijft verplicht: technische score minimaal 3/5, slotkoers boven SMA20 én SMA50.
- De fundamentele PASS-controle blijft verplicht. Simply Wall St is uitsluitend aanvullende informatie en mag een Long-kandidaat niet blokkeren. De EMA8-entryregel blijft behouden: koers boven EMA8 en minder dan 5% erboven. EMA8- en EMA21-afstand worden afzonderlijk getoond als (Close / EMA) - 1.
- Ontbrekende koersgegevens of onbekende voorwaarden leveren geen goedgekeurde Long op. De Short-selectie en Short-regels blijven ongewijzigd.

### Simply Wall St. (SW) — nice-to-know verrijking

SW Financial Health is uitsluitend aanvullende informatie voor Long-kandidaten. De controle is instabiel en is daarom geen harde selectievoorwaarde.

- SW 4/6, 5/6 of 6/6: toon de score als positieve aanvullende context.
- Geverifieerde SW-score lager dan 4/6: toon de score en markeer deze als aandachtspunt; sluit de kandidaat niet uit.
- SW onbekend, ontbrekend, verouderd of niet verifieerbaar: toon ONBEKEND; dit blokkeert de Long-selectie of verdere beoordeling niet.
- SW mag nooit een ontbrekende of afgekeurde fundamentele controle compenseren; de fundamentele PASS blijft verplicht.
- VYUS: hergebruik een eerder vastgelegde, betrouwbare SW-beoordeling; voer niet dagelijks onnodig dezelfde controle opnieuw uit. Als er geen betrouwbare eerdere score is of een relevante aanleiding tot hercontrole bestaat, markeer de score als onbekend totdat deze is geverifieerd.
- Leg score, controledatum en bron vast zodat hergebruik controleerbaar is. Deze registratie is informatief en geen voorwaarde voor publicatie of toelating.
- De handmatig op de openbare Simply Wall St-website geverifieerde scores worden vastgelegd in `data/sw_financial_health.csv` met score 0–6, controledatum en de exacte bron-URL. De software scrapt Simply Wall St niet en gebruikt geen betaalde API. Ontbrekende of ongeldige registraties blijven ONBEKEND; scores van 0–3/6 worden als aandachtspunt getoond en sluiten niet uit.
- SW is alleen aanvullende informatie voor Long. Haal geen SW-scores op voor Short.

### Pivot en actieadvies

Bepaal vóór ieder Long-actieadvies het technische pivot-/weerstandsniveau van de actuele consolidatie. Verwar dit niet met de 52-weeks high of ATH.

Controleer:
- pivotniveau en onderbouwing;
- of de breakout al plaatsvond, met datum, officiële slotkoers en volume;
- of de koers nog binnen de gebruikelijke koopzone ligt: maximaal 5% boven het pivot;
- instap, stop, risico, koersdoel en technische haalbaarheid.

Mogelijke acties:
- KOPEN NU
- KOOP BIJ UITBRAAK BOVEN $X
- KOOP BIJ TERUGVAL NAAR $X
- WACHTEN OP BEVESTIGING
- VERMIJDEN — alleen bij concrete verslechtering of risico.

Voor de Long-watchlist geldt: instapkoers = actuele koers; stop-loss = laatste HA Low waarbij HA Low = HA Open; risk = afstand instap tot stop; minimaal reward/risk 2:1; koersdoel op 2R. Beoordeel eerst R/R en technische haalbaarheid van het koersdoel, daarna Risk %, daarna Entry Score.

## 6. Short-selectie — afzonderlijk en onafhankelijk

Gebruik dezelfde zes tickerbronnen, maar voer de technische Short-selectie onafhankelijk uit.

Technische kenmerken:
- koers onder SMA20 en SMA50;
- SMA20 < SMA50;
- lagere toppen en lagere bodems;
- negatieve relatieve sterkte tegenover QQQ, SPX en/of sector;
- steunbreuk en volumeconfirmatie;
- technische score 3/5 tot en met 5/5.

Geen fundamentele Long-filters en geen SW-score toepassen op Short.

Verplichte risicoanalyse vóór een Short-actieadvies:
- short interest en days-to-cover;
- squeeze-risico en scherpe rally's;
- nieuws, earnings en andere katalysatoren;
- liquiditeit en gap-risico;
- borrow availability en borrow fee uitsluitend indien betrouwbaar beschikbaar.

Noem een aandeel nooit shortbaar zonder geverifieerde beschikbaarheid/locate. Benoem het onbeperkte verliesrisico van shortposities.

Mogelijke acties:
- SHORTEN NU
- SHORTEN BIJ NEERWAARTSE DOORBRAAK ONDER $X
- SHORTEN BIJ HERSTEL NAAR WEERSTAND ROND $X
- WACHTEN
- VERMIJDEN ALS SHORT — alleen bij concrete reden.

Voor de Short-watchlist geldt dezelfde 2R-benadering gespiegeld voor een shortpositie: instap actuele koers; stop op de laatste HA High waarbij HA High = HA Open; risk = afstand instap tot stop; koersdoel op 2R. Beoordeel R/R en technische haalbaarheid, daarna Risk %, daarna Entry Score.

Vergelijk het 2R-doel met de dichtstbijzijnde bevestigde vijf-sessie swingweerstand (Long) of swingsteun (Short), berekend over maximaal 126 voltooide sessies. Rapporteer expliciet of het 2R-doel vóór of voorbij dat niveau ligt; dit is technische context, geen garantie.

De Short-tabel toont een lege SW-kolom, uitsluitend om de kolommen uit te lijnen met de Long-tabel. Haal geen SW-scores op, bereken of beoordeel ze niet voor Short.

## 7. Nieuws en gebeurtenissen

Controleer voor serieuze kandidaten relevante recente informatie, waaronder earnings, outlook/guidance, contracten/orders, M&A, regelgeving, sectorontwikkelingen en analistenwijzigingen. Gebruik betrouwbare bronnen. Scheid bevestigde feiten van speculatie. Geen X als nieuwsbron.

De dagelijkse eerste nieuwscontrole gebruikt Google News RSS over de laatste 7 dagen en bewaart titel, uitgever, publicatiedatum en URL. Een lege RSS-uitkomst betekent uitsluitend dat geen geïndexeerde resultaten zijn gevonden; dit bewijst niet dat er geen nieuws of gebeurtenisrisico is.
- Long: controleer kandidaten die de fundamentele criteria hebben gepasseerd; SW-status is alleen aanvullende context.
- Short: controleer kandidaten met technische score >=4/5 en bevestigde IBKR-beschikbaarheid.
- Voor Short worden short % of float, days-to-cover, shares short, earningsdatum, 5-daags momentum, ATR14% en maximale overnight gap over 20 sessies als ruwe risicogegevens vastgelegd. Ontbrekende gegevens blijven ONBEKEND. Pas geen niet-afgesproken squeeze- of gapdrempels toe.

## 8. Verplichte rapportage en volgorde

Rapporteer compact en conclusiegericht, in deze volgorde:

1. Datum van gegevens en marktconclusie (SPX/QQQ).
2. Brondekking en eventuele beperkingen.
3. Long-conclusie en Long-tabel: toon eerst de HA Long-prioriteitslijst en daarna de overige Long-kandidaten.
4. Short-conclusie en Short-tabel.
5. Overige HA-signalen die aan de afgesproken regels voldoen.
6. Concrete acties, instapniveaus, stops en doelen waar volledig geverifieerd.
7. Wat ontbreekt of nog niet gecontroleerd kon worden.

Iedere ticker in Long- en Short-overzichten bevat minimaal ticker, bron(nen), sector, industry, HA-status en technische score. Long bevat daarnaast SW-score en SW-status. Short toont een lege SW-kolom uitsluitend voor kolomuitlijning; er wordt geen SW-data voor Short opgehaald of beoordeeld. Toon alleen kandidaten die aan de relevante criteria voldoen; maak ontbrekende gegevens zichtbaar.

Gebruik de compacte, afgesproken statusconclusies:
- 🟢 KOOPWAARDIG
- 🟠 MONITOREN / WACHTEN
- 🔴 RISICOVOL / VERMIJDEN

Rood uitsluitend bij concrete verslechtering, risico of reden om te vermijden. Vermeld altijd afzonderlijke aantallen Long- en Short-kandidaten, ook wanneer er geen zijn.

## 9. Publicatiecontrole — geen stilzwijgende overslagen

Een rapport mag alleen **VOLLEDIGE DSR** heten als de verplichte onderdelen daadwerkelijk zijn uitgevoerd.

Controleer vóór publicatie:
- [ ] Zes bronnen verwerkt; bronfouten en dekking gemeld.
- [ ] Bron, sector en industry voor iedere ticker vermeld of expliciet ONBEKEND.
- [ ] Marktbeeld SPX/QQQ gecontroleerd.
- [ ] Long technische selectie uitgevoerd.
- [ ] SW-score/status waar beschikbaar vermeld als aanvullende informatie; ontbrekende SW-data blokkeert geen Long-kandidaat.
- [ ] Long fundamentele criteria gecontroleerd.
- [ ] Pivot, breakout, instap, stop en 2R gecontroleerd voor ieder concreet Long-advies.
- [ ] Short technische selectie en afzonderlijke short-risicoanalyse uitgevoerd.
- [ ] Geen SW-controle voor Short.
- [ ] Gegevensdatum, beperkingen, aantallen en conclusies vermeld.

Het geconsolideerde rapport wordt dagelijks gegenereerd als `data/dsr_report.md`, met componentstatus in `data/dsr_report_status.json` en de aggregate status in `data/dsr_run_status.json`.

Als een onderdeel niet is uitgevoerd, label het rapport **GEDEELTELIJKE DSR** en benoem precies welke controles ontbreken. Presenteer nooit een gedeeltelijke selectie als volledig doorgelichte DSR.

## 10. Wijzigingsbeheer

Deze specificatie is de centrale referentie voor de DSR. Een wijziging in bronuniversum, selectiecriteria, formules, presentatie of frequentie vereist een expliciete afspraak. Bij technische aanpassingen:
1. inspecteer eerst bestaande code, instellingen, afhankelijkheden en geschiedenis;
2. wijzig alleen wat noodzakelijk is;
3. behoud werkende functionaliteit;
4. test met echte uitvoer en controleer de bestaande functionaliteit;
5. rapporteer wat wel en niet is getest.

De DSR blijft primair een dagelijks beleggingsinstrument. Technisch onderhoud krijgt alleen prioriteit wanneer een aantoonbare fout de marktuitkomst of betrouwbaarheid blokkeert.


## 12. DSR-kwaliteitsscores — experimentele eerste versie

De dagelijkse rapportage toont twee afzonderlijke scores. Er wordt bewust geen totaalscore berekend: een hoge datadekking mag een tekort in de kernanalyse niet maskeren, en omgekeerd.

### Kernkwaliteit (0–100)

| Onderdeel | Gewicht |
|---|---:|
| SPX/QQQ-marktcontext | 20 |
| Technische analyse | 25 |
| Bronintegriteit | 15 |
| **Totaal** | **60** |

De behaalde gewogen punten worden omgerekend naar een schaal van 0–100. Marktcontext en technische analyse krijgen hun punten alleen bij volledige, expliciet bevestigde status. Bronintegriteit krijgt punten naar rato van de zes afgesproken bronnen met status CURRENT of MANUAL. Een verwachte lege bron telt als geldig wanneer dit expliciet in de bronconfiguratie is toegestaan.

### Datadekking (0–100)

| Onderdeel | Gewicht |
|---|---:|
| Long fundamentals | 10 |
| Long Simply Wall St | 10 |
| Short borrow | 10 |
| Risico- en nieuwsdata | 10 |
| **Totaal** | **40** |

Per onderdeel is datadekking het aandeel gecontroleerde records: (totaal - UNKNOWN) / totaal. FAIL en EXCLUDED tellen als gecontroleerd, niet als positief resultaat. UNKNOWN telt nooit als gecontroleerd. Onderdelen zonder kandidaten zijn NVT en worden uit de noemer weggelaten.

### Interpretatie

- 90–100: zeer goed bruikbaar
- 75–89: goed bruikbaar, beperkingen vermelden
- 60–74: beperkt bruikbaar
- lager dan 60: onvoldoende basis voor conclusies

De scores zijn een eerste meetversie en worden op basis van opeenvolgende echte DSR-runs geëvalueerd. Ze wijzigen de bestaande FULL/PARTIAL-status, selectiecriteria of kandidaat-specifieke blokkades niet. Een kandidaat met een ongeldige stop, ontbrekende verplichte goedkeuring of niet-geverifieerde short-borrowbeschikbaarheid blijft geblokkeerd, ongeacht de scores.
