import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'home',
  title: 'Home',
  lead: 'How warm the house is, what the heat pump is doing right now, and why ovenbird asks for the water temperature it does.',
  art: 'home',
  sections: [
    {
      id: 'verdict',
      kind: 'see',
      title: 'At a glance',
      body: 'The top card says how the house is in one line: **The house is at temperature**, **Warming up**, **Warmer than the target**, **Needs attention: …**, **Wood stove burning, heating backed off** or **No room temperature**. It follows the [[alarm|alarms]] (warning or critical), a [[hold]], whether ovenbird sends, the trust in the room value and [[wood-stove|wood-stove mode]]. [Status](#/status) lists the alarms and holds. Below it, from the [[forecast|weather forecast]]: "Tonight: down to −1 °C outside. Heating continues."\n\nThe big number is the room as your [[room-sensor|room sensor]] measures it, with a trend arrow; the bar shows the [[comfort-band|comfort band]]. The line below says how much ovenbird trusts the value ([[cooling-authority|trust in the room value]]). **Target 21.0 °C** is a button that opens **Comfort temperature**.\n\nWhat changes the house for a while shows as lines in the same card: **Summer switch**, **Away until …**, a running **Boost** and **ovenbird is paused**, and the wood-stove banner with **Stop**.',
      target: 'home.verdict',
    },
    {
      id: 'actions',
      kind: 'do',
      title: 'Quick actions',
      body: 'A row of buttons under the top card: **Comfort − / +** (0.5 K per tap, then a short review or a quick save with **Undo**), **Boost**, **Away**, **Stove** and **Pause**.\n\nA feature that is switched off stays in the row, greyed, with **Turn on**; that link opens its switch in the settings. **Pause** asks first; while paused the same button reads **Resume**, which also asks first.',
      steps: [
        'Tap **Comfort −** or **+**; the sheet opens at the new target.',
        'Choose **Save**. With a quick save the change is applied at once and the toast offers **Undo**.',
      ],
      target: 'home.actions',
    },
    {
      id: 'boost',
      kind: 'do',
      title: 'Boost',
      body: 'A temporary warmer (or cooler) room target, for 1, 2 or 4 hours. Tap **Boost**, pick how much (−1, +0.5, +1 or +1.5 K) and for how long, then **Start**. While it runs the card shows the target, the time left and **Stop boost**; the button carries the offset.\n\nAway ends a running boost, and while away is set a boost cannot start. Wood-stove mode and the summer switch pause the boost; its clock keeps running. Switch boost on under [Settings → Comfort & away](#/settings/comfort?field=control_boost_enabled).',
      steps: ['Tap **Boost**.', 'Choose how much warmer and for how long.', 'Choose **Start**.'],
    },
    {
      id: 'away',
      kind: 'do',
      title: 'Away',
      body: 'Lowers the room target while you are away and warms the house up again before you return. Tap **Away**, set the target and the day and time you are back, then **Set away**. While away runs the card says **Away until …**; **Warming up for your return** is the stretch before comfort starts again. **I’m back** ends it at once.\n\nPick a moment more than the warm-up lead from now, and within 60 days. Switch away on under [Settings → Comfort & away](#/settings/comfort?field=control_away_enabled).',
      steps: [
        'Tap **Away**.',
        'Set the room target and the date and time you are back.',
        'Choose **Set away**.',
      ],
    },
    {
      id: 'summer',
      kind: 'know',
      title: 'Summer mode',
      body: 'The summer switch holds space heating off when the slow average of the outside temperature is high enough (default 18 °C, with a margin before it switches back). Home says **Summer switch: no space heating** with that average, or **collecting the outside mean first** during the first days. Boost and away targets pause while it is active.\n\nIt is off until you switch it on under [Settings → Comfort & away](#/settings/comfort?field=control_summer_enabled).',
    },
    {
      id: 'forecast',
      kind: 'see',
      title: 'Next 24 hours',
      body: 'One strip with an hour per cell: the hour, a sky icon (sun, part cloud, cloud, night) and the temperature, tinted from colder to warmer within the strip. **Show as table** lists temperature, sunshine and cloud cover per hour. **Weather** opens the full forecast.\n\nWithout the [[forecast|weather forecast]] a hint with a link to [Settings → My house](#/settings/house?field=weather_enabled) takes its place.',
      target: 'home.forecast',
    },
    {
      id: 'chart',
      kind: 'see',
      title: 'Temperatures',
      body: 'Three panels on one time line: the room against its comfort band, the water (setpoint, outlet and inlet) and the outside temperature. Each has its own scale, so small room changes stay visible next to big water swings.\n\nShaded across all panels: a running **Boost**, **Away** and, dotted, the **Quiet hours**; the legend above the chart names what is shown. Pick **6 h**, **24 h** or **7 d** at the top. Move over the chart to read a moment, or use **Show as table**.',
      target: 'home.chart',
    },
    {
      id: 'energy',
      kind: 'see',
      title: 'Energy today',
      body: '**Energy today** is the electricity used since midnight, with the heat delivered below it and the same time yesterday next to it. The seven small bars are the last 7 days. **Insights** opens [Insights → Energy](#/insights) with the week, the month, COP and the pump wear.\n\n"Today" starts at midnight in the service’s time zone, the same day as the daily figures; a line names that zone when it is not yours.',
      target: 'home.energy',
    },
    {
      id: 'pump',
      kind: 'see',
      title: 'Heat pump',
      body: 'The label top right is the pump state: Heating, Idle, Defrosting, Hot water, Off or HeishaMon offline, with the [[compressor]] speed in Hz and a moon when [[quiet-mode|quiet mode]] is on. For a recognised model a [[defrost]] also names its deice mode, such as **Defrosting · mode 2**.\n\nThe card is folded: **Details** shows electricity in, heat out and the [[cop|COP]], the water ([[inlet]] → [[outlet]], [[delta-t|ΔT]], [[flow]]) and the last 24 hours as four lanes: compressor, [[defrost|defrost]], [[dhw|hot water]] and quiet mode. **Insights → Heat pump** has the rest. What ovenbird asks and what the pump uses is on [Insights → Why](#/insights/why).',
      without: {
        hotWater: {
          body: 'The label top right is the pump state: Heating, Idle, Defrosting, Pump busy elsewhere, Off or HeishaMon offline, with the [[compressor]] speed in Hz and a moon when [[quiet-mode|quiet mode]] is on. For a recognised model a [[defrost]] also names its deice mode, such as **Defrosting · mode 2**.\n\nThe card is folded: **Details** shows electricity in, heat out and the [[cop|COP]], the water ([[inlet]] → [[outlet]], [[delta-t|ΔT]], [[flow]]) and the last 24 hours. Three lanes show when the compressor ran, when the pump [[defrost|defrosted]] and when quiet mode was on; a fourth shows when the pump was busy elsewhere. **Insights → Heat pump** has the rest. What ovenbird asks and what the pump uses is on [Insights → Why](#/insights/why).',
        },
      },
      target: 'home.pump',
    },
  ],
  questions: [
    {
      id: 'reports-differ',
      q: 'Where do I see what ovenbird asks and what the pump uses?',
      a: 'On [Insights → Why](#/insights/why). ovenbird sends a whole degree and then checks what the pump reports back. For a minute or two after a change the two can differ while the command travels through [[heishamon|HeishaMon]]. While ovenbird does not send (Shadow, switched off or a hold) they can differ for longer: the pump keeps its own value.',
    },
    {
      id: 'idle-cold',
      q: 'The room is below target, so why is the pump idle?',
      a: 'ovenbird sets the water temperature; the pump itself decides when to start and stop, based on how far the water is from that setpoint. A floor or radiators full of warm water keep heating for a while, so an idle spell is normal and saves starts. If the room stays low, [[room-feedback|room feedback]] raises the setpoint step by step.',
    },
    {
      id: 'incomplete',
      q: 'What does "Incomplete data" under Energy today mean?',
      a: 'Less than 80 % of today has recorded values, for example after a restart or a HeishaMon gap. The figures are what was measured, so energy and COP may be too low or off.',
    },
    {
      id: 'no-forecast',
      q: 'Why is there no forecast strip?',
      a: 'The weather forecast is off. It is opt-in, because it sends your rounded location to a weather service. You can switch it on under [Settings → My house](#/settings/house?field=weather_enabled).',
    },
    {
      id: 'stove-banner',
      q: 'What does "Wood stove: heating backed off by 3 K" mean?',
      a: '[[wood-stove|Wood-stove mode]] is on: a stove warms the room with the sensor, so ovenbird lowers the heating curve by 3 K instead of cooling every room. The second line says whether a reference room watches the rest of the house. While ovenbird only watches, is switched off or waits, the banner says what it would do and that nothing is sent. **Stop** ends it; automatic detection then waits until the room has cooled. See [Wood stove](#/settings/stove).',
    },
  ],
  related: ['setpoint', 'pump', 'weather', 'activity'],
};
