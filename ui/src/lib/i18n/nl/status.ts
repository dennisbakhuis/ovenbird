export const status = {
  statusHead_allGood: 'Alles in orde',
  statusHead_watching: 'Alleen meekijken',
  statusHead_paused: 'Uitgeschakeld: ovenbird stuurt niets',
  statusHead_loading: 'Even controleren…',
  statusHeadOne: '1 probleem: {what}',
  statusHeadMany: '{n} problemen',
  statusAllGoodText:
    'Er is niets waar je naar moet kijken. ovenbird blijft meekijken en meldt het als er iets verandert.',
  statusQuietText:
    'Er is niets mis. ovenbird leest de warmtepomp en beslist elke minuut, maar stuurt niets.',
  statusConnections: 'Verbindingen',
  conn_pump: 'Warmtepomp (HeishaMon)',
  conn_ha: 'Home Assistant',
  conn_weather: 'Weer',
  conn_notify: 'Meldingen',
  connUp: 'verbonden',
  connDown: 'niet verbonden',
  connUnknown: 'onbekend',
  connNotifyFailing: 'mislukt',
  connNotifyOff: 'niet ingesteld',
  connNotifyUntested: 'niet getest',
  statusHealthDetails: 'Details over de gezondheid',
  statusHealthMore: 'Meer in Geavanceerd → Gezondheid',
  problemMeans: 'Wat het betekent',
  problemDoing: 'Wat ovenbird doet',
  problemYou: 'Wat je kunt doen',
  problemSetting: 'Open de instelling hierachter',
  problemSettingNamed: 'Open de instelling: {name}',
  problemUndo: 'Laatste wijziging ongedaan maken',
  problemUndone: 'De instellingen zijn teruggezet naar versie {version}.',
  problemDiagnostics: 'Diagnose downloaden',
  problemHelp: 'Hulp hierbij',
  problemAlarmDoing: 'Blijft meekijken en grijpt in op de eigen veiligheidsgrenzen.',
  problemHoldMeans:
    'Iets anders heeft de warmtepomp aangepast, dus ovenbird trekt zich terug om geen touwtrekken te krijgen.',
  problemHoldDoing:
    'Houdt een veilige watertemperatuur aan: ovenbird stuurt nu niets en je warmtepomp volgt zijn eigen stooklijn.',
  problemHoldBelow: 'Hef hem op in de kaart hieronder.',
  problemLiveTitle: 'Geen live verbinding met ovenbird',
  problemLiveMeans:
    'Deze pagina bereikt de ovenbird-service niet, dus wat je ziet kan verouderd zijn.',
  problemLiveDoing: 'ovenbird zelf blijft draaien; de pagina probeert zelf opnieuw te verbinden.',
  problemNotifyTitle: 'Meldingen komen niet bij je aan',
  problemNotifyMeans: 'Meldingen zijn ingesteld, maar de laatste berichten kwamen niet door.',
  problemNotifyDoing: 'Blijft het proberen en legt elke mislukking vast.',
  problemSetupTitle: 'De installatie is nog niet af',
  problemSetupMeans:
    'ovenbird heeft de regeling nog niet en een paar verplichte stappen van de installatiegids staan nog open.',
  problemSetupDoing: 'Kijkt alleen mee, tot je het op Automatisch zet.',
  problemSetupContinue: 'Installatie {done}/{total}: verder',
  problemSetupOpen: 'Open de installatiegids',
  problemLinkTitle_heishamon: 'De warmtepomp (HeishaMon) antwoordt niet',
  problemLinkMeans_heishamon:
    'ovenbird krijgt geen signaal van HeishaMon en weet dus niet wat de warmtepomp doet.',
  problemLinkDoing_heishamon:
    'Stuurt niets. De warmtepomp draait door op de instellingen die hij heeft, met zijn eigen stooklijn.',
  problemLinkTitle_mqtt: 'Geen verbinding met de MQTT-broker',
  problemLinkMeans_mqtt:
    'ovenbird bereikt de broker niet die de berichten van de warmtepomp draagt.',
  problemLinkDoing_mqtt:
    'Probeert opnieuw te verbinden. Tot dan stuurt het niets en draait de warmtepomp op zichzelf.',
  problemLinkTitle_history: 'De geschiedenis wordt niet bewaard',
  problemLinkMeans_history:
    'De opslag voor de geschiedenis heeft een probleem, dus nieuwe cijfers kunnen ontbreken.',
  problemLinkDoing_history: 'De regeling gaat door; alleen het bewaren van cijfers is geraakt.',
  problemLinkTitle_ha: 'Home Assistant is niet verbonden',
  problemLinkMeans_ha:
    'ovenbird bereikt Home Assistant niet, dus waarden die daarvandaan komen ontbreken.',
  problemLinkDoing_ha:
    'Gebruikt waar het kan de eigen sensoren van de warmtepomp en probeert opnieuw te verbinden.',
} as const;
