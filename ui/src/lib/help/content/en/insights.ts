import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'insights',
  title: 'Insights',
  lead: 'What the house and the heat pump did: the energy figures first, then one tab each for the heat pump, the weather, the house and the reasoning behind the water temperature.',
  art: 'pump',
  sections: [
    {
      id: 'tabs',
      kind: 'see',
      title: 'The five tabs',
      body: '- **Energy**: electricity, heat and efficiency, day by day (this topic).\n- **Heat pump**: the water loop and the pump settings you can change.\n- **Weather**: the outside temperature and the forecast.\n- **House**: what ovenbird has learned about heat loss and heating.\n- **Why**: how the water temperature of right now was built.\n\nHelp follows the tab you are on.',
      target: 'insights.tabs',
    },
    {
      id: 'energy',
      kind: 'see',
      title: 'Energy: today, week, month',
      body: 'The top of the Energy tab: **Today**, **Week** and **Month** switch the period. It shows the electricity used for space heating, the heat delivered, the efficiency ([[cop|COP]]) and the electricity of hot-water runs next to them, with the split between the two as a sentence. The service reports defrost as time only, not as energy, so a defrost share in kWh is not shown.',
      without: {
        hotWater: {
          body: 'The top of the Energy tab: **Today**, **Week** and **Month** switch the period. It shows the electricity used for space heating, the heat delivered and the efficiency ([[cop|COP]]), plus the electricity of the runs where the pump was busy elsewhere. The service reports defrost as time only, not as energy, so a defrost share in kWh is not shown.',
        },
      },
      target: 'insights.energy',
    },
    {
      id: 'daily',
      kind: 'see',
      title: 'Daily figures',
      body: 'One bar per day for the last **7 days** (Today and Week) or **30 days** (Month): electricity, heat delivered, COP, hot-water electricity, and how much the room was below the [[comfort-band|comfort band]] (in [[degree-hours|K·h]]).\n\nThe light bar is today, still running. An empty bar means no data that day. The figures use the pump’s own estimates of power and heat.\n\nStarts, running time and defrosts are in the folded **Pump wear** card below: a few long runs wear the pump less than many short ones (see [[short-cycling|short cycling]]).',
      without: {
        hotWater: {
          body: 'One bar per day for the last **7 days** (Today and Week) or **30 days** (Month): electricity, heat delivered, COP, the electricity of runs where the pump was busy elsewhere, and how much the room was below the [[comfort-band|comfort band]] (in [[degree-hours|K·h]]).\n\nThe light bar is today, still running. An empty bar means no data that day. The figures use the pump’s own estimates of power and heat.\n\nStarts, running time and defrosts are in the folded **Pump wear** card below: a few long runs wear the pump less than many short ones (see [[short-cycling|short cycling]]).',
        },
      },
      target: 'insights.daily',
    },
    {
      id: 'periods',
      kind: 'see',
      title: 'Months, years and seasons',
      body: 'Below the daily charts the **Months / Years / Seasons** switch shows the same figures per period: [[cop|COP]] and heat and electricity in kWh, the heating **degree days** against their **normal** (the mean of 1991 to 2020), a scatter of the heat of each day against its degree days with a fitted line, and a table. A heating season runs from August to July and its COP is the **seasonal COP (SCOP)**. In the Seasons view two curves compare the degree days and heat so far with the last season.\n\nA degree day is how far the day’s mean outside temperature is below the base of 18 °C (you can change it, and switch on the Dutch weighting, in the house settings). Days from before ovenbird started use the temperature of the Open-Meteo weather archive; that needs the weather forecast switched on. Grid and solar figures appear when you have set those signals in the settings.',
      target: 'insights.periods',
    },
  ],
  questions: [
    {
      id: 'missing',
      q: 'The Energy tab says the figures are not available.',
      a: 'This service has no energy figures yet, for example because the history store is off. The other tabs still work.',
    },
    {
      id: 'where',
      q: 'Where did the Pump, House and Setpoint pages go?',
      a: 'They are tabs of Insights now: [Heat pump](#/insights/pump), [House](#/insights/house) and [Why](#/insights/why).',
    },
  ],
  related: ['pump', 'weather', 'house', 'setpoint'],
  aliases: ['energy', 'electricity', 'kwh', 'cop', 'daily'],
};
