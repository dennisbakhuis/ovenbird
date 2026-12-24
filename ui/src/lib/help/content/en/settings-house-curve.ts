import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/house-curve',
  title: 'House curve',
  lead: 'The house curve learns how much heat your house loses and how your floor gives it off, and from that proposes the water temperature for each outside temperature. It only proposes: nothing changes until you approve, and you can roll back at any time.',
  art: 'settings',
  sections: [
    {
      id: 'card',
      kind: 'know',
      title: 'What the house curve is',
      body: 'The heating curve is a fixed line you set. The room correction only reacts after the room has drifted. The house curve works from the other side: it learns from every day, also days when another controller ran the pump (Shadow), how much heat the house needs at each outside temperature, and how warm the water has to be for the floor to deliver it. It uses the weather forecast to look ahead, because a floor reacts slowly.\n\nIt cannot run away: it stays within a few kelvin of your heating curve and never leaves the safety limits. See [Insights → House curve](#/insights/house-curve) for every part.',
      target: 'settings/house-curve.card',
    },
    {
      id: 'mode',
      kind: 'do',
      title: 'Choose the mode',
      body: 'Three modes, saved like any setting:',
      steps: [
        '**Off**: the house curve is not used. The heating curve decides, as before.',
        '**Advise only**: the house curve is calculated and shown next to every decision ("the house curve would ask 30.2 °C"), but the heating curve still decides. Use this for a few days to compare.',
        '**On**: the approved house curve sets the water temperature, within the limits. Switch it on only after you have compared in advise mode.',
      ],
      target: 'settings/house-curve.mode',
    },
    {
      id: 'candidate',
      kind: 'see',
      title: 'The curve in use and the candidate',
      body: 'Every night ovenbird fits a **candidate** from the last 60 days. The card shows it in plain words ("your house loses 320 W per degree"), how many days and how wide a temperature range it learned from, how uncertain it is at −10 °C, how the water temperatures would have compared with what held the room over the last 7 days, and the effect at −10, 0 and 10 °C outside.\n\nBadges tell where each figure comes from: a **starting value from the analysis**, **learned while another controller was in charge**, or **learned from ovenbird’s own control**. A candidate is **ready to approve** only when it has enough days over a wide enough range and a credible floor figure.',
      target: 'settings/house-curve.candidate',
    },
    {
      id: 'reasons',
      kind: 'see',
      title: 'Why nothing is offered or used',
      body: 'This part lists what holds the house curve back: not enough days yet, all days about equally cold, a floor figure that is not credible yet, a forecast that is too old (the measured outside temperature is used instead), approved figures out of range, or an unknown room target. Most of these resolve themselves as ovenbird collects days.',
      target: 'settings/house-curve.reasons',
    },
    {
      id: 'approve',
      kind: 'do',
      title: 'Approve, roll back, fit again',
      body: 'Only an administrator can use these buttons; with a read or operate role you see them but cannot press them.',
      steps: [
        '**Approve** shows what changes (the water temperature at −10, 0 and 10 °C) and asks for confirmation. The candidate becomes the house curve in use; the earlier figures are kept.',
        '**Roll back** returns to the previous approved figures, after a confirmation.',
        '**Fit again now** asks for a new fit instead of waiting for the night. It can be used once every ten minutes.',
      ],
      target: 'settings/house-curve.approve',
    },
    {
      id: 'limits',
      kind: 'know',
      title: 'Limits',
      body: 'Under **Limits**: how far the house curve may differ from the heating curve (3 K by default) and how large the room correction may grow while the house curve is in use (1.5 K). Using the sun forecast is locked until it has passed its evaluation.',
    },
  ],
  questions: [
    {
      id: 'safe',
      q: 'Can it make my house cold or my floor too hot?',
      a: 'The house curve is limited to a few kelvin around your heating curve and is clamped by the safety limits and the maximum supply temperature. The room correction still works on top of it.',
    },
    {
      id: 'stuck',
      q: 'The candidate is not ready for days. Why?',
      a: 'It needs 20 usable days spanning at least 6 K of outside temperature. A mild spell gives days that are all about equally warm; the colder days will come. The reasons part says what is missing.',
    },
  ],
  related: ['settings/curve', 'insights/house-curve', 'settings/room'],
};
