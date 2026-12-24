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
        '**On**: the approved house curve sets the water temperature, within the limits. Locked for now: the house curve did not pass its evaluation yet, so On is shown greyed out and cannot be chosen. A configuration that already holds On (stored or set in the environment) keeps working, as advise.',
      ],
      target: 'settings/house-curve.mode',
    },
    {
      id: 'candidate',
      kind: 'see',
      title: 'The curve in use and the candidate',
      body: 'Every night ovenbird fits a **candidate** from the last 60 days. The card shows it in plain words ("your house loses 320 W per degree"), how many days and how wide a temperature range it learned from, how uncertain it is at −10 °C, how the water temperatures would have compared with what held the room over the last 7 days, and the effect at −10, 0 and 10 °C outside.\n\nBadges tell where each figure comes from: a **generic starting value**, **learned while another controller was in charge**, or **learned from ovenbird’s own control**. A candidate is **ready to approve** only when it has enough days over a wide enough range and a credible floor figure.',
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
      body: 'Under **Limits**: how far the house curve may differ from the heating curve (3 K by default), how large the room correction may grow while the house curve is in use (1.5 K), and how fast the target the house curve follows may move (1 K per hour: a new target reaches the water over hours, as a floor needs anyway; the room correction answers at once). Using the sun forecast is locked until it has passed its evaluation: the sun is always learned, but it does not steer yet.',
    },
    {
      id: 'lead',
      kind: 'know',
      title: 'Looking ahead with the forecast',
      body: 'A floor reacts slowly, so the water it needs follows the weather of the next hours more than the weather now. Under **Expected outside temperature** (Settings → My house, expert view) you can switch on a blend of your outside thermometer and the forecast average over the next hours (6 h by default, 30 % measured). It is off by default; the house curve uses the measured outside temperature until you switch it on.\n\nYour thermometer and the forecast rarely agree exactly, so the forecast is first shifted by their average difference over the last 24 hours (the forecast bias). The measured value is used instead, and the reason is shown, when:\n\n- the forecast is older than 6 hours (**stale**), or missing;\n- the bias is larger than 3 K (a faulty thermometer or forecast, not an offset);\n- the forecast for this hour still differs more than 3 K from the measurement;\n- less than three quarters of the look-ahead hours are known.\n\nSo an old forecast is not a problem: the house curve keeps working on the measured outside temperature.',
    },
    {
      id: 'edit',
      kind: 'know',
      title: 'Editing the figures yourself',
      body: 'Approving is the guided way, but the approved figures (heat loss, free heat, floor output, the cycling corrections and the flow) are ordinary advanced settings; in expert view an administrator can edit them. A value outside its range makes the house curve fall back to the heating curve, and the reason says so. Every change, by approval or by hand, is a [[config-version|version]] you can go back to.',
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
    {
      id: 'stale',
      q: 'What if the forecast is old or missing?',
      a: 'Nothing breaks. The house curve then uses the measured outside temperature, like before, and the Insights page shows that the forecast is **stale**. It switches back by itself when a fresh forecast arrives.',
    },
    {
      id: 'sun',
      q: 'The sun is learned, but why can I not switch it on?',
      a: 'Without the sun the heat-loss figure would read too high, so ovenbird always learns it. Letting the forecast sun lower the water temperature is a separate step that has to pass its own evaluation first; until then the switch is locked.',
    },
  ],
  related: ['settings/curve', 'insights/house-curve', 'settings/room'],
};
