import type { fields as en } from '$lib/i18n/en/fields';

export const fields: Record<keyof typeof en, string> = {
  'cfg.control_curve.label': 'Stooklijn',
  'cfg.control_curve.help':
    'De aanvoertemperatuur bij elke buitentemperatuur. Tussen 2 en 6 punten; de aanvoertemperatuur stijgt nooit als het buiten warmer wordt.',
  'cfg.control_outside_filter_s.label': 'Afvlakking buitentemperatuur',
  'cfg.control_outside_filter_s.help':
    'Tijdconstante van het filter op de buitentemperatuur. De pomp meldt hele graden; dit vlakt de sprongen af. Onder 30 minuten wordt afgeraden.',
  'cfg.control_room_signal.label': 'Kamersensor',
  'cfg.control_room_signal.help':
    'De temperatuursensor die de regelaar vertelt hoe warm de kamer is. Laat leeg om alleen op de stooklijn te regelen.',
  'cfg.control_room_profile.label': 'Type sensor',
  'cfg.control_room_profile.help':
    'Periodieke sensoren melden op een vast interval. Sensoren die bij verandering melden doen dat alleen als de waarde beweegt, dus stilte is normaal.',
  'cfg.control_room_profile.opt.periodic': 'Periodiek',
  'cfg.control_room_profile.opt.on_change': 'Bij verandering',
  'cfg.control_room_step_k.label': 'Stapgrootte van de sensor',
  'cfg.control_room_step_k.help':
    'De kleinste verandering die de sensor meldt. Wordt gebruikt om te beoordelen of een vastgehouden waarde nog aannemelijk is.',
  'cfg.control_room_report_interval_s.label': 'Meldinterval',
  'cfg.control_room_report_interval_s.help':
    'Hoe vaak een periodieke sensor meldt. Een waarde die ouder is dan een paar intervallen geldt als verouderd.',
  'cfg.control_room_alive_decay_start_s.label': 'Normale stilte',
  'cfg.control_room_alive_decay_start_s.help':
    'Hoe lang deze sensor normaal stil is als de kamer stabiel is. Tot die tijd telt zijn waarde volledig mee. Daarna verlaagt ovenbird de watertemperatuur steeds minder op deze waarde, en toont de checklist voor de overstap een waarschuwing.',
  'cfg.control_room_alive_decay_end_s.label': 'Stilte die niet normaal is',
  'cfg.control_room_alive_decay_end_s.help':
    'Vanaf deze stilte verlaagt ovenbird de watertemperatuur niet meer op deze waarde en volgt de waarschuwing dat de kamersensor stil is. Het verhogen van de watertemperatuur voor een koude kamer blijft altijd werken.',
  'cfg.control_room_silence_limit_s.label': 'Stiltegrens',
  'cfg.control_room_silence_limit_s.help':
    'Hoe lang een sensor die bij verandering meldt stil mag zijn voordat zijn waarde niet meer wordt vertrouwd.',
  'cfg.control_room_liveness_signals.label': 'Levenssignalen',
  'cfg.control_room_liveness_signals.help':
    'Andere signalen van hetzelfde apparaat (luchtvochtigheid, batterij). Zolang die binnenkomen wordt een stille temperatuur nog vertrouwd.',
  'cfg.control_room_crosscheck_signal.label': 'Controlesensor',
  'cfg.control_room_crosscheck_signal.help':
    'Een tweede temperatuur die ongeveer met de kamersensor moet overeenkomen. Zo niet, dan wordt de ruimtecorrectie gepauzeerd.',
  'cfg.control_room_fallback_enabled.label': 'Terugvallen op de thermostaat van de pomp',
  'cfg.control_room_fallback_enabled.help':
    'Als de kamersensor urenlang geen vertrouwde waarde gaf, gebruik dan de eigen kamerthermostaat van de warmtepomp (de temperatuur van de bediening) voor de ruimtecorrectie, zoals HeishaMoNR doet. Alleen zolang de thermostaat een plausibele waarde meldt die verandert, en nooit om de houtkachel te herkennen of de pomp uit te zetten. De kamersensor neemt het weer over zodra hij meldt.',
  'cfg.control_room_fallback_after_s.label': 'Terugvallen na',
  'cfg.control_room_fallback_after_s.help':
    'Hoe lang de kamersensor stil of onbetrouwbaar moet zijn voordat de thermostaat wordt gebruikt.',
  'cfg.control_room_fallback_min_c.label': 'Laagste plausibele thermostaatwaarde',
  'cfg.control_room_fallback_min_c.help':
    'Een thermostaatwaarde hieronder wordt niet gebruikt. Een zone zonder thermostaat meldt een vaste waarde zoals −128.',
  'cfg.control_room_fallback_max_c.label': 'Hoogste plausibele thermostaatwaarde',
  'cfg.control_room_fallback_max_c.help': 'Een thermostaatwaarde hierboven wordt niet gebruikt.',
  'cfg.control_room_fallback_max_held_s.label': 'Thermostaat mag gelijk blijven',
  'cfg.control_room_fallback_max_held_s.help':
    'Een thermostaatwaarde die langer dan dit niet veranderde wordt niet gebruikt: waarschijnlijk een vaste standaardwaarde, geen meting.',
  'cfg.control_comfort_c.label': 'Comfortdoel',
  'cfg.control_comfort_c.help': 'De kamertemperatuur waar de regelaar naartoe werkt.',
  'cfg.control_weather_compensation.label': 'Weersafhankelijke regeling',
  'cfg.control_weather_compensation.help':
    'Aan: de watertemperatuur volgt de stooklijn, warmer als het buiten kouder is. Uit: één vaste watertemperatuur, ongeacht de buitentemperatuur. Ruimtecorrectie is een aparte schakelaar en werkt in beide gevallen.',
  'cfg.control_fixed_water_c.label': 'Vaste watertemperatuur',
  'cfg.control_fixed_water_c.help':
    'Watertemperatuur zolang de weersafhankelijke regeling uit staat. Ruimtecorrectie kan hem nog iets verhogen of verlagen, en de veiligheidsband tilt hem op als het buiten erg koud is.',
  'cfg.control_feedback_enabled.label': 'Ruimtecorrectie',
  'cfg.control_feedback_enabled.help':
    'Uit: alleen de stooklijn (of de vaste watertemperatuur) wordt gebruikt, zonder proportionele of integrerende correctie vanuit de kamer. Los van de weersafhankelijke regeling.',
  'cfg.control_feedback_kp.label': 'Proportionele versterking',
  'cfg.control_feedback_kp.help':
    'Hoeveel K de aanvoertemperatuur verandert per K kamerafwijking. Hoger reageert sneller maar kan doorschieten.',
  'cfg.control_feedback_ti_s.label': 'Integratietijd',
  'cfg.control_feedback_ti_s.help':
    'Hoe langzaam de correctie opbouwt om een blijvende kamerafwijking weg te werken. 0 schakelt het integrerende deel uit.',
  'cfg.control_feedback_output_limit_k.label': 'Correctiegrens',
  'cfg.control_feedback_output_limit_k.help':
    'Het meeste dat de ruimtecorrectie van de stooklijn mag aftrekken, in K, en ook het meeste dat ze mag optellen zolang er geen grens omhoog is ingesteld.',
  'cfg.control_feedback_upper_limit_k.label': 'Correctiegrens omhoog',
  'cfg.control_feedback_upper_limit_k.help':
    'Het meeste dat de ruimtecorrectie bij de stooklijn mag optellen als de kamer te koud is, in K (tot 15). Leeg gebruikt de correctiegrens. HeishaMoNR verhoogt het water tot ongeveer 15 K als een kamer veel te koud is; boven 5 K is de pro-modus voor pompinstellingen nodig (Instellingen → Pompbescherming) en wordt om bevestiging gevraagd. De pro-modus kan niet uit zolang deze grens boven 5 K staat. De maximale aanvoertemperatuur en de veiligheidsband blijven gelden.',
  'cfg.control_feedback_integral_limit_k.label': 'Integratiegrens',
  'cfg.control_feedback_integral_limit_k.help':
    'Het meeste dat het integrerende deel mag bijdragen, in K. Het kan niet boven de correctiegrens uitkomen.',
  'cfg.control_feedback_go_live_reset_after_s.label': 'Integraal opnieuw na',
  'cfg.control_feedback_go_live_reset_after_s.help':
    'Zolang de setpoint van ovenbird de pomp niet bereikt (Shadow, gepauzeerd, teruggegeven, uit, geweigerd, een blokkade van de commando’s, het dagbudget voor schrijfacties op) staat het integrerende deel stil: de kamer volgt dan een andere regeling of de laatste waarde van de pomp, niet ovenbird. Neemt ovenbird de regeling weer over na Shadow of uit, dan begint de integraal altijd bij 0. Na een pauze of een blokkade omdat iemand anders de setpoint veranderde begint hij alleen bij 0 als die minstens deze duur duurde; een kortere houdt hem. Een weigering, een mislukte controle van een commando of een opgebruikt budget zet hem nooit terug. 0 zet het terugzetten na een lange pauze of blokkade uit, niet dat na Shadow of uit.',
  'cfg.control_feedback_trend_td_s.label': 'Kamertrendtijd',
  'cfg.control_feedback_trend_td_s.help':
    'Laat de ruimtecorrectie reageren op hoe snel de kamer verandert, niet alleen op hoe ver ze afwijkt. Koelt de kamer 0,1 K per uur af en staat dit op 4 uur, dan corrigeert ze alsof de kamer 0,4 K kouder is (binnen de trendgrens), zodat de vloer warmte krijgt voordat de kamer gezakt is. Een stijgende kamer verlaagt het water op dezelfde manier eerder. Alleen de gemeten kamer telt, dus een stap van het schema, het plan, een boost of afwezig zet hem niet in gang. 0 schakelt de trend uit.',
  'cfg.control_feedback_trend_fast_s.label': 'Kamertrend: snel filter',
  'cfg.control_feedback_trend_fast_s.help':
    'Middelingstijd van het snelle kamergemiddelde waaruit de trend komt. Moet korter zijn dan het langzame filter.',
  'cfg.control_feedback_trend_slow_s.label': 'Kamertrend: langzaam filter',
  'cfg.control_feedback_trend_slow_s.help':
    'Middelingstijd van het langzame kamergemiddelde. De trend is het verschil tussen beide gemiddelden gedeeld door het verschil tussen hun tijden.',
  'cfg.control_feedback_trend_limit_k.label': 'Kamertrendgrens',
  'cfg.control_feedback_trend_limit_k.help':
    'Het meeste dat de trend bij de kamerafwijking mag optellen of eraf mag halen, in K kamertemperatuur (tot 1). De ruimtecorrectie vermenigvuldigt hem met de proportionele versterking.',
  'cfg.safety_room_floor_k.label': 'Marge voor te koude kamer',
  'cfg.safety_room_floor_k.help':
    'Geef een waarschuwing als de kamer zoveel K onder het comfortdoel blijft. Leeg schakelt de bewaking uit.',
  'cfg.safety_room_floor_sustain_s.label': 'Duur voor te koude kamer',
  'cfg.safety_room_floor_sustain_s.help':
    'Hoe lang de kamer te koud moet blijven voordat de waarschuwing komt.',
  'cfg.safety_defrost_low_flow.label': 'Geen doorstroming tijdens ontdooien',
  'cfg.safety_defrost_low_flow.help':
    'Sommige warmtepompen zetten tijdens het ontdooien hun waterpomp stil. Bij een pompmodel dat ovenbird uit de servicehandleiding kent, weet ovenbird wanneer dat zo hoort: de WH-MXC12J9E8 ontdooit onder 27 °C retourwater met heet gas en zet dan haar waterpomp stil (ontdooimodus 2). Automatisch legt dat geval alleen vast en geeft anders een alarm; Alleen vastleggen doet dat ook bij een pompmodel dat ovenbird niet kent; Alarm geeft altijd de waarschuwing. Vastleggen betekent bij Status → Alarmen, zonder actief alarm of melding. Hoort de waterpomp volgens het model te draaien, dan is lage doorstroming altijd een alarm.',
  'cfg.safety_defrost_low_flow.opt.auto':
    'Automatisch (alleen vastleggen als het pompmodel dit zo hoort te doen)',
  'cfg.safety_defrost_low_flow.opt.alarm': 'Alarm',
  'cfg.safety_defrost_low_flow.opt.log': 'Alleen vastleggen (Status → Alarmen)',
  'cfg.control_min_setpoint_c.label': 'Minimale aanvoertemperatuur',
  'cfg.control_min_setpoint_c.help':
    'De regelaar vraagt nooit koeler water dan dit. Leeg volgt de voorinstelling van het soort verwarming.',
  'cfg.control_max_supply_c.label': 'Maximale aanvoertemperatuur',
  'cfg.control_max_supply_c.help':
    'De regelaar vraagt nooit heter water dan dit. Hier kan het alleen omlaag; omhoog kan alleen via de omgeving of het opties-bestand.',
  'cfg.control_deadband_k.label': 'Dode band',
  'cfg.control_deadband_k.help':
    'De aanvoertemperatuur verandert pas als de berekende waarde minstens zoveel afwijkt. Groter betekent minder wijzigingen.',
  'cfg.control_dwell_s.label': 'Wachttijd tussen wijzigingen',
  'cfg.control_dwell_s.help':
    'Minimale tijd tussen twee wijzigingen van de aanvoertemperatuur. Beschermt het dagelijkse schrijfbudget; onder 10 minuten wordt afgeraden.',
  'cfg.control_restart_memory_enabled.label': 'Herstart overbruggen met de laatste pompwaarden',
  'cfg.control_restart_memory_enabled.help':
    'Na een herstart van ovenbird tellen de waarden van de warmtepomp op de MQTT-broker als onbevestigd tot HeishaMon ze allemaal opnieuw stuurt, wat tot 5 minuten kan duren. Met dit aan tellen waarden die sinds de laatste beslissing van ovenbird vóór de herstart niet veranderd zijn als bevestigd op hun echte leeftijd, zodat de regelaar meteen kan beslissen en vastleggen. Er gaat niets naar de pomp tot HeishaMon de waarden zelf heeft bevestigd. Uit wacht zoals vroeger op HeishaMon; uitzetten stopt ook een lopende overbrugging.',
  'cfg.control_ramp_enabled.label': 'Zachte start',
  'cfg.control_ramp_enabled.help':
    'Houd de aanvoertemperatuur na een compressorstart onder de stooklijn en geef haar langzaam vrij.',
  'cfg.control_ramp_hold_s.label': 'Aanhoudtijd zachte start',
  'cfg.control_ramp_hold_s.help':
    'Hoe lang de aanvoertemperatuur laag blijft na een compressorstart.',
  'cfg.control_ramp_max_below_curve_k.label': 'Diepte zachte start',
  'cfg.control_ramp_max_below_curve_k.help':
    'Hoever onder de stooklijn de aanvoertemperatuur mag beginnen, in K.',
  'cfg.control_ramp_release_k_per_h.label': 'Vrijgavesnelheid zachte start',
  'cfg.control_ramp_release_k_per_h.help':
    'Hoe snel de aanvoertemperatuur terugklimt naar de stooklijn, in K per uur.',
  'cfg.control_ramp_settle_s.label': 'Wachttijd zachte start',
  'cfg.control_ramp_settle_s.help':
    'Hoe lang na een compressorstart het setpunt ongemoeid blijft, in seconden. Vlak na een start meet de aanvoer nog het koude systeem en springt dan binnen een minuut een paar graden omhoog; een setpunt dat op die koude waarde wordt verlaagd laat de warmtepomp meteen stoppen.',
  'cfg.control_ramp_restart.label': 'Wachten tot de compressor terugschakelt',
  'cfg.control_ramp_restart.help':
    'Als de aanhoudtijd afloopt terwijl de compressor nog hoog toert, begint de aanhoudtijd opnieuw, zoals de zachte start van HeishaMoNR. De aanvoertemperatuur blijft dan net onder de uitlaat tot de compressor tot rust is gekomen.',
  'cfg.control_ramp_relaxed_hz.label': 'Tot rust onder',
  'cfg.control_ramp_relaxed_hz.help':
    'De compressor geldt als tot rust gekomen op of onder deze frequentie (21 Hz voor de meeste units).',
  'cfg.control_ramp_tcap.label': 'T-CAP-warmtepomp',
  'cfg.control_ramp_tcap.help':
    'Een T-CAP-unit met groot vermogen komt bij kou buiten pas bij een hogere frequentie tot rust.',
  'cfg.control_ramp_tcap_hz.label': 'T-CAP tot rust onder',
  'cfg.control_ramp_tcap_hz.help':
    'De rustfrequentie van een T-CAP-unit onder de T-CAP-buitentemperatuur (36 Hz).',
  'cfg.control_ramp_tcap_below_c.label': 'T-CAP onder buitentemperatuur',
  'cfg.control_ramp_tcap_below_c.help':
    'Onder deze buitentemperatuur gebruikt een T-CAP-unit zijn eigen rustfrequentie.',
  'cfg.control_ramp_max_restarts.label': 'Meeste herstarts van de aanhoudtijd',
  'cfg.control_ramp_max_restarts.help':
    'Hoe vaak de aanhoudtijd in één run opnieuw mag beginnen voordat de aanvoertemperatuur toch wordt vrijgegeven.',
  'cfg.control_cycling_enabled.label': 'Pendelbeveiliging',
  'cfg.control_cycling_enabled.help':
    'Houdt de aanvoertemperatuur vroeg in een run hoog genoeg zodat de pomp niet stopt en herstart. Uitzetten geeft een waarschuwing.',
  'cfg.control_cycling_min_run_s.label': 'Venster van de pendelbeveiliging',
  'cfg.control_cycling_min_run_s.help':
    'De minimale looptijd die de beveiliging probeert veilig te stellen.',
  'cfg.control_cycling_floor_stop.label': 'Vasthouden op de laagste frequentie',
  'cfg.control_cycling_floor_stop.help':
    'Op zijn laagste compressorfrequentie kan de pomp niet verder terug, dus het water wordt warmer dan de aanvoertemperatuur, en een graad lager kan de pomp zelf laten stoppen. Staat dit aan, dan wordt zo’n kleine stap omlaag vastgehouden; de aanvoertemperatuur gaat toch omlaag als de berekende waarde minstens de stopafstand lager ligt, of als de kamer boven het kamerdoel zit en nog stijgt (vraagt de kamertrend). Shadow verandert niets en legt alleen vast wat het gedaan zou hebben.',
  'cfg.control_cycling_floor_stop.opt.off': 'Uit',
  'cfg.control_cycling_floor_stop.opt.shadow': 'Shadow (alleen vastleggen)',
  'cfg.control_cycling_floor_stop.opt.on': 'Aan',
  'cfg.control_cycling_floor_stop_k.label': 'Stopafstand op de laagste frequentie',
  'cfg.control_cycling_floor_stop_k.help':
    'Hoe ver de berekende aanvoertemperatuur onder de huidige moet liggen voordat een stap omlaag die de compressor laat stoppen toch doorgaat.',
  'cfg.control_cycling_raise.label': 'Laat verhogen, stapsgewijs verlagen',
  'cfg.control_cycling_raise.help':
    'Hoe de pendelbeveiliging de aanvoertemperatuur verhoogt na een start of een ontdooiing. Klassiek verhoogt zodra het water meer dan 1,5 K boven de aanvoertemperatuur komt, precies waar de pomp zelf zou terugschakelen; de compressor kan dan een half uur snel blijven draaien en stopt als de verhoging in één keer vervalt. Laat verhoogt pas als het water meer dan de late marge boven de aanvoertemperatuur komt, start de beveiliging eenmaal opnieuw als de pomp tijdens een run voor het eerst naar zijn laagste frequentie voor koud weer springt, en verlaagt daarna graad voor graad.',
  'cfg.control_cycling_raise.opt.legacy': 'Klassiek',
  'cfg.control_cycling_raise.opt.late': 'Laat',
  'cfg.control_cycling_late_raise_at_k.label': 'Late marge',
  'cfg.control_cycling_late_raise_at_k.help':
    'Bij laat verhogen: hoe ver het water boven de aanvoertemperatuur mag komen voordat de beveiliging verhoogt. De pomp schakelt terug vanaf ongeveer 1,5 K en stopt vanaf 2 K.',
  'cfg.control_cycling_release_max_s.label': 'Stapsgewijs verlagen, wachten op het water',
  'cfg.control_cycling_release_max_s.help':
    'Bij laat verhogen: hoe lang na de minimale looptijd elke stap van een graad wacht tot het water mee omlaag is gekomen. Daarna gaan de stappen door zonder te wachten, nog steeds graad voor graad. 0 beëindigt de beveiliging met de minimale looptijd.',
  'cfg.control_cycling_floor_mild_hz.label': 'Laagste frequentie, zacht weer',
  'cfg.control_cycling_floor_mild_hz.help':
    'Een compressorfrequentie op of onder deze waarde telt als de laagste van de pomp bij zacht weer.',
  'cfg.control_cycling_floor_cold_hz.label': 'Laagste frequentie, koud weer',
  'cfg.control_cycling_floor_cold_hz.help':
    'Een compressorfrequentie op of onder deze waarde telt als de laagste van de pomp bij koud weer.',
  'cfg.control_cycling_floor_cold_at_c.label': 'Minimum bij koud weer vanaf',
  'cfg.control_cycling_floor_cold_at_c.help':
    'Op of onder deze buitentemperatuur (de eigen meting van de pomp) geldt de laagste frequentie van koud weer.',
  'cfg.control_cycling_floor_mild_at_c.label': 'Minimum bij zacht weer vanaf',
  'cfg.control_cycling_floor_mild_at_c.help':
    'Op of boven deze buitentemperatuur (de eigen meting van de pomp) geldt alleen de laagste frequentie van zacht weer; daartussen blijft de vorige gelden.',
  'cfg.control_pump_duty.label': 'Pompvermogen regelen',
  'cfg.control_pump_duty.help':
    'Laat de regelaar het maximale pompvermogen instellen: hoger tijdens verwarmen, lager in rust. Standaard uit: dit vervangt de eigen instelling van de pomp, dus vul eerst waarden in die bij je installatie passen (vraag je installateur) voordat je het aanzet.',
  'cfg.control_pump_duty_heat.label': 'Vermogen tijdens verwarmen',
  'cfg.control_pump_duty_heat.help': 'Maximaal pompvermogen terwijl de compressor draait (64–254).',
  'cfg.control_pump_duty_idle.label': 'Vermogen in rust',
  'cfg.control_pump_duty_idle.help': 'Maximaal pompvermogen terwijl de compressor uit is (64–254).',
  'cfg.control_pump_duty_idle_delay_s.label': 'Vertraging voor rustvermogen',
  'cfg.control_pump_duty_idle_delay_s.help':
    'Hoe lang na het stoppen van de compressor het rustvermogen wordt ingesteld.',
  'cfg.control_quiet_windows.label': 'Tijdvakken stille modus',
  'cfg.control_quiet_windows.help':
    'Dagelijkse tijdvakken waarin de pomp op het gekozen niveau in stille modus gaat. Een tijdvak dat eindigt voordat het begint loopt over middernacht.',
  'cfg.control_timezone.label': 'Tijdzone',
  'cfg.control_timezone.help':
    'De tijdzone van de stille tijdvakken, bijvoorbeeld Europe/Amsterdam.',
  'cfg.control_emitter.label': 'Soort verwarming',
  'cfg.control_emitter.help':
    'Het soort warmteafgifte. Het bepaalt de voorgestelde stooklijn, veiligheidsband en afstelling waar alle andere instellingen van uitgaan.',
  'cfg.control_emitter.opt.screed_floor': 'Vloerverwarming in dekvloer',
  'cfg.control_emitter.opt.mixed': 'Gemengd (vloer en lagetemperatuurradiatoren)',
  'cfg.control_emitter.opt.radiators': 'Radiatoren',
  'cfg.weather_enabled.label': 'Weersverwachting',
  'cfg.weather_enabled.help':
    'Haal een verwachting van de buitentemperatuur op voor Inzichten → Weer. Ze is ter informatie en verandert niets aan de regeling.',
  'cfg.weather_latitude.label': 'Breedtegraad',
  'cfg.weather_latitude.help': 'Graden noord, afgerond op 0,01°.',
  'cfg.weather_longitude.label': 'Lengtegraad',
  'cfg.weather_longitude.help': 'Graden oost, afgerond op 0,01°.',
  'cfg.weather_location_source.label': 'Bron van de locatie',
  'cfg.weather_location_source.help': 'Waar de locatie voor de verwachting vandaan komt.',
  'cfg.weather_location_source.opt.ha_zone_home': 'Thuiszone van Home Assistant',
  'cfg.weather_location_source.opt.manual': 'Handmatig ingevuld',
  'cfg.weather_location_source.opt.browser': 'Deze browser',
  'cfg.control_house_curve_mode.label': 'Huiscurve',
  'cfg.control_house_curve_mode.help':
    'Een watertemperatuur berekend uit wat ovenbird over je huis heeft geleerd: het warmteverlies, de gratis warmte en de vloer. Uit: niet gebruikt. Advies: berekend en bij elke beslissing getoond, zonder effect. Aan: vervangt de stooklijn zolang er goedgekeurde waarden zijn, nooit verder dan de toegestane afstand van je stooklijn.',
  'cfg.control_house_curve_mode.opt.off': 'Uit',
  'cfg.control_house_curve_mode.opt.advise': 'Advies',
  'cfg.control_house_curve_mode.opt.on': 'Aan',
  'cfg.control_house_curve_h_w_per_k.label': 'Warmteverlies',
  'cfg.control_house_curve_h_w_per_k.help':
    'Warmte die het huis verliest per graad tussen het kamerdoel en buiten. Wordt gezet door een huiscurve-analyse goed te keuren.',
  'cfg.control_house_curve_g_w.label': 'Gratis warmte',
  'cfg.control_house_curve_g_w.help':
    'Warmte die het huis krijgt zonder de verwarming: mensen, apparaten. Wordt gezet door een huiscurve-analyse goed te keuren.',
  'cfg.control_house_curve_sun_w_per_wm2.label': 'Zonwinst',
  'cfg.control_house_curve_sun_w_per_wm2.help':
    'Warmte van de zon per W/m² zonnestraling, als een effectief raamoppervlak. Alleen gebruikt als de zon aan staat.',
  'cfg.control_house_curve_k_w_per_k.label': 'Afgifte van de vloer',
  'cfg.control_house_curve_k_w_per_k.help':
    'Warmte die de vloer afgeeft per graad gemiddeld water boven de kamer. Wordt gezet door een huiscurve-analyse goed te keuren.',
  'cfg.control_house_curve_flow_lpm.label': 'Debiet van de analyse',
  'cfg.control_house_curve_flow_lpm.help':
    'Het waterdebiet van de analyse. Gebruikt tot ovenbird het debiet tijdens een run heeft gemeten; daarna telt het gemeten debiet.',
  'cfg.control_house_curve_flow_min_lpm.label': 'Laagste gebruikte debiet',
  'cfg.control_house_curve_flow_min_lpm.help':
    'Een gemeten debiet hieronder telt als deze waarde bij het berekenen van de afgifte van de vloer.',
  'cfg.control_house_curve_flow_max_lpm.label': 'Hoogste gebruikte debiet',
  'cfg.control_house_curve_flow_max_lpm.help':
    'Een gemeten debiet hierboven telt als deze waarde bij het berekenen van de afgifte van de vloer.',
  'cfg.control_house_curve_c_full_k.label': 'Correctie bij vol vermogen',
  'cfg.control_house_curve_c_full_k.help':
    'Graden die bij het water worden opgeteld als het huis veel warmte vraagt en de pomp rustig doorloopt.',
  'cfg.control_house_curve_c_cycle_k.label': 'Extra correctie bij lage last',
  'cfg.control_house_curve_c_cycle_k.help':
    'Graden die er bovenop komen als het huis weinig warmte vraagt en de pomp aan en uit gaat; ze nemen af naar vol vermogen.',
  'cfg.control_house_curve_q_full_w.label': 'Vol vermogen vanaf',
  'cfg.control_house_curve_q_full_w.help':
    'Warmtevraag vanaf waar de pomp rustig doorloopt en alleen de correctie bij vol vermogen geldt.',
  'cfg.control_house_curve_candidate_id.label': 'Goedgekeurde analyse',
  'cfg.control_house_curve_candidate_id.help':
    'Van welke huiscurve-analyse de waarden komen. Alleen ter informatie.',
  'cfg.control_house_curve_max_deviation_k.label': 'Grootste afstand tot de stooklijn',
  'cfg.control_house_curve_max_deviation_k.help':
    'De huiscurve vraagt nooit meer dan dit boven of onder je stooklijn.',
  'cfg.control_house_curve_integral_limit_k.label': 'Geheugen van de ruimtecorrectie bij aan',
  'cfg.control_house_curve_integral_limit_k.help':
    'Zolang de huiscurve het water bepaalt, blijft het trage deel van de ruimtecorrectie binnen zoveel graden. De huiscurve draagt de rest.',
  'cfg.control_house_curve_target_rate_k_per_h.label': 'Snelheid van doelwijzigingen',
  'cfg.control_house_curve_target_rate_k_per_h.help':
    'Hoe snel een nieuw kamerdoel de huiscurve bereikt, in graden per uur. De ruimtecorrectie reageert meteen; de huiscurve volgt geleidelijk, zoals de vloer.',
  'cfg.control_house_curve_use_sun.label': 'Zon gebruiken',
  'cfg.control_house_curve_use_sun.help':
    'Trek de verwachte zonneschijn af van het warmteverlies. Vergrendeld tot dit is geëvalueerd.',
  'cfg.control_forecast_lead_enabled.label': 'Verwachte buitentemperatuur',
  'cfg.control_forecast_lead_enabled.help':
    'Bereken de buitentemperatuur die de komende uren te verwachten is: de gemeten waarde gemengd met de weersverwachting. Aan legt elke beslissing haar vast met de bron, en de huiscurve (als die aan staat of adviseert) gebruikt haar in plaats van de gemeten waarde. Standaard uit.',
  'cfg.control_forecast_lead_h.label': 'Vooruitkijken',
  'cfg.control_forecast_lead_h.help':
    'Hoeveel uur verwachting wordt gemiddeld, ongeveer de tijd die de vloer nodig heeft om te reageren (1 tot 24 uur, 6 uur).',
  'cfg.control_forecast_lead_weight_now.label': 'Gewicht van de gemeten waarde',
  'cfg.control_forecast_lead_weight_now.help':
    'Aandeel van de gemeten buitentemperatuur in de menging; de rest is het gemiddelde van de verwachting. 0 gebruikt alleen de verwachting, 1 alleen de gemeten waarde (0,3).',
  'cfg.control_forecast_lead_max_disagreement_k.label': 'Grootste afwijking van de verwachting nu',
  'cfg.control_forecast_lead_max_disagreement_k.help':
    'Wijkt de verwachting voor dit uur meer dan dit af van de gemeten buitentemperatuur, dan wordt de gemeten waarde gebruikt (0,5 tot 10 K, 3 K).',
  'cfg.control_forecast_lead_max_age_s.label': 'Oudste bruikbare verwachting',
  'cfg.control_forecast_lead_max_age_s.help':
    'Is de nieuwste verwachting ouder dan dit, dan wordt de gemeten buitentemperatuur gebruikt (1 tot 48 uur, 6 uur).',
  'cfg.control_forecast_lead_bias_window_h.label': 'Correctieperiode van de verwachting',
  'cfg.control_forecast_lead_bias_window_h.help':
    'De verwachting wordt verschoven met haar gemiddelde verschil met je buitenthermometer over zoveel voorbije uren, zodat een sensor die lager of hoger meet dan de verwachting de menging niet scheeftrekt. Er moet minstens de helft van die uren gemeten zijn; 0 zet de correctie uit (0 tot 24 uur, 24 uur).',
  'cfg.control_forecast_lead_max_bias_k.label': 'Grootste correctie van de verwachting',
  'cfg.control_forecast_lead_max_bias_k.help':
    'Verschillen de verwachting en je buitenthermometer gemiddeld meer dan dit, dan is dat geen afwijking van de sensor maar een fout in een van beide: de gemeten waarde wordt gebruikt tot ze weer overeenkomen (0,5 tot 10 K, 3 K).',
  'cfg.control_cycling_stop_delta_k.label': 'Pendelmodel: stopdelta',
  'cfg.control_cycling_stop_delta_k.help':
    'Onderdeel van het model van de eigen stopregel van de pomp.',
  'cfg.control_cycling_margin_k.label': 'Pendelmodel: marge',
  'cfg.control_cycling_margin_k.help':
    'Veiligheidsmarge bovenop het model van de stopregel van de pomp.',
  'cfg.control_rounding_hysteresis_k.label': 'Afrondingshysterese',
  'cfg.control_rounding_hysteresis_k.help':
    'Hysterese bij het afronden van de aanvoertemperatuur op hele graden.',
  'cfg.control_ramp_dwell_s.label': 'Staptijd zachte start',
  'cfg.control_ramp_dwell_s.help': 'Tijd per stap tijdens het vrijgeven van de zachte start.',
  'cfg.control_interval_s.label': 'Beslisinterval',
  'cfg.control_interval_s.help': 'Hoe vaak de regelaar een beslissing neemt.',
  'cfg.control_envelope_curve.label': 'Stooklijn van de veiligheidsband',
  'cfg.control_envelope_curve.help':
    'De stooklijn van de voorinstelling waaraan de veiligheidsband verankerd is. Een stooklijn die je aanpast moet binnen de band eromheen blijven.',
  'cfg.command_pump_duty_min.label': 'Laagst toegestane pompvermogen',
  'cfg.command_pump_duty_min.help': 'Harde ondergrens voor het opgedragen pompvermogen.',
  'cfg.command_pump_duty_max.label': 'Hoogst toegestane pompvermogen',
  'cfg.command_pump_duty_max.help': 'Harde bovengrens voor het opgedragen pompvermogen.',
  'cfg.pump_pro_enabled.label': 'Pro-modus voor pompinstellingen',
  'cfg.pump_pro_enabled.help':
    'Maakt het wijzigen mogelijk van de prioriteit van de stille modus, de krachtige modus, de vakantiemodus en de instellingen van de bijverwarming op de pomp, en de eenmalige acties ontdooien forceren en foutreset. Standaard uit.',
  'cfg.hot_water.label': 'Tapwater',
  'cfg.hot_water.help':
    'Of de app tapwater toont: de pomp die een boiler opwarmt. Automatisch volgt wat de pomp meldt. Verborgen blijft een tapwaterrun zichtbaar, als “Pomp elders bezig”. Het verandert niets aan hoe ovenbird de pomp regelt.',
  'cfg.hot_water.opt.auto': 'Automatisch (zoals de pomp meldt)',
  'cfg.hot_water.opt.on': 'Tonen',
  'cfg.hot_water.opt.off': 'Verbergen',
  'cfg.history_retention_days.label': 'Bewaartijd geschiedenis',
  'cfg.history_retention_days.help': 'Hoeveel dagen geschiedenis worden bewaard.',
  'cfg.admin_password.label': 'Beheerderswachtwoord',
  'cfg.admin_password.help':
    'Het wachtwoord van de beheerderslogin. Alleen zichtbaar of het is ingesteld, nooit het wachtwoord zelf. Gebruik minstens 12 tekens.',
  'cfg.admin_username.label': 'Gebruikersnaam beheerder',
  'cfg.admin_username.help':
    'De gebruikersnaam van de beheerderslogin (HTTP Basic). Het wachtwoord hoort erbij.',
  'cfg.allow_commands.label': 'Opdrachten naar de warmtepomp sturen',
  'cfg.allow_commands.help':
    'Een van de vier voorwaarden om iets naar de warmtepomp te sturen. Zolang dit uit staat, berekent en bewaart ovenbird alleen zijn beslissingen. Het kan nooit vanuit de UI of de API worden aangezet.',
  'cfg.clock_speed.label': 'Snelheid simulatieklok',
  'cfg.clock_speed.help':
    'Hoeveel keer sneller dan echte tijd de gesimuleerde klok loopt. Alleen in gebruik als de simulatie aan staat.',
  'cfg.clock_start.label': 'Start simulatieklok',
  'cfg.clock_start.help':
    'Datum en tijd waarop de gesimuleerde klok begint. Alleen in gebruik als de simulatie aan staat.',
  'cfg.command_brokers.label': 'Brokers voor opdrachten',
  'cfg.command_brokers.help':
    "De MQTT-brokers waarnaar ovenbird commando's mag sturen. Een broker die hier niet staat, krijgt nooit iets. Leeg betekent geen enkele.",
  'cfg.command_daily_budget.label': 'Dagbudget voor schrijfacties',
  'cfg.command_escalation_factor.label': 'Escalatiefactor bij herhalen',
  'cfg.command_escalation_hours.label': 'Escalatieperiode bij herhalen',
  'cfg.command_hold_s.label': 'Pauze na een externe schrijfactie',
  'cfg.command_latch_after.label': 'Vergrendelen na mislukkingen',
  'cfg.command_max_retries.label': 'Maximaal aantal herhalingen',
  'cfg.command_min_spacing_s.label': 'Minimale tijd tussen opdrachten',
  'cfg.command_setpoint_register.label': 'Register voor de aanvoertemperatuur',
  'cfg.command_verify_timeout_s.label': 'Wachttijd voor verificatie',
  'cfg.config_seed.label': 'Startbestand voor de configuratie',
  'cfg.config_seed.help':
    'Een instellingenbestand dat één keer wordt gelezen, bij de allereerste start, voor de eerste versie van de instellingen. Daarna wordt het genegeerd.',
  'cfg.control_cycling_decrease_headroom_k.label': 'Pendelmodel: ruimte bij verlagen',
  'cfg.control_cycling_max_raise_k.label': 'Pendelmodel: grootste verhoging',
  'cfg.control_envelope_above_k.label': 'Veiligheidsband boven de stooklijn',
  'cfg.control_envelope_below_k.label': 'Veiligheidsband onder de stooklijn',
  'cfg.control_feedback_max_integration_step_s.label': 'Langste integratiestap',
  'cfg.control_mode.label': 'Hoogste regelmodus',
  'cfg.control_mode.help':
    'De hoogste regelmodus die deze installatie toestaat: shadow (alleen berekenen) of auto. De UI en de API kunnen eronder schakelen en terug, nooit erboven.',
  'cfg.control_ramp_below_outlet_k.label': 'Startrem: onder aanvoer',
  'cfg.control_room_crosscheck_sustain_s.label': 'Duur van de kruiscontrole',
  'cfg.control_room_crosscheck_tau_s.label': 'Afvlakking van de kruiscontrole',
  'cfg.control_room_crosscheck_threshold_k.label': 'Drempel van de kruiscontrole',
  'cfg.control_room_decay_start_s.label': 'Vertrouwen in kamer neemt af vanaf',
  'cfg.control_state_max_age_s.label': 'Oudste regelaarstatus om te herstellen',
  'cfg.data_dir.label': 'Gegevensmap',
  'cfg.trusted_proxies.label': "Vertrouwde proxy's",
  'cfg.trusted_proxies.help':
    'De adressen van je reverse proxy. Alleen voor verzoeken van deze adressen wordt het clientadres uit X-Forwarded-For gelezen; zonder wordt de header genegeerd. Nodig voor de inlogblokkade en voor auth off achter een proxy.',
  'cfg.auth.label': 'Login',
  'cfg.auth.help':
    'on vraagt om een login (standaard). off zet elke login uit voor een netwerk dat alleen jij gebruikt; wie de pagina kan bereiken kan dan de warmtepomp bedienen. Zet een installatie zonder login nooit open naar internet.',
  'cfg.envelope_rule_installed.label': 'Regel voor veiligheidsband geplaatst',
  'cfg.envelope_rule_installed.help':
    'Of je hebt aangegeven dat de regel voor de veiligheidsband aan de pompkant staat (HeishaMon of Node-RED). Het voedt alleen de go-live-checklist; het installeert niets.',
  'cfg.data_dir.help':
    'De map waarin ovenbird zijn database, historie en journalen bewaart. Maak hier een back-up van.',
  'cfg.ha_entities.label': 'Home Assistant-entiteiten',
  'cfg.ha_token.label': 'Home Assistant-token',
  'cfg.ha_url.label': 'Adres van Home Assistant',
  'cfg.ha_url.help':
    'Waar ovenbird Home Assistant leest: http://<host>:8123 in je netwerk of je https-adres. Stel het in bij het onderdeel Home Assistant.',
  'cfg.ha_token.help':
    'Langlevende toegangstoken om Home Assistant te lezen. Hij wordt bewaard maar nooit meer getoond.',
  'cfg.heishamon_base.label': 'Basis van de HeishaMon-topics',
  'cfg.history_15m_days.label': '15-minutengeschiedenis bewaren',
  'cfg.history_15m_days.help':
    'Hoe lang de kwartiergemiddelden blijven. Ze vullen de grafieken over lange perioden. 0 bewaart ze altijd.',
  'cfg.history_1h_days.label': 'Uurgeschiedenis bewaren',
  'cfg.history_1h_days.help':
    'Hoe lang de uurgemiddelden blijven. Ze zijn klein; 0 bewaart ze altijd.',
  'cfg.history_1m_days.label': '1-minuutgeschiedenis bewaren',
  'cfg.history_1m_days.help':
    'Hoe lang de minuutgemiddelden blijven. Ze zijn het grootste deel van de database.',
  'cfg.history_archive_enabled.label': 'Jaararchief',
  'cfg.history_archive_enabled.help':
    'Bevries elke afgelopen maand in een zip in de datamap, bewaard hoe kort de historie ook blijft. Maanden downloaden of verwijderen onder Geavanceerd → Data.',
  'cfg.history_decision_days.label': 'Beslissingen bewaren',
  'cfg.history_decision_days.help':
    'Hoe lang beslissingen, commando’s, alarmen en verwachtingen blijven.',
  'cfg.history_min_free_mb.label': 'Minimale vrije schijfruimte',
  'cfg.history_queue_size.label': 'Schrijfwachtrij geschiedenis',
  'cfg.history_raw_days.label': 'Ruwe geschiedenis bewaren',
  'cfg.history_raw_days.help':
    'Hoe lang elke ruwe meting blijft, zoals hij binnenkwam. Oudere data blijft als gemiddelden.',
  'cfg.history_snapshot_hours.label': 'Interval voor geschiedenis-snapshot',
  'cfg.http_allowed_origins.label': 'Toegestane web-origins',
  'cfg.http_allowed_origins.help':
    'De webadressen (origins) waarvandaan een browser ovenbird mag gebruiken, bijvoorbeeld het publieke adres achter een reverse proxy. Verzoeken van andere origins worden geweigerd.',
  'cfg.http_host.label': 'Adres van de webserver',
  'cfg.http_host.help':
    'Het netwerkadres waarop de webserver luistert. 0.0.0.0 betekent alle netwerkaansluitingen; 127.0.0.1 alleen deze machine.',
  'cfg.http_port.label': 'Poort van de webserver',
  'cfg.http_port.help': 'De poort waarop de webserver luistert.',
  'cfg.ingress.label': 'Home Assistant-ingress',
  'cfg.ingress.help':
    'Of ovenbird achter de Home Assistant-ingress draait (het app-paneel). Verzoeken via de ingress tellen als beheerder.',
  'cfg.log_level.label': 'Logniveau',
  'cfg.log_level.help':
    'Hoeveel de service in zijn logboek schrijft: DEBUG het meest, ERROR het minst. INFO past bij normaal gebruik.',
  'cfg.mqtt_ca_file.label': 'MQTT CA-certificaat',
  'cfg.mqtt_client_id.label': 'MQTT-client-id',
  'cfg.mqtt_host.label': 'MQTT-broker',
  'cfg.mqtt_inputs.label': 'Extra MQTT-invoer',
  'cfg.mqtt_password.label': 'MQTT-wachtwoord',
  'cfg.mqtt_port.label': 'MQTT-poort',
  'cfg.mqtt_tls.label': 'MQTT via TLS',
  'cfg.mqtt_username.label': 'MQTT-gebruikersnaam',
  'cfg.operate_token.label': 'Bedieningstoken',
  'cfg.operate_token.help':
    'Het token van de vaste bedienrol, voor scripts die modi mogen schakelen en acties mogen sturen. Alleen zichtbaar of het is ingesteld. API-sleutels onder Toegang zijn de betere weg.',
  'cfg.read_token.label': 'Alleen-lezen-token',
  'cfg.read_token.help':
    'Het token van de vaste leesrol, voor scripts die alleen meekijken. Alleen zichtbaar of het is ingesteld. API-sleutels onder Toegang zijn de betere weg.',
  'cfg.safety_defrost_max_s.label': 'Langste ontdooiing',
  'cfg.safety_flow_sustain_s.label': 'Duur van te lage doorstroming',
  'cfg.safety_interval_s.label': 'Interval van de veiligheidscontrole',
  'cfg.safety_min_flow_lpm.label': 'Minimale doorstroming',
  'cfg.safety_outlet_margin_k.label': 'Marge op de aanvoer',
  'cfg.safety_outlet_sustain_s.label': 'Duur van te hete aanvoer',
  'cfg.simulation.label': 'Simulatie',
  'cfg.simulation.help':
    'Draait met een gesimuleerde klok en gesimuleerd weer voor ontwikkeling en tests. Gebruik dit nooit op een echte installatie; alleen een lokale of ontwikkelbroker wordt geaccepteerd.',
  'cfg.ui_dir.label': 'Map van de webinterface',
  'cfg.ui_dir.help':
    'De map met de gebouwde webinterface die de service aanbiedt. Leeg betekent die van de installatie.',
  'cfg.weather_sim_file.label': 'Bestand met gesimuleerd weer',
  'cfg.weather_sim_file.help':
    'Het bestand met gesimuleerd weer dat de simulatie afspeelt. Alleen in gebruik als de simulatie aan staat.',
  'cfg.control_stove_enabled.label': 'Houtkachelmodus',
  'cfg.control_stove_enabled.help':
    'Als een houtkachel de kamer met de sensor verwarmt, schakelt ovenbird de verwarming terug in plaats van het hele huis af te laten koelen door de ruimtecorrectie.',
  'cfg.control_stove_auto.label': 'Kachel automatisch herkennen',
  'cfg.control_stove_auto.help':
    'Start de houtkachelmodus vanzelf als de kamer duidelijk warmer wordt dan de comforttemperatuur. Uit: alleen met de hand (Kachel aan… op Home).',
  'cfg.control_stove_enter_above_k.label': 'Starten boven comfort',
  'cfg.control_stove_enter_above_k.help':
    'De houtkachelmodus start als de kamer zoveel boven de comforttemperatuur komt, in K.',
  'cfg.control_stove_exit_hysteresis_k.label': 'Zoveel lager stoppen',
  'cfg.control_stove_exit_hysteresis_k.help':
    'Hij stopt pas als de kamer zoveel onder de startdrempel zit, in K, zodat hij niet aan en uit springt.',
  'cfg.control_stove_rise_enabled.label': 'Ook starten bij snelle stijging',
  'cfg.control_stove_rise_enabled.help':
    'Start eerder als de kamer snel warmer wordt terwijl hij al boven de comforttemperatuur zit.',
  'cfg.control_stove_rise_k.label': 'Snelle stijging',
  'cfg.control_stove_rise_k.help':
    'Zoveel moet de kamer binnen de periode stijgen om als snelle stijging te tellen, in K.',
  'cfg.control_stove_rise_window_s.label': 'Periode snelle stijging',
  'cfg.control_stove_rise_window_s.help': 'De tijd waarin die stijging moet gebeuren.',
  'cfg.control_stove_backoff_k.label': 'Terugschakelen',
  'cfg.control_stove_backoff_k.help':
    'Zoveel gaat de stooklijn omlaag terwijl de kachel brandt, in K. De pomp blijft draaien, dus de rest van het huis wordt nog verwarmd; een referentieruimte zorgt dat het daar warm blijft.',
  'cfg.control_stove_to_minimum.label': 'Terug tot het minimum',
  'cfg.control_stove_to_minimum.help':
    'Verlaag de aanvoertemperatuur helemaal tot het veiligheidsminimum in plaats van met de vaste stap.',
  'cfg.control_stove_min_active_s.label': 'Kortste periode',
  'cfg.control_stove_min_active_s.help':
    'Na een automatische start blijft de houtkachelmodus minstens zo lang aan.',
  'cfg.control_stove_max_active_s.label': 'Langste periode',
  'cfg.control_stove_max_active_s.help':
    'Na zo lang stopt hij uiterlijk, ook als de kamer nog warm is.',
  'cfg.control_stove_reentry_hold_s.label': 'Wachten na onbetrouwbare kamerwaarde',
  'cfg.control_stove_reentry_hold_s.help':
    'Na een onbetrouwbare kamerwaarde moet de waarde weer zo lang te vertrouwen zijn voordat de kachel herkend kan worden.',
  'cfg.control_stove_reference_signal.label': 'Referentieruimte',
  'cfg.control_stove_reference_signal.help':
    'Optioneel: een sensor in een andere ruimte, zoals de hal. Wordt het daar te koud, dan schakelt ovenbird minder terug.',
  'cfg.control_stove_reference_floor_c.label': 'Referentieruimte minstens',
  'cfg.control_stove_reference_floor_c.help':
    'Onder deze temperatuur in de referentieruimte wordt het terugschakelen kleiner.',
  'cfg.control_stove_reference_band_k.label': 'Referentieband',
  'cfg.control_stove_reference_band_k.help':
    'Over zoveel K onder de ondergrens zakt het terugschakelen naar nul.',
  'cfg.house_basics_enabled.label': 'Schatting van het warmteverlies verzamelen',
  'cfg.house_basics_enabled.help':
    'Laat ovenbird de gegevens voor de schatting van het warmteverlies bij Inzichten → Huis verzamelen. Het verandert niets aan de regeling.',
  'cfg.house_floor_area_m2.label': 'Verwarmd vloeroppervlak',
  'cfg.house_floor_area_m2.help':
    'Het verwarmde vloeroppervlak van het huis in m², een beginpunt voor de schatting van het warmteverlies bij Inzichten → Huis. Laat leeg als je het niet weet.',
  'cfg.house_volume_m3.label': 'Verwarmd volume',
  'cfg.house_volume_m3.help':
    'Het verwarmde volume van het huis in m³, ongeveer het vloeroppervlak maal de plafondhoogte. Een beginpunt voor de schatting van het warmteverlies.',
  'cfg.house_build_period.label': 'Bouwperiode',
  'cfg.house_build_period.help':
    'Wanneer het huis is gebouwd. Oudere huizen verliezen meestal meer warmte; het is een beginpunt voor de schatting van het warmteverlies. Laat het leeg als je het niet zeker weet.',
  'cfg.house_build_period.opt.before_1945': 'Voor 1945',
  'cfg.house_build_period.opt.1945_1974': '1945–1974',
  'cfg.house_build_period.opt.1975_1991': '1975–1991',
  'cfg.house_build_period.opt.1992_2005': '1992–2005',
  'cfg.house_build_period.opt.2006_2014': '2006–2014',
  'cfg.house_build_period.opt.2015_later': '2015 of later',
  'cfg.house_window_area_m2.label': 'Raamoppervlak',
  'cfg.house_window_area_m2.help':
    'Het totale glasoppervlak in m². Zo is ongeveer bekend hoeveel zon er binnen kan komen.',
  'cfg.house_window_orientation.label': 'Hoofdrichting van de ramen',
  'cfg.house_window_orientation.help':
    'De kant waar het meeste glas op uitkijkt. Kies Gemengd als het glas over meer kanten verdeeld is.',
  'cfg.house_window_orientation.opt.north': 'Noord',
  'cfg.house_window_orientation.opt.east': 'Oost',
  'cfg.house_window_orientation.opt.south': 'Zuid',
  'cfg.house_window_orientation.opt.west': 'West',
  'cfg.house_window_orientation.opt.mixed': 'Gemengd',
  'cfg.insight_hdd_base_c.label': 'Basistemperatuur graaddagen',
  'cfg.insight_hdd_base_c.help':
    'Een daggemiddelde buiten onder deze temperatuur telt mee als stookbehoefte in de graaddagen bij Inzichten → Energie (standaard 18 °C). Een wijziging geldt voor de hele geschiedenis.',
  'cfg.insight_hdd_weighted.label': 'Gewogen graaddagen (Nederlands)',
  'cfg.insight_hdd_weighted.help':
    'Weeg de graaddagen van elke dag naar seizoen: 0,8 van april tot en met september, 1,0 in maart en oktober, 1,1 van november tot en met februari.',
  'cfg.house_occupants.label': 'Bewoners',
  'cfg.house_occupants.help':
    'Hoeveel mensen er in het huis wonen. Mensen geven warmte af; dat is een beginpunt voor de schatting van het warmteverlies.',
  'cfg.mqtt_host.help':
    'Hostnaam of IP-adres van de MQTT-broker waarop HeishaMon publiceert, zoals 192.0.2.20 of mosquitto.',
  'cfg.mqtt_port.help': 'De poort van de broker: meestal 1883, of 8883 met TLS.',
  'cfg.mqtt_username.help':
    'Gebruikersnaam voor de broker. Laat leeg als de broker anonieme clients toelaat.',
  'cfg.mqtt_password.help':
    'Wachtwoord voor de broker. Het wordt opgeslagen, maar nooit meer getoond.',
  'cfg.mqtt_tls.help':
    'Versleuteld verbinden (TLS). Het certificaat van de broker wordt gecontroleerd.',
  'cfg.mqtt_ca_file.help':
    'Pad op de ovenbird-server naar een CA-certificaat, voor een broker met een eigen certificaatautoriteit. Leeg gebruikt de vertrouwde certificaten van het systeem.',
  'cfg.mqtt_client_id.help':
    'De naam waarmee ovenbird verbinding maakt. Leeg kiest er zelf een; vul hem in als de broker alleen bekende clients toelaat.',
  'cfg.heishamon_base.help':
    'Het basistopic waaronder HeishaMon publiceert (de MQTT topic base), meestal panasonic_heat_pump.',
  'cfg.mqtt_inputs.help':
    'Extra MQTT-topics die ovenbird als sensor leest, zoals een thermometer die via MQTT publiceert. Ze staan in de sensorlijsten naast de sensoren uit Home Assistant.',
  'cfg.control_outside_signal.label': 'Buitensensor voor de stooklijn',
  'cfg.control_outside_signal.help':
    'Optioneel: een thermometer buiten (een sensor uit Home Assistant of een MQTT-invoer, in °C) voor de stooklijn in plaats van de eigen sensor van de pomp. De veiligheidsband blijft de sensor van de pomp gebruiken. Zonder verse, aannemelijke waarde valt de stooklijn terug op de sensor van de pomp.',
  'cfg.control_outside_max_age_s.label': 'Buitensensor geldt als vers tot',
  'cfg.control_outside_max_age_s.help':
    'Hoe oud de waarde van de gekozen buitensensor mag zijn. Is hij ouder, dan gebruikt de stooklijn de sensor van de pomp tot de gekozen sensor weer meldt.',
  'cfg.control_outside_plausible_min_c.label': 'Buitensensor aannemelijk vanaf',
  'cfg.control_outside_plausible_min_c.help':
    'De laagste buitentemperatuur die de gekozen sensor mag melden. Een koudere waarde geldt als storing: de stooklijn gebruikt de sensor van de pomp tot de gekozen sensor weer een aannemelijke waarde meldt.',
  'cfg.control_outside_plausible_max_c.label': 'Buitensensor aannemelijk tot',
  'cfg.control_outside_plausible_max_c.help':
    'De hoogste buitentemperatuur die de gekozen sensor mag melden. Een warmere waarde geldt als storing: de stooklijn gebruikt de sensor van de pomp tot de gekozen sensor weer een aannemelijke waarde meldt.',
  'cfg.control_outside_max_deviation_k.label': 'Buitensensor mag van de pomp afwijken met',
  'cfg.control_outside_max_deviation_k.help':
    'Hoe ver de gekozen sensor van de eigen buitensensor van de pomp mag liggen. Liggen ze verder uit elkaar, dan klopt een van beide niet en gebruikt de stooklijn de sensor van de pomp tot ze weer overeenkomen.',
  'cfg.grid_import_energy_signals.label': 'Tellers netafname',
  'cfg.grid_import_energy_signals.help':
    'Meterstanden (Wh of kWh) van de energie die het huis van het net afneemt. Kies beide tarieven (1 en 2) als je meter ze heeft; ze worden opgeteld.',
  'cfg.grid_export_energy_signals.label': 'Tellers netlevering',
  'cfg.grid_export_energy_signals.help':
    'Meterstanden (Wh of kWh) van de energie die het huis aan het net teruglevert. Kies beide tarieven als je meter ze heeft.',
  'cfg.grid_import_power_signal.label': 'Afnamevermogen van het net',
  'cfg.grid_import_power_signal.help':
    'Actueel vermogen (W of kW) dat van het net wordt afgenomen. Kies het samen met het leveringsvermogen, of gebruik hieronder één nettovermogen.',
  'cfg.grid_export_power_signal.label': 'Leveringsvermogen aan het net',
  'cfg.grid_export_power_signal.help':
    'Actueel vermogen (W of kW) dat aan het net wordt teruggeleverd. Kies het samen met het afnamevermogen.',
  'cfg.grid_net_power_signal.label': 'Nettovermogen van het net',
  'cfg.grid_net_power_signal.help':
    'Eén vermogen met teken (W of kW) in plaats van het paar afname en levering. Geef hieronder aan welke richting een positieve waarde heeft.',
  'cfg.grid_net_positive.label': 'Positief nettovermogen betekent',
  'cfg.grid_net_positive.help':
    'De meeste meters tellen afname van het net als positief. Kies Levering als die van jou andersom werkt.',
  'cfg.grid_net_positive.opt.import': 'Afname (van het net)',
  'cfg.grid_net_positive.opt.export': 'Levering (aan het net)',
  'cfg.pv_power_signal.label': 'Zonnevermogen',
  'cfg.pv_power_signal.help': 'Actueel vermogen (W of kW) van de zonnepanelen.',
  'cfg.pv_energy_signal.label': 'Zonne-energieteller',
  'cfg.pv_energy_signal.help': 'Teller (Wh of kWh) van de energie die de zonnepanelen opwekten.',
  'cfg.control_stove_power_off.label': 'Pomp uitzetten tijdens een houtkachelperiode',
  'cfg.control_stove_power_off.help':
    'Zolang de kachel de kamer tot de uitschakelwaarde of hoger verwarmt, zet ovenbird de pomp uit en onder de inschakelwaarde weer aan. Standaard uit. De pomp houdt zelf vorstbeveiliging zolang ze stroom heeft.',
  'cfg.control_stove_power_mode.label': 'Drempels zijn',
  'cfg.control_stove_power_mode.help':
    'Absoluut: vaste kamertemperaturen. Relatief: een marge boven het geldende kamerdoel (comfort plus boost of afwezig), zodat de drempels meebewegen.',
  'cfg.control_stove_power_mode.opt.absolute': 'Absoluut (°C)',
  'cfg.control_stove_power_mode.opt.relative': 'Relatief aan het kamerdoel (K)',
  'cfg.control_stove_power_off_c.label': 'Uitzetten vanaf',
  'cfg.control_stove_power_off_c.help':
    'De pomp gaat uit zolang de kamer warmer is dan deze temperatuur.',
  'cfg.control_stove_power_on_c.label': 'Weer aanzetten onder',
  'cfg.control_stove_power_on_c.help':
    'De pomp gaat weer aan als de kamer kouder is dan deze temperatuur. Houd haar onder de uitschakelwaarde.',
  'cfg.control_stove_power_off_k.label': 'Uitzetten boven het doel met',
  'cfg.control_stove_power_off_k.help':
    'De pomp gaat uit als de kamer zoveel K boven het geldende kamerdoel zit.',
  'cfg.control_stove_power_on_k.label': 'Weer aanzetten boven het doel met',
  'cfg.control_stove_power_on_k.help':
    'De pomp gaat weer aan als de kamer minder dan zoveel K boven het kamerdoel zit. Houd haar onder de uitschakelmarge.',
  'cfg.control_stove_power_min_off_s.label': 'Kortste tijd uit',
  'cfg.control_stove_power_min_off_s.help':
    'Eenmaal uitgezet blijft de pomp minstens zo lang uit. Geldt ook voor de zomerschakelaar.',
  'cfg.control_stove_power_min_on_s.label': 'Kortste tijd aan',
  'cfg.control_stove_power_min_on_s.help':
    'Eenmaal aangezet blijft de pomp minstens zo lang aan voordat ovenbird haar weer mag uitzetten. Geldt ook voor de zomerschakelaar.',
  'cfg.control_summer_power_off.label': 'Pomp uitzetten in de zomer',
  'cfg.control_summer_power_off.help':
    'Zolang de zomerschakelaar aan staat zet ovenbird de pomp uit en weer aan als hij eindigt. Gebruikt de kortste tijden van het houtkachelblok. De pomp houdt zelf vorstbeveiliging zolang ze stroom heeft.',
  'cfg.command_daily_budget.help':
    'Het maximale aantal opdrachten dat ovenbird per dag (UTC) naar de pomp mag sturen. Is het budget op, dan geeft ovenbird een alarm en stuurt het niets meer tot de volgende dag.',
  'cfg.command_escalation_factor.help':
    'De tweede wachttijd binnen het venster duurt zoveel keer de normale wachttijd. Bij herhaald gedoe wacht ovenbird dus langer.',
  'cfg.command_escalation_hours.help':
    'Het tijdvenster in uren waarin herhaalde wachttijden samen tellen en langer worden.',
  'cfg.command_hold_s.help':
    'Hoe lang ovenbird stil blijft, in seconden, nadat een opdracht niet bevestigd werd of iemand anders de pompinstelling wijzigde.',
  'cfg.command_latch_after.help':
    'Na zoveel incidenten binnen het venster blijft de wachttijd aan staan tot een beheerder hem opheft.',
  'cfg.command_max_retries.help':
    'Hoe vaak een opdracht opnieuw wordt gestuurd als de pomp hem niet bevestigt, voordat hij als mislukt telt en een wachttijd begint.',
  'cfg.command_min_spacing_s.help':
    'De kortste tijd, in seconden, tussen twee opdrachten aan de pomp. Zo wordt de pomp niet overspoeld.',
  'cfg.command_setpoint_register.help':
    'Het HeishaMon-commando waarmee ovenbird de watertemperatuur instelt. Wijzig dit alleen als je pomp een ander register nodig heeft.',
  'cfg.command_verify_timeout_s.help':
    'Hoe lang ovenbird, in seconden, wacht tot de pomp een opdracht terugmeldt voordat hij het opnieuw probeert.',
  'cfg.control_cycling_decrease_headroom_k.help':
    'Extra afstand in K tot de stopgrens die een verlaging moet aanhouden, zodat kleine schommelingen in de aanvoer het doel niet heen en weer laten springen.',
  'cfg.control_envelope_above_k.help':
    'Hoeveel K het doel voor het water boven de stooklijn mag liggen voordat de veiligheidsband het tegenhoudt.',
  'cfg.control_envelope_below_k.help':
    'Hoeveel K het doel voor het water onder de stooklijn mag liggen voordat de veiligheidsband het tegenhoudt.',
  'cfg.control_feedback_max_integration_step_s.help':
    'De langste tijdstap in seconden die de kamercorrectie in één keer optelt, zodat een gat in de metingen geen sprong veroorzaakt.',
  'cfg.control_ramp_below_outlet_k.help':
    'Hoeveel K onder de actuele aanvoertemperatuur de startrem het doel houdt, zodat de compressor dicht bij zijn laagste toerental blijft.',
  'cfg.control_room_crosscheck_sustain_s.help':
    'Hoe lang, in seconden, de twee kamersignalen het oneens moeten zijn voordat de kamerwaarde onwaarschijnlijk heet en de kamercorrectie stopt.',
  'cfg.control_room_crosscheck_tau_s.help':
    'Afvlaktijd in seconden van het verschil dat ovenbird leert tussen de kamersensor en de eigen kamerwaarde van de pomp.',
  'cfg.control_room_crosscheck_threshold_k.help':
    'Hoeveel K de kamersensor en de kamerwaarde van de pomp na het geleerde verschil mogen afwijken voordat het als verschil telt.',
  'cfg.control_room_decay_start_s.help':
    'Tijd in seconden dat een kamerwaarde ongewijzigd mag blijven voordat de invloed op afkoelbeslissingen begint af te nemen.',
  'cfg.control_state_max_age_s.help':
    'Een bewaarde regelaarstoestand die ouder is dan dit aantal seconden wordt na een herstart niet teruggezet; de regelaar begint opnieuw.',
  'cfg.ha_entities.help':
    "Extra Home Assistant-entiteiten om te lezen, naast die uit je instellingen. In te stellen in de omgeving, als lijst met komma's.",
  'cfg.history_min_free_mb.help':
    'Het opslaan van geschiedenis pauzeert zolang de dataschijf minder dan dit aantal MB vrij heeft, zodat de schijf nooit vol raakt.',
  'cfg.history_queue_size.help':
    'Hoeveel metingen wachten om in de geschiedenis te worden geschreven. Is de rij vol, dan vallen de oudste metingen weg; alarmen en beslissingen nooit.',
  'cfg.history_snapshot_hours.help':
    'Hoe vaak, in uren, ovenbird een consistente kopie van de geschiedenisdatabase maakt voor back-ups. Leeg betekent geen kopie.',
  'cfg.safety_defrost_max_s.help':
    'Een ontdooiing die langer duurt dan dit aantal seconden geeft een waarschuwing.',
  'cfg.safety_flow_sustain_s.help':
    'Hoe lang, in seconden, de doorstroming onder het minimum moet blijven terwijl de compressor draait voordat een kritiek alarm komt.',
  'cfg.safety_interval_s.help':
    'Hoe vaak, in seconden, de veiligheidsbewaking de pomp controleert.',
  'cfg.safety_min_flow_lpm.help':
    'De laagste waterdoorstroming in liter per minuut die nog goed is terwijl de compressor draait. Langer lager geeft een kritiek alarm.',
  'cfg.safety_outlet_margin_k.help':
    'Hoeveel K de aanvoertemperatuur boven de hoogst toegestane aanvoer mag komen voordat het alarm voor te hete aanvoer gaat tellen.',
  'cfg.safety_outlet_sustain_s.help':
    'Hoe lang, in seconden, de aanvoer te heet moet blijven voordat een kritiek alarm komt.',
};
