import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/sensors',
  title: 'Sensors',
  lead: 'What ovenbird reads besides the heat pump: the room thermometer, the electricity meter and solar panels, and any extra sensor that publishes to MQTT.',
  art: 'settings',
  sections: [
    {
      id: 'overview',
      kind: 'see',
      title: 'What is on this page',
      body: '- **Room sensor** with its live status and its behaviour (periodic or on change, step, intervals, the cross-check).\n- **Extra MQTT sensors**: thermometers and meters that publish to your broker.\n- **Grid & solar**: the electricity meter and the solar panels.\n- **Home Assistant entities**: which entities ovenbird reads, read-only.\n\nThe heat pump itself is read over MQTT from HeishaMon, never through Home Assistant.',
      target: 'settings/sensors.overview',
    },
    {
      id: 'room',
      kind: 'do',
      title: 'Room sensor',
      body: 'Pick the thermometer of the room that matters most, usually the living room. Without one ovenbird runs on the [[heating-curve|heating curve]] alone, without [[room-feedback|room correction]]. The status chips show whether the value is fresh, how long it has been unchanged and how far ovenbird trusts it. A thermostat’s measured room temperature can be the room sensor too. The full explanation, including the behaviour options and the cross-check sensor, is in the help on **Comfort temperature**, under related topics.',
      target: 'settings/sensors.room',
    },
    {
      id: 'mqtt-inputs',
      kind: 'do',
      title: 'Extra MQTT sensors',
      body: 'A thermometer that publishes to MQTT can be a sensor too. Add its topic; the signal name is optional (otherwise `mqtt/<topic>`); give its unit, such as °C, and optionally a range outside which values are ignored. These are ordinary settings: they are checked and applied like any other change, and then appear in the sensor lists, for example as the room sensor or the outside sensor of the heating curve. The broker is the one in [Connections](#/settings/connections).',
      target: 'settings/sensors.mqtt-inputs',
    },
    {
      id: 'grid-pv',
      kind: 'do',
      title: 'Grid and solar',
      body: 'Optional: choose the electricity meter and the solar panels from Home Assistant. For the grid pick the **energy counters** (both tariffs are added up) and the **momentary power**, either as an import and export pair or as one net power with a sign; for the panels the production counter and power. Watts and kilowatts, watt-hours and kilowatt-hours are both accepted.\n\novenbird stores them with the history and works out the live surplus (export minus import). Nothing in the control uses them yet, and every one is optional.',
      target: 'settings/sensors.grid-pv',
    },
    {
      id: 'ha-entities',
      kind: 'know',
      title: 'Which Home Assistant entities are read',
      body: 'ovenbird reads exactly the entities your settings use (the room sensor, its liveness and cross-check signals, the wood-stove reference, the outside thermometer of the curve and the grid and solar signals), plus any the installation lists in `OVENBIRD_HA_ENTITIES`. The page lists them read-only. Home Assistant itself is connected under [Connections](#/settings/connections).',
      target: 'settings/sensors.ha-entities',
    },
    {
      id: 'units',
      kind: 'know',
      title: 'Units and trust',
      body: 'Temperatures in °F or K are converted to °C when they arrive. A temperature sensor without a unit is only trusted when Home Assistant uses the metric system; otherwise ovenbird ignores the value, raises an alarm and runs on the heating curve. A value that is too old is [[stale]] and not used for control.',
    },
  ],
  questions: [
    {
      id: 'missing',
      q: 'My sensor is not in the list.',
      a: 'ovenbird lists temperature sensors it knows about: those of Home Assistant (once connected) and the extra MQTT sensors you added here and applied. Check the connection under Connections, or add the sensor as an extra MQTT sensor.',
    },
  ],
  related: ['settings/room', 'settings/ha', 'settings/mqtt', 'system/signals'],
  aliases: ['grid', 'pv', 'solar', 'mqtt inputs', 'meter', 'p1', 'thermometer', 'sensoren'],
};
