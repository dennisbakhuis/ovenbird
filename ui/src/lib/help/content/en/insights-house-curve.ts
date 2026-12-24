import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'insights/house-curve',
  title: 'House curve',
  lead: 'The house curve works out the water temperature from the weather, the heat your house loses and how your floor gives that heat off. This page shows every part, so you can see why it asks for what it asks.',
  art: 'setpoint',
  sections: [
    {
      id: 'status',
      kind: 'see',
      title: 'Mode and status',
      body: 'The pill shows the **mode**: **Off** (the heating curve decides, as before), **Advise only** (the house curve is calculated and shown, but not used) or **On** (the approved house curve sets the water temperature, within its limits and the safety limits).\n\nThe status says where the house curve stands: **collecting data** (not enough days yet), **candidate waiting** (a proposal needs your approval), **approved**, or **fallback in use** (something was missing, for example a fresh forecast, so the heating curve or the measured outside temperature is used). The reasons are listed under the status.\n\nMode and approval are in [Settings → Heating](#/settings/heating).',
      target: 'insights/house-curve.status',
    },
    {
      id: 'now',
      kind: 'see',
      title: 'The setpoint now, part by part',
      body: 'The sentence at the top reads the table in plain words: "your house loses 300 W per degree; at 4 °C outside and 21 °C wanted that is 4.4 kW, and the house curve asks 30 °C of water."\n\nThe rows, from top to bottom:\n\n- **Room target**: what you want.\n- **Expected outside**: the temperature the controller plans with, and where it comes from: a blend of the forecast and the measurement, or the measurement alone when the forecast is old. The forecast bias is how far your own sensor reads below the weather service.\n- **Heat needed**: the heat the house loses at that temperature, minus what the sun gives.\n- **Floor** and **Cycling extra**: the water above the room that heat needs.\n- **House curve**: the result, next to what the heating curve would give.\n- **Limit**: the house curve may differ at most a few kelvin from the heating curve and never leaves the safety limits.\n- **Room correction**: what the room feedback adds or takes away. It stays frozen while ovenbird is not in control, and starts at zero when ovenbird takes over from Shadow, or from a pause or hold that lasted six hours or more. The part the room correction can add is limited to 1.5 K while the house curve is in use.\n- **Setpoint**: what was sent to the pump.\n\nIn advise mode a line says what the house curve would have asked.',
      target: 'insights/house-curve.now',
    },
    {
      id: 'loss',
      kind: 'see',
      title: 'Heat loss over the outside temperature',
      body: 'Each point is one day: the average heat the heat pump gave against the average outside temperature. The red line is the heat loss the house curve uses, with a band for its uncertainty.\n\n- A **filled dot** is a day ovenbird controlled, a **ring** is a day in Shadow, and a **blue dot** a day another controller was in charge. All of them describe the house, so they all count.\n- A **grey cross** is a day left out, with the reason in its tooltip: wood stove, away, a lot of tap water use or a data gap.\n- The ring around **today** shows where today is on the line.\n- The vertical dashed lines mark the temperatures the house curve has seen; the line is dashed beyond them because there it is an extrapolation.\n\nThe figures differ from [House](#/insights/house): the house curve takes the sun into account. Without it the loss reads too high and the free heat far too high, because sunny days look like days with a lot of free heat.',
      target: 'insights/house-curve.loss',
    },
    {
      id: 'floor',
      kind: 'see',
      title: 'The floor, in two parts',
      body: 'How much warmer than the room the water has to be for a given heat output:\n\n- **Steady part**: the heat divided by the floor figure **K_s**. K_s is the emitter figure K at the current water flow.\n- **Cycling extra**: at low load the pump runs on and off, so the average heat is lower than the water temperature suggests. The extra water compensates and fades out towards the full-load heat.\n\nThe badges say where each figure comes from: **generic starting value** (not fitted on this house yet), **learned while another controller was in charge**, or **learned from ovenbird’s own control**. Starting values are replaced as ovenbird collects its own days.',
      target: 'insights/house-curve.floor',
    },
    {
      id: 'water',
      kind: 'see',
      title: 'Water needed over the outside temperature',
      body: 'Three curves for your room target:\n\n- the **configured** curve, as you set it;\n- the **house curve in use**, with the approved figures;\n- the **candidate**, the new proposal, with a band for its uncertainty.\n\nThe ring marks now. Dashed stretches lie outside the temperatures the house curve learned from. The house curve stays within a few kelvin of the configured curve, so a wrong figure cannot run away.',
      target: 'insights/house-curve.water',
    },
    {
      id: 'forecast',
      kind: 'see',
      title: 'The next 48 hours',
      body: 'Four panels share one time axis:\n\n- **Outside**: the forecast, the measurement in the past and the temperature the curve uses.\n- **Sun**: the expected irradiance.\n- **Correction**: how far the house curve lies from the configured curve, and the forecast lead.\n- **Water setpoint**: the expected setpoint per hour, with the setpoints that were really sent over the past hours.\n\nThe controller looks ahead because a floor reacts slowly: heat is needed hours before the weather turns.',
      target: 'insights/house-curve.forecast',
    },
  ],
  questions: [
    {
      id: 'change',
      q: 'Does this page change anything?',
      a: 'No. It only shows. The house curve proposes a candidate every night; you approve it in [Settings → Heating](#/settings/heating) and you can roll back at any time.',
    },
    {
      id: 'shadow',
      q: 'Why do days in Shadow count?',
      a: 'They describe the house (how much heat it needed on a cold day), not the controller. Another controller held the room warm, so the heat it needed is real.',
    },
    {
      id: 'differs',
      q: 'The house curve differs from the heating curve. Who is right?',
      a: 'Neither is "right": the heating curve is a fixed line you chose, the house curve is what this house needed on the days it has seen. In advise mode you can compare both for a few days before you let it decide.',
    },
  ],
  related: ['settings/house-curve', 'house', 'setpoint', 'weather'],
};
