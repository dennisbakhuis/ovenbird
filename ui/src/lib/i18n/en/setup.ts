export const setup = {
  setupStepsTitle: 'Setup steps',
  setupProgress: '{done} of {total} steps done',
  setupState_done: 'Done',
  setupState_todo: 'To do',
  setupState_optional: 'Optional',
  setupState_skipped: 'Skipped',
  setupOpen: 'Open',
  setupReview: 'Review',
  setupSkip: 'Skip',
  setupUnskip: 'Do not skip',
  setupCurveOk: 'My heating curve is fine (remembered on this device)',
  setupStep_connect: 'Connect to the heat pump',
  setupStepText_connect:
    'ovenbird talks to the pump through HeishaMon over MQTT. This step is done when HeishaMon answers.',
  setupStep_ha: 'Home Assistant',
  setupStepText_ha:
    'Optional. Link Home Assistant to use its sensors, such as a room thermometer, and to see ovenbird there.',
  setupStep_room: 'Room thermometer',
  setupStepText_room:
    'Pick the sensor that measures the room you care about. It is done when a sensor is chosen and reports fresh values.',
  setupStep_emitter: 'Heating type',
  setupStepText_emitter:
    'Say how the house is heated: floor heating, radiators or a mix. That sets sensible water temperatures.',
  setupStep_curve: 'Heating curve',
  setupStepText_curve:
    'Look at the curve that turns the outside temperature into a water temperature. Change it, or tick that it is fine.',
  setupStep_weather: 'Weather',
  setupStepText_weather:
    'Optional. Switch on the forecast and set your location, so ovenbird can look ahead.',
  setupStep_notify: 'Notifications',
  setupStepText_notify:
    'Optional. Add a channel for alerts and send a test, so a problem reaches you.',
  setupStep_comfort: 'Comfort and quiet hours',
  setupStepText_comfort:
    'Optional. Set the room temperature you want and the hours the pump should be quiet.',
  setupPhasesTitle: 'On the way to taking over',
  setupPhase_watching: 'Watching',
  setupPhaseText_watching: 'ovenbird reads and decides, but sends nothing.',
  setupPhase_trial: 'Trial run',
  setupPhaseTrialPaused: 'Trial run (paused)',
  setupPhaseText_trial: 'ovenbird controls the pump while you compare it with before.',
  setupPhase_control: 'ovenbird in control',
  setupPhaseText_control: 'ovenbird runs the pump.',
  settingsBackToSetup: 'Back to the setup guide',
} as const;
