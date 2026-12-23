import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/house',
  title: 'House',
  lead: 'Facts about your house: build period, heated floor area, volume, windows and occupants. They are the starting points for the heat-loss estimate on the House page.',
  art: 'settings',
  sections: [
    {
      id: 'area',
      kind: 'do',
      title: 'Enter the floor area',
      body: 'Fill in the heated floor area in m², the rooms the heat pump warms. A rough figure is fine.',
      steps: [
        'Type the area in **Heated floor area**.',
        'Press **Check and apply** in the bar at the bottom.',
      ],
      target: 'settings/house.area',
    },
    {
      id: 'switch',
      kind: 'do',
      title: 'Collect the heat-loss estimate',
      body: 'On by default. With **Collect the heat-loss estimate** off, ovenbird calculates nothing for the [House](#/insights/house) page and the page says so. The estimate is calculated from the history and your room sensor, so it needs a [room sensor](#/settings/sensors) and some weeks of heating weather before it shows a number.',
      target: 'settings/house.switch',
    },
    {
      id: 'effect',
      kind: 'know',
      title: 'What it changes',
      body: 'Nothing in the control: the heating curve, room correction and limits stay as they are. The facts are stored and shown on the [House](#/insights/house) page.',
    },
    {
      id: 'facts',
      kind: 'know',
      title: 'Facts about the house',
      body: 'Build period, occupants, volume, window area and orientation are **starting points**. They are all optional, and leaving one empty is better than guessing.',
      target: 'settings/house.facts',
    },
    {
      id: 'build-period',
      kind: 'do',
      title: 'Build period',
      body: 'Choose when the house was built: before 1945, 1945–1974, 1975–1991, 1992–2005, 2006–2014 or 2015 and later. Older houses usually lose more heat. Leave it unset when you are not sure.',
    },
    {
      id: 'volume-windows',
      kind: 'do',
      title: 'Volume, windows and occupants',
      body: '**Heated volume** is roughly the floor area times the room height, in m³. **Window area** is the total glass in m², and **Main window orientation** the side most of the glass faces (north, east, south, west, or mixed when it is spread over several sides): together they say roughly how much sun comes in. **Occupants** is how many people live in the house; people give off heat too. All are starting points and all optional.',
    },
    {
      id: 'weather-link',
      kind: 'see',
      title: 'Weather and pump features',
      body: 'This section also holds the **weather forecast** (a location and where it comes from; it is for your information and changes nothing in the control) and the **pump features**, among them **Pro mode for pump settings** (which allows the extra pump settings and one-time actions on the pump page). See the help on the weather settings and on the pump.',
    },
    {
      id: 'degree-days',
      kind: 'know',
      title: 'Degree days',
      body: '**Degree day base temperature** (18 °C) is the outside temperature below which a day counts as a heating day. **Weighted degree days (Dutch)** weights the summer months lower and the winter months higher, as the Dutch degree day tables do. Both only change the Insights figures, not the control.',
    },
  ],
  questions: [
    {
      id: 'which',
      q: 'Which area do I use?',
      a: 'The heated floor area: every floor the heating reaches, measured inside the walls. Leave out an unheated attic, garage or shed.',
    },
  ],
  related: ['house', 'settings/weather', 'pump', 'settings'],
};
