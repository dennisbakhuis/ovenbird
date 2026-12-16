export const status = {
  statusHead_allGood: 'All good',
  statusHead_watching: 'Watching only',
  statusHead_paused: 'Switched off: ovenbird is not sending',
  statusHead_loading: 'Checking…',
  statusHeadOne: '1 problem: {what}',
  statusHeadMany: '{n} problems',
  statusAllGoodText:
    'Nothing needs your attention. ovenbird keeps watching and tells you when something changes.',
  statusQuietText:
    'Nothing is wrong. ovenbird reads the pump and decides every minute, but it does not send anything.',
  statusConnections: 'Connections',
  conn_pump: 'Pump (HeishaMon)',
  conn_ha: 'Home Assistant',
  conn_weather: 'Weather',
  conn_notify: 'Notifications',
  connUp: 'connected',
  connDown: 'not connected',
  connUnknown: 'unknown',
  connNotifyFailing: 'failing',
  connNotifyOff: 'not set up',
  connNotifyUntested: 'not tested',
  statusHealthDetails: 'Health details',
  statusHealthMore: 'More in Advanced → Health',
  problemMeans: 'What it means',
  problemDoing: 'What ovenbird is doing',
  problemYou: 'What you can do',
  problemSetting: 'Open the setting behind this',
  problemSettingNamed: 'Open the setting: {name}',
  problemUndo: 'Undo last settings change',
  problemUndone: 'Settings went back to version {version}.',
  problemDiagnostics: 'Download diagnostics',
  problemHelp: 'Help with this',
  problemAlarmDoing: 'Keeps checking the safety limits every few seconds.',
  problemHoldTitle: 'ovenbird is holding its commands',
  problemHoldMeans_foreign:
    'Something other than ovenbird changed a pump setting, so ovenbird holds its commands for a while instead of fighting it.',
  problemHoldDoing_foreign:
    'Sends nothing while the hold lasts. The pump keeps the last water temperature it was given; it does not follow the weather until ovenbird sends again.',
  problemHoldMeans_verify:
    'The pump did not report the value ovenbird sent, so ovenbird holds its commands for a while.',
  problemHoldDoing_verify:
    'Sends nothing while the hold lasts. The pump keeps the value it reports; it does not follow the weather until ovenbird sends again.',
  problemHoldMeans_other:
    'ovenbird is holding its commands until the hold ends or an administrator releases it.',
  problemHoldDoing_other:
    'Sends nothing while the hold lasts. The pump keeps the last water temperature it was given; it does not follow the weather until ovenbird sends again.',
  problemSetupDoing_shadow: 'Reads the pump and decides every minute, but sends nothing.',
  problemSetupDoing_off:
    'Switched off: keeps deciding but sends nothing; the pump keeps the values it has.',
  problemSetupDoing_other: 'Not controlling the pump yet.',
  problemAdminOnly: 'Only an administrator can do this.',
  problemHoldBelow: 'Release it in the card below.',
  problemLiveTitle: 'No live connection to ovenbird',
  problemLiveMeans: 'This page cannot reach the ovenbird service, so what you see may be old.',
  problemLiveDoing:
    'Nothing changes for the pump: ovenbird itself keeps running, and the page tries to connect again by itself.',
  problemNotifyTitle: 'Alerts are not reaching you',
  problemNotifyMeans: 'Notifications are set up, but the last messages did not get through.',
  problemNotifyDoing: 'Control is not affected; only the alerts are.',
  problemSetupTitle: 'Setup is not finished',
  problemSetupMeans:
    'ovenbird is not in control yet, and some required steps of the setup guide are still open.',
  problemSetupContinue: 'Setup {done}/{total}: continue',
  problemSetupOpen: 'Open the setup guide',
  problemLinkTitle_heishamon: 'The pump (HeishaMon) does not answer',
  problemLinkMeans_heishamon:
    'ovenbird gets no signal from HeishaMon, so it does not know what the pump is doing.',
  problemLinkDoing_heishamon:
    'Cannot send while HeishaMon is away. The pump keeps the last water temperature it was given; it does not follow the weather until HeishaMon is back.',
  problemLinkTitle_mqtt: 'No connection to the MQTT broker',
  problemLinkMeans_mqtt: 'ovenbird cannot reach the broker that carries the messages of the pump.',
  problemLinkDoing_mqtt:
    'Tries to connect again and cannot send meanwhile. The pump keeps the last water temperature it was given; it does not follow the weather until ovenbird sends again.',
  problemLinkTitle_history: 'History is not being saved',
  problemLinkMeans_history:
    'The store for the history has a problem, so new figures may be missing.',
  problemLinkDoing_history: 'Control carries on; only the saving of figures is affected.',
  problemLinkTitle_ha: 'Home Assistant is not connected',
  problemLinkMeans_ha:
    'ovenbird cannot reach Home Assistant, so values that come from it are missing.',
  problemLinkDoing_ha:
    'Carries on with the values it still has; a room value from Home Assistant is trusted less or not at all, and ovenbird leans on the heating curve.',
} as const;
