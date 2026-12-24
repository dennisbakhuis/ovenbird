import type { housecurve as en } from '$lib/i18n/en/housecurve';

export const housecurve: Record<keyof typeof en, string> = {
  hcTitle: 'Huiscurve',
  hcLead:
    'Wat de huiscurve over dit huis heeft geleerd en welke watertemperatuur ze vraagt, onderdeel voor onderdeel. Ze stelt voor; jij beslist in Instellingen → Verwarming.',
  hcLoading: 'De huiscurve wordt geladen.',
  hcMissing: 'Deze ovenbird-service is te oud voor de huiscurve.',
  hcErrorTitle: 'De huiscurve kon niet worden geladen',
  hcErrorText: 'ovenbird kon de service niet bereiken. Elke minuut volgt een nieuwe poging.',
  hcSettingsLink: 'Stand en goedkeuring in Instellingen',
  hcSeeInsights: 'Bekijk de onderdelen in Inzichten',
  hcFactLink: 'Pagina Huiscurve',

  hcMode_off: 'Uit',
  hcMode_advise: 'Alleen adviseren',
  hcMode_on: 'Aan',
  hcModeHint_off: 'De huiscurve wordt niet gebruikt. De stookcurve beslist, zoals eerder.',
  hcModeHint_advise:
    'De huiscurve wordt berekend en bij elke beslissing getoond, maar de stookcurve beslist nog.',
  hcModeHint_on:
    'De goedgekeurde huiscurve bepaalt de watertemperatuur, binnen de grenzen hieronder en de veiligheidsgrenzen.',
  hcStatus_collecting: 'gegevens verzamelen',
  hcStatus_candidate: 'kandidaat wacht',
  hcStatus_approved: 'goedgekeurd',
  hcStatus_fallback: 'terugvaloptie in gebruik',

  hcWhyNot_no_params: 'Nog geen goedgekeurde huiscurve.',
  hcWhyNot_params_out_of_range:
    'De geleerde waarden vallen buiten het bereik dat de regelaar accepteert.',
  hcWhyNot_no_target: 'De kamerwens is onbekend, dus de stookcurve wordt gebruikt.',
  hcWhyNotTitle: 'Waarom er niets wordt aangeboden of gebruikt',
  hcWhyNotNone: 'Niets houdt de huiscurve tegen.',

  hcCardTitle: 'Huiscurve',
  hcCardWhat:
    'Leert hoeveel warmte je huis bij elke buitentemperatuur verliest en welke watertemperatuur daarvoor nodig is, en kijkt met de weersvoorspelling vooruit. Ze stelt alleen voor: er verandert niets totdat je goedkeurt.',
  hcCardWhy:
    'De kamercorrectie reageert pas als de kamer is afgedwaald. De huiscurve rekent de watertemperatuur uit het weer, het warmteverlies van het huis en hoe de vloer de warmte afgeeft. Ze leert van elke dag, ook van dagen in Shadow. Jij keurt een nieuwe kandidaat goed; terugdraaien kan altijd.',
  hcModeLabel: 'Stand van de huiscurve',
  hcActiveTitle: 'In gebruik:',
  hcNoActive: 'Er is nog geen huiscurve goedgekeurd.',
  hcCandidateTitle: 'Kandidaat:',
  hcCredible: 'klaar om goed te keuren',
  hcNotCredible: 'nog niet klaar',
  hcNoCandidate: 'Nog geen kandidaat. De berekening loopt elke nacht.',
  hcLossPerDegree: 'Je huis verliest {h} W per graad verschil.',
  hcCandidateDays:
    'Geleerd uit {days} dagen met {span} K spreiding in buitentemperatuur. Onzekerheid bij −10 °C: ±{band} K water.',
  hcShiftAt: 'Bij {outside} °C buiten: {from} → {to} °C water',
  hcBacktest:
    'Over de laatste {days} dagen zat ze gemiddeld {mean} K ernaast (ergst {worst} K) ten opzichte van de watertemperatuur waarmee de kamer op temperatuur bleef.',
  hcApprove: 'Goedkeuren',
  hcRollback: 'Terugdraaien',
  hcRefit: 'Nu opnieuw berekenen',
  hcAdminOnly: 'Alleen een beheerder kan goedkeuren, terugdraaien of opnieuw berekenen.',
  hcApproveTitle: 'Deze kandidaat goedkeuren?',
  hcApproveText:
    'De huiscurve gebruikt de waarden van de kandidaat (je huis verliest {h} W per graad, geleerd uit {days} dagen). Dit wordt opgeslagen als elke instelling en kan worden teruggedraaid.',
  hcApproveNotOn: 'De stand is {mode}: goedkeuren zet de huiscurve niet aan.',
  hcRollbackTitle: 'Terug naar de vorige waarden?',
  hcRollbackText: 'De huiscurve gaat terug naar de vorige goedgekeurde waarden ({h} W per graad).',
  hcApproved: 'Kandidaat goedgekeurd.',
  hcRolledBack: 'Teruggedraaid naar de vorige waarden.',
  hcConflict: 'De kandidaat is intussen veranderd. Laad opnieuw en kijk nog eens.',
  hcConfigChanged:
    'Op hetzelfde moment werd een andere instelling opgeslagen, dus er is niets goedgekeurd. Probeer het opnieuw.',
  hcApproveNextTick: 'De stand is aan: de nieuwe waarden gelden vanaf de volgende regelstap.',
  hcShiftAgainstConfigured: 'Er is nog geen huiscurve goedgekeurd; vergeleken met je stooklijn:',
  hcEdited: 'met de hand aangepast',
  hcEditedWhy:
    'De waarden zijn na het goedkeuren met de hand veranderd, dus de onzekerheid van de goedgekeurde kandidaat geldt niet meer.',
  hcRefitStarted: 'Een nieuwe berekening is aangevraagd.',
  hcLeadMore: 'Vooruitkijken met de voorspelling',
  hcLimits: 'Grenzen',

  hcNow: 'nu',
  hcToday: 'vandaag',
  hcMeasuredEdge: 'rand van de gegevens',
  hcXOutside: 'Buitentemperatuur (°C)',
  hcXHeat: 'Geleverde warmte (W)',
  hcYLoss: 'Warmteverlies van het huis (W)',
  hcYWater: 'Watertemperatuur (°C)',
  hcYWaterAboveRoom: 'Water boven kamer (K)',

  hcLossTitle: 'Warmteverlies over de buitentemperatuur',
  hcLossLead: 'De lijn die de huiscurve gebruikt en de dagen waaruit ze is geleerd.',
  hcLossWhy:
    'Elk punt is één dag: de gemiddelde warmte van de warmtepomp tegen de gemiddelde buitentemperatuur. De lijn is H × (kamer − buiten) − G, met een band voor de onzekerheid. Shadow-dagen tellen mee: ze beschrijven het huis, niet de regelaar. Dagen met de houtkachel, afwezigheid of een grote andere warmtevraag zijn weggelaten en grijs.',
  hcLossLine: 'Warmteverlies (lijn)',
  hcLossBand: 'Onzekerheid',
  hcLossNote:
    'Deze waarden verschillen van Huis: de huiscurve houdt rekening met de zon, wat G verlaagt en H eerlijker maakt.',
  hcLossNoteLink: 'Huisgegevens',
  hcMarkOvenbird: 'ovenbird-dag',
  hcMarkShadow: 'Shadow-dag',
  hcMarkOther: 'andere regelaar',
  hcMarkExcluded: 'weggelaten',
  hcLossPoint: '{date}: {outside} °C buiten, {watts} W ({source})',
  hcLossPointExcluded: '{date}: {watts} W, weggelaten ({reason})',
  hcSource_shadow: 'Shadow',
  hcSource_ovenbird: 'ovenbird',
  hcSource_other: 'andere regelaar',
  hcExcluded_stove: 'houtkachel',
  hcExcluded_away: 'afwezig',
  hcExcluded_no_heating: 'bijna niet gestookt',

  hcFloorTitle: 'Vloer: water boven de kamer voor een vermogen',
  hcFloorLead: 'Hoeveel warmer dan de kamer het water moet zijn, in twee delen.',
  hcFloorWhy:
    'Vast deel: de warmte gedeeld door de vloerwaarde K_s. Aan/uit-deel: bij lage belasting slaat de pomp aan en uit, waardoor de gemiddelde warmte lager is dan de watertemperatuur doet vermoeden; de correctie loopt uit naar de warmte bij volle belasting.',
  hcFloorTotal: 'Water boven kamer (totaal)',
  hcFloorSteady: 'Vast deel (warmte ÷ K_s)',
  hcFloorCycling: 'Extra door aan/uit',
  hcFloorKs: 'Vloerwaarde K_s',
  hcFloorCFull: 'Correctie bij volle belasting',
  hcFloorCCycle: 'Extra door aan/uit bij lage belasting',
  hcFloorQFull: 'Warmte bij volle belasting',

  hcWaterTitle: 'Benodigd water over de buitentemperatuur',
  hcWaterLead: 'Voor een kamerwens van {target} °C.',
  hcWaterWhy:
    'De ingestelde curve is wat jij hebt gekozen. De actieve curve is de huiscurve met de goedgekeurde waarden; de kandidaat is het voorstel met zijn onzekerheidsband. Waar de lijn gestippeld is, heeft de huiscurve geen zo koude of warme dagen gezien, dus is het een extrapolatie.',
  hcWaterNote:
    'De huiscurve leerde van dagen tussen {low} en {high} °C buiten; gestippeld is geëxtrapoleerd.',
  hcCurveConfigured: 'Ingestelde curve',
  hcCurveActive: 'Huiscurve in gebruik',
  hcCurveCandidate: 'Kandidaat',
  hcCurveBand: 'Onzekerheid kandidaat',

  hcFcTitle: 'Komende 48 uur',
  hcFcLead: 'Verwachte buitentemperatuur, zon en de watertemperatuur die de huiscurve zou vragen.',
  hcFcWhy:
    'De regelaar kijkt vooruit: hij mengt de voorspelling (gecorrigeerd voor het verschil met jouw sensor) met de gemeten buitentemperatuur, omdat de vloer langzaam reageert. Het onderste paneel is de verwachte watertemperatuur per uur; de lijn over de afgelopen uren is wat echt is verstuurd.',
  hcFcNext: 'Verwachte instelling dit uur: {c} °C.',
  hcFcEmpty: 'Geen voorspelling beschikbaar, dus er is geen vooruitblik.',
  hcFcOutside: 'Buiten',
  hcFcSun: 'Zon',
  hcFcCorrection: 'Correctie',
  hcFcWater: 'Water-instelling',
  hcFcForecast: 'Voorspelling',
  hcFcMeasured: 'Gemeten',
  hcFcEffective: 'Gebruikt door de curve',
  hcFcCurveVsConfigured: 'Huiscurve min ingesteld',
  hcFcExpected: 'Verwachte instelling',
  hcFcActual: 'Verstuurd',

  hcNowTitle: 'De instelling nu, onderdeel voor onderdeel',
  hcNowLead: 'Dezelfde onderdelen als in het beslissingsrecord.',
  hcNowWhy:
    'Van boven naar beneden: wat je wilt, de buitentemperatuur die de regelaar verwacht, de warmte die het huis dan verliest, het water dat die warmte nodig heeft, de extra voor aan/uit-lopen, het resultaat van de huiscurve, een grens die haar tegenhield, de kamercorrectie en de instelling die is verstuurd.',
  hcNowSentence:
    'Je huis verliest {h} W per graad. Bij {outside} °C buiten en {target} °C gewenst is dat {q} W, en vraagt de huiscurve {water} °C water.',
  hcNowAdvise:
    'Alleen adviseren: de huiscurve zou {c} °C vragen; de stookcurve beslist en de instelling is {actual} °C.',
  hcNowTarget: 'Kamerwens',
  hcNowOutside: 'Verwachte buitentemperatuur',
  hcNowOutsideText: 'gemeten {measured} °C; bron: {source}; afwijking voorspelling {bias} K',
  hcNowLoss: 'Benodigde warmte',
  hcNowLossText: 'Warmteverlies bij die temperatuur, min wat de zon geeft.',
  hcNowFloor: 'Vloer',
  hcNowFloorText: 'Water boven de kamer voor die warmte.',
  hcNowCycling: 'Extra door aan/uit',
  hcNowCyclingText:
    'De correctie voor aan/uit-lopen: een vast deel, plus meer water bij lage belasting als de pomp aan en uit slaat.',
  hcNowHouseCurve: 'Huiscurve',
  hcNowHouseCurveText: 'De stookcurve geeft {configured} °C.',
  hcNowClamp: 'Grens',
  hcNowNoClamp: 'geen',
  hcNowRoomPi: 'Kamercorrectie',
  hcNowRoomPiText: 'Wat de kamerterugkoppeling erbij doet of eraf haalt.',
  hcNowSetpoint: 'Instelling',
  hcNowSetpointText: 'Wat ovenbird aan de pomp vraagt (huiscurve: {mode}).',
  hcClamp_safety_high: 'veiligheidsmaximum',
  hcClamp_safety_low: 'veiligheidsminimum',
  hcOutsideSource_forecast: 'mix met voorspelling',
  hcOutsideSource_measured: 'gemeten',

  houseCurveFallback_no_params: 'er is nog geen goedgekeurde huiscurve',
  houseCurveFallback_no_target: 'de kamerwens is onbekend',
  fact_house_curve:
    'De huiscurve zet het water op {water} °C: wens {target} °C, verwachte buitentemperatuur {outside} °C ({source}), zon {sun} W/m², benodigde warmte {loss} W.',
  fact_house_curve_advise:
    'De huiscurve zou {water} °C vragen (wens {target} °C, verwachte buitentemperatuur {outside} °C, benodigde warmte {loss} W); de stookcurve beslist.',
  fact_house_curve_fallback: 'De huiscurve wordt niet gebruikt: {reason}.',
  fact_house_curve_clamped_low:
    'De huiscurve vroeg {asked} °C; die wordt op {water} °C gehouden, {limit} K onder de stooklijn ({configured} °C), het grootste toegestane verschil.',
  fact_house_curve_clamped_high:
    'De huiscurve vroeg {asked} °C; die wordt op {water} °C gehouden, {limit} K boven de stooklijn ({configured} °C), het grootste toegestane verschil.',
  fact_integral_reset:
    'Toen ovenbird het overnam, begon de kamercorrectie opnieuw bij 0 K (het was {was} K).',
  fact_control_gap: 'ovenbird regelt niet: {gap}.',
  controlGap_shadow: 'Shadow, een andere regelaar schrijft naar de pomp',
  controlGap_off: 'regelen staat uit',
  controlGap_paused: 'gepauzeerd',
  controlGap_refused: 'een veiligheidscontrole weigerde het regelen',
  hcSourceBadge_prior: 'beginwaarde uit de analyse',
  hcSourceBadge_fit_other_controller: 'geleerd terwijl een andere regelaar regelde',
  hcSourceBadge_fit_ovenbird: 'geleerd uit het eigen regelen van ovenbird',
  hcSourcesNone: 'Geen informatie over de herkomst.',
  hcParam_h: 'warmteverlies',
  hcParam_g: 'gratis warmte',
  hcParam_sun: 'zoneffect',
  hcParam_k: 'afgiftesysteem',
  hcParam_c_full: 'correctie bij volle belasting',
  hcParam_c_cycle: 'extra door aan/uit',
  hcParam_q_full: 'warmte bij volle belasting',
  hcFloorK: 'Afgiftewaarde K',
  controlGap_hold: 'een hold is actief',
  controlGap_budget: 'het commandobudget is op',
  controlGap_no_adapter: 'geen verbinding met de pomp',
  hcWhyNot_collecting: 'Nog aan het verzamelen: er is nog te weinig om te passen.',
  hcWhyNot_few_days: 'Nog te weinig bruikbare dagen (er zijn er 20 nodig).',
  hcWhyNot_narrow_span:
    'De dagen tot nu toe waren allemaal ongeveer even koud (een spreiding van 6 K is nodig).',
  hcWhyNot_emitter_not_credible:
    'De vloerwaarde is nog niet geloofwaardig (ongeveer 100 stookuren op 7 dagen zijn nodig).',
  hcWhyNot_emitter_no_flow:
    'Er is geen pompdebiet vastgelegd, dus de vloerwaarde is nog niet bruikbaar.',
  hcWhyNot_few_calibration_days:
    'Te weinig dagen om de correctie voor aan/uit-lopen te ijken (er zijn er 14 nodig).',
  hcWhyNot_no_approved_parameters:
    'De stand is aan, maar er is nog geen huiscurve goedgekeurd, dus de stookcurve wordt gebruikt.',
  hcWhyNot_invalid_params:
    'De goedgekeurde waarden zijn onvolledig of vallen buiten het bereik, dus de stookcurve wordt gebruikt.',
  hcWhyNot_fixed_water: 'Weersafhankelijk regelen staat uit, dus de huiscurve wordt niet gebruikt.',
  hcWhyNot_no_outside: 'De buitentemperatuur is onbekend, dus de stookcurve wordt gebruikt.',
  hcWhyNot_learner_not_run: 'Het leren is nog niet gestart; de eerste berekening volgt zo.',
  hcWhyNot_learner_failed:
    'De laatste berekening is mislukt ({error}); die draait vannacht opnieuw, of druk op Nu opnieuw berekenen.',
  hcWhyNot_candidate_params_invalid:
    'De kandidaat heeft waarden die de regeling niet zou accepteren, dus de curve wordt niet getekend.',
  hcWhyNot_learner_timeout:
    'De laatste berekening duurde te lang en is gestopt; vannacht volgt een nieuwe.',
  hcWhyNot_heat_loss_no_room_signal:
    'Er is geen kamersensor ingesteld, dus het warmteverlies kan niet worden geleerd.',
  hcWhyNot_heat_loss_too_few_days: 'Nog te weinig dagen voor het warmteverlies.',
  hcWhyNot_heat_loss_span_too_small:
    'De buitentemperatuur varieerde nog te weinig om het warmteverlies te leren.',
  hcWhyNot_heat_loss_too_uncertain: 'Het warmteverlies is nog te onzeker.',
  hcWhyNot_heat_loss_slope_not_positive:
    'De berekening van het warmteverlies lijkt nog niet op een huis.',
  hcWhyNot_heat_loss_slope_implausible:
    'De berekening van het warmteverlies geeft een onwaarschijnlijke waarde.',
  hcWhyNot_emitter_no_room_signal:
    'Er is geen kamersensor ingesteld, dus de vloerwaarde kan niet worden geleerd.',
  hcWhyNot_emitter_too_few_hours: 'Nog te weinig stookuren voor de vloerwaarde.',
  hcWhyNot_emitter_too_uncertain: 'De vloerwaarde is nog te onzeker.',
  hcWhyNot_emitter_slope_not_positive: 'De berekening van de vloer lijkt nog niet op een vloer.',
  hcWhyNot_emitter_slope_implausible:
    'De berekening van de vloer geeft een onwaarschijnlijke waarde.',
  hcExcluded_hot_water: 'warm tapwater overheerst',
  hcExcluded_no_data: 'gat in de gegevens',
  hcExcluded_low_coverage: 'te weinig metingen',
  hcExcluded_today: 'vandaag, nog niet voorbij',
  hcClamp_deviation_low: 'het grootste verschil onder de stookcurve',
  hcClamp_deviation_high: 'het grootste verschil boven de stookcurve',
  houseCurveFallback_invalid_params:
    'de goedgekeurde waarden zijn onvolledig of vallen buiten het bereik',
  houseCurveFallback_fixed_water: 'weersafhankelijk regelen staat uit',
  houseCurveFallback_no_outside: 'de buitentemperatuur is onbekend',
  controlGap_foreign_writer: 'een andere regelaar veranderde de pompinstelling, dus ovenbird wacht',
  hcFcSource_forecast: 'De voorspelling is actueel.',
  hcFcSource_stale: 'De voorspelling is te oud, dus de gemeten buitentemperatuur wordt gebruikt.',
  hcFcSource_missing: 'Er is geen voorspelling, dus de gemeten buitentemperatuur wordt gebruikt.',
  hcFcBiasBelow: 'Jouw sensor meet {bias} K lager.',
  hcFcBiasAbove: 'Jouw sensor meet {bias} K hoger.',
  hcFcBiasNone: 'Jouw sensor en de voorspelling komen overeen.',
  hcParamsMore:
    'Goedgekeurde waarden (expert): Goedkeuren en Terugzetten schrijven ze; verander ze alleen met de hand als je weet waarom',
};
