export const setup = {
  setupStepsTitle: 'Stappen',
  setupProgress: '{done} van {total} stappen klaar',
  setupState_done: 'Klaar',
  setupState_todo: 'Te doen',
  setupState_optional: 'Optioneel',
  setupState_skipped: 'Overgeslagen',
  setupOpen: 'Openen',
  setupReview: 'Bekijken',
  setupSkip: 'Overslaan',
  setupUnskip: 'Niet overslaan',
  setupCurveOk: 'Mijn stooklijn is goed (onthouden op dit apparaat)',
  setupStep_connect: 'Verbinden met de warmtepomp',
  setupStepText_connect:
    'ovenbird praat met de warmtepomp via HeishaMon over MQTT. Deze stap is klaar zodra HeishaMon antwoordt.',
  setupStep_ha: 'Home Assistant',
  setupStepText_ha:
    'Optioneel. Koppel Home Assistant om zijn sensoren te gebruiken, zoals een kamerthermometer, en om ovenbird daar te zien.',
  setupStep_room: 'Kamerthermometer',
  setupStepText_room:
    'Kies de sensor die de kamer meet waar het om draait. Klaar zodra een sensor is gekozen en verse waarden meldt.',
  setupStep_emitter: 'Soort verwarming',
  setupStepText_emitter:
    'Geef aan hoe het huis wordt verwarmd: vloerverwarming, radiatoren of een mix. Dat bepaalt verstandige watertemperaturen.',
  setupStep_curve: 'Stooklijn',
  setupStepText_curve:
    'Bekijk de lijn die de buitentemperatuur omzet in een watertemperatuur. Pas hem aan, of vink aan dat hij goed is.',
  setupStep_weather: 'Weer',
  setupStepText_weather:
    'Optioneel. Zet de verwachting aan en stel je locatie in, zodat ovenbird vooruit kan kijken.',
  setupStep_notify: 'Meldingen',
  setupStepText_notify:
    'Optioneel. Voeg een kanaal voor meldingen toe en stuur een test, zodat een probleem je bereikt.',
  setupStep_comfort: 'Comfort en stille uren',
  setupStepText_comfort:
    'Optioneel. Stel de kamertemperatuur in die je wilt en de uren waarin de warmtepomp stil moet zijn.',
  setupPhasesTitle: 'Op weg naar overnemen',
  setupPhase_watching: 'Meekijken',
  setupPhaseText_watching: 'ovenbird leest en beslist, maar stuurt niets.',
  setupPhase_trial: 'Proefperiode',
  setupPhaseTrialPaused: 'Proefperiode (uitgezet)',
  setupPhaseText_trial: 'ovenbird regelt de warmtepomp terwijl je vergelijkt met eerder.',
  setupPhase_control: 'ovenbird regelt',
  setupPhaseText_control: 'ovenbird regelt de warmtepomp.',
  settingsBackToSetup: 'Terug naar de installatiegids',
} as const;
