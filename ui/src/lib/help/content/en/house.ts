import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'house',
  title: 'House',
  lead: 'How much heat your house loses at the current weather, how much heat the heat pump gives it at a water temperature, and what you know about the house.',
  art: 'home',
  sections: [
    {
      id: 'loss-now',
      kind: 'see',
      title: 'Card: Heat loss now',
      body: 'How much heat the house loses at this moment, as a figure in kW with a band (“likely 2.8 to 2.9 kW”). It is worked out from the measured heat loss (see **How the heat loss was measured**) and the temperature difference between the room and outside: the room as measured (or your comfort target when there is no reading) and the outside temperature ovenbird controls on.\n\nUnder it: **Coming night**, from the lowest forecast temperature of tonight (no figure without a recent forecast), and **Design day**, at -10 °C outside with the room at your comfort target. **Extrapolated** means colder than any day measured so far, so the line is extended and the figure is less certain. While it is still collecting, the card shows how many of the needed days it has.',
      target: 'house.loss-now',
    },
    {
      id: 'loss-fit',
      kind: 'see',
      title: 'Card: How the heat loss was measured',
      body: 'A scatter of the heat the heat pump gave against how much warmer the room was than outside. Each mark is the average of **two consecutive days**, so heat stored in the floor one day and given back the next mostly cancels. The fitted line gives the **heat loss in W per kelvin** and the **balance temperature**: above that outside temperature the house needs no heating.\n\nA day counts only when at least 80 % of it has data, it needed real heating, and no wood-stove or away period touched it (or the 12 hours before it). **Days left out** says how many were dropped and why. Marks are **used**, **outlier** (beyond 3.5 standard deviations: an open window, a holiday, a stove) or **near balance** (so little heating that part of the day needed none).\n\nStatus: **collecting** until 10 qualifying days, **provisional** under 30 days or with a narrow range of temperatures (a number with a wide band), then credible. The sun is not modelled, so the figure reads high in autumn and low in a sunny cold winter. It describes the house as the room sensor sees it.',
      target: 'house.loss-fit',
    },
    {
      id: 'by-weather',
      kind: 'see',
      title: 'Card: Heat production by outside temperature',
      body: 'Per band of 2 K of the daily mean outside temperature, coldest first: the heat the pump delivered, the electricity it used and the resulting [[cop|COP]]. Only complete days count (at least 80 % of the loop-heat data, no wood stove). Paler bars rest on fewer than 3 days. This COP is the heat measured in the water loop over the pump’s own electricity figure, so it can differ from the COP elsewhere in the app, which uses the pump’s own heat estimate.',
      target: 'house.by-weather',
    },
    {
      id: 'heat-pump',
      kind: 'see',
      title: 'Card: Heat from the heat pump',
      body: 'The heat the pump delivers **now** and its **mean over 24 hours** (with the share of the day that has data), and an estimate of what it would deliver at a water temperature you choose with the slider. Next to the heat loss now it says whether that gives a **surplus**, a **shortfall** (the room slowly cools) or **balance**, and at which supply temperature the house balances.\n\nThe estimate comes from how much heat the pump has given per degree of difference between the water and the room, measured in hours with the compressor running without a defrost or wood stove. It stays **collecting** until 24 hours on 3 days are seen, and is provisional below 100 hours or 7 days. It is a **steady state**: where the house settles at that water temperature. Underfloor heating needs hours to get there, so it is not what the next hour brings.',
      target: 'house.heat-pump',
    },
    {
      id: 'basics',
      kind: 'know',
      title: 'How to read this page',
      body: 'ovenbird measures how much heat your house loses per degree of difference between the room and outside, from the history of the heat pump. From that it gives the heat loss now, tonight and on a design day of -10 °C, and the heat the pump gives at a chosen water temperature. Each card below has its own section in this help. The figures are recalculated at most once an hour. These are estimates: the sun is not modelled, and the heat pump figure is a steady state that under-floor heating needs hours to reach. Nothing here changes how the heat pump is controlled.',
      target: 'house.basics',
    },
    {
      id: 'inputs',
      kind: 'do',
      title: 'Tell it what you know about the house',
      body: 'Build period, floor area, number of occupants, volume and windows are **starting points** for the estimate. Fill in what you know and leave out what you do not: an empty field is better than a guess.\n\nChanges go through the bar at the bottom, like any other setting.',
      steps: [
        'On the card **What you know about the house**, follow the link to Settings → My house.',
        'Fill in a few fields.',
        'Press **Check and apply** in the bar at the bottom.',
      ],
      target: 'house.inputs',
    },
  ],
  questions: [
    {
      id: 'collecting',
      q: 'Why does it say it is still collecting?',
      a: 'The heat loss needs at least 10 days with real heating and a room temperature; days with a wood stove, away or too little data do not count. Until then the card shows how many days it has. The fit uses the last 365 days.',
    },
    {
      id: 'area',
      q: 'Where do I enter the floor area?',
      a: 'In [Settings → My house](#/settings/house); the card **What you know about the house** on this page links there. Use the heated floor area in m², measured inside the walls.',
    },
    {
      id: 'controls',
      q: 'Does ovenbird use this to control the heat pump?',
      a: 'No. The facts are only stored. The heating curve, room correction and limits do not use them.',
    },
  ],
  related: ['settings/house', 'settings/curve', 'pump'],
  aliases: ['heat loss', 'house facts', 'floor area', 'build period', 'warmteverlies'],
};
