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
  problemAlarmDoing: 'Blijft elke paar seconden de veiligheidsgrenzen controleren.',
  problemHoldTitle: 'ovenbird houdt zijn opdrachten vast',
  problemHoldMeans_foreign:
    'Iets anders dan ovenbird heeft een instelling van de warmtepomp gewijzigd, dus ovenbird houdt zijn opdrachten een tijd vast in plaats van ertegenin te gaan.',
  problemHoldDoing_foreign:
    'Stuurt niets zolang de blokkade duurt. De warmtepomp houdt de laatste watertemperatuur die hij kreeg; hij volgt het weer niet tot ovenbird weer stuurt.',
  problemHoldMeans_verify:
    'De warmtepomp meldde de waarde niet die ovenbird stuurde, dus ovenbird houdt zijn opdrachten een tijd vast.',
  problemHoldDoing_verify:
    'Stuurt niets zolang de blokkade duurt. De warmtepomp houdt de waarde die hij meldt; hij volgt het weer niet tot ovenbird weer stuurt.',
  problemHoldMeans_other:
    'ovenbird houdt zijn opdrachten vast tot de blokkade eindigt of een beheerder hem opheft.',
  problemHoldDoing_other:
    'Stuurt niets zolang de blokkade duurt. De warmtepomp houdt de laatste watertemperatuur die hij kreeg; hij volgt het weer niet tot ovenbird weer stuurt.',
  problemSetupDoing_shadow: 'Leest de warmtepomp en beslist elke minuut, maar stuurt niets.',
  problemSetupDoing_off:
    'Uitgezet: blijft beslissen maar stuurt niets; de warmtepomp houdt de waarden die hij heeft.',
  problemSetupDoing_other: 'Regelt de warmtepomp nog niet.',
  problemAdminOnly: 'Alleen een beheerder kan dit doen.',
  problemHoldBelow: 'Hef hem op in de kaart hieronder.',
  problemLiveTitle: 'Geen live verbinding met ovenbird',
  problemLiveMeans:
    'Deze pagina bereikt de ovenbird-service niet, dus wat je ziet kan verouderd zijn.',
  problemLiveDoing:
    'Voor de warmtepomp verandert er niets: ovenbird zelf blijft draaien en de pagina probeert zelf opnieuw te verbinden.',
  problemNotifyTitle: 'Meldingen komen niet bij je aan',
  problemNotifyMeans: 'Meldingen zijn ingesteld, maar de laatste berichten kwamen niet door.',
  problemNotifyDoing: 'De regeling blijft ongemoeid; alleen de meldingen zijn geraakt.',
  problemSetupTitle: 'De installatie is nog niet af',
  problemSetupMeans:
    'ovenbird heeft de regeling nog niet en een paar verplichte stappen van de installatiegids staan nog open.',
  problemSetupContinue: 'Installatie {done}/{total}: verder',
  problemSetupOpen: 'Open de installatiegids',
  problemLinkTitle_heishamon: 'De warmtepomp (HeishaMon) antwoordt niet',
  problemLinkMeans_heishamon:
    'ovenbird krijgt geen signaal van HeishaMon en weet dus niet wat de warmtepomp doet.',
  problemLinkDoing_heishamon:
    'Kan niets sturen zolang HeishaMon wegblijft. De warmtepomp houdt de laatste watertemperatuur die hij kreeg; hij volgt het weer niet tot HeishaMon terug is.',
  problemLinkTitle_mqtt: 'Geen verbinding met de MQTT-broker',
  problemLinkMeans_mqtt:
    'ovenbird bereikt de broker niet die de berichten van de warmtepomp draagt.',
  problemLinkDoing_mqtt:
    'Probeert opnieuw te verbinden en kan intussen niets sturen. De warmtepomp houdt de laatste watertemperatuur die hij kreeg; hij volgt het weer niet tot ovenbird weer stuurt.',
  problemLinkTitle_history: 'De geschiedenis wordt niet bewaard',
  problemLinkMeans_history:
    'De opslag voor de geschiedenis heeft een probleem, dus nieuwe cijfers kunnen ontbreken.',
  problemLinkDoing_history: 'De regeling gaat door; alleen het bewaren van cijfers is geraakt.',
  problemLinkTitle_ha: 'Home Assistant is niet verbonden',
  problemLinkMeans_ha:
    'ovenbird bereikt Home Assistant niet, dus waarden die daarvandaan komen ontbreken.',
  problemLinkDoing_ha:
    'Gaat door met de waarden die het nog heeft; een kamerwaarde uit Home Assistant wordt minder of niet vertrouwd en ovenbird leunt op de stooklijn.',
} as const;
