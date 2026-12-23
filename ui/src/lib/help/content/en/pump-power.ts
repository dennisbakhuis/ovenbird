import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'pump-power',
  title: 'Pump power and the wall panel',
  lead: 'Who switched the pump off, why ovenbird leaves a pump that is off at the wall panel alone, when ovenbird switches it off itself, and how it comes on again.',
  art: 'pump',
  sections: [
    {
      id: 'who',
      kind: 'know',
      title: 'Two ways the pump can be off',
      body: '- **Off at the wall panel** (or by another controller): ovenbird did not do it. It counts the whole system as off, sends nothing and waits. Status shows **Pump off at the panel**.\n- **Off by ovenbird**: you switched on a power-off rule (wood stove, summer or the time schedule) and ovenbird asked the pump off itself. The screens say **ovenbird switched the pump off** and name the reason.\n\novenbird only calls an off its own after the pump read back that it switched off following ovenbird’s command, and it remembers that across a restart. Any other off, also one just before or while a command waits, is the panel’s.',
      target: 'pump-power.who',
    },
    {
      id: 'panel',
      kind: 'know',
      title: 'The wall panel is the general override',
      body: 'Always on, with no setting: when the pump is off and ovenbird did not cause it, ovenbird sends **no command of any kind**. The learned room correction and the wood-stove detection stay where they are, and an episode of ovenbird’s own that had not switched the pump off yet is dropped. Reading and recording go on. When the pump reports on again, control resumes; the start ramp applies to the first compressor start as always.\n\nThe pump keeps its own frost protection as long as it has power, also when it is off at the panel, so a pump that is off does not freeze by itself; ovenbird does not need to do anything for that.',
      target: 'pump-power.panel',
    },
    {
      id: 'when',
      kind: 'know',
      title: 'When ovenbird switches the pump off',
      body: 'Never unless you switched it on: each cause is opt-in.\n\n- **Wood stove** (Settings → Wood stove): during a wood-stove episode, while the room is trusted and at or above the off threshold.\n- **Summer** (Settings → Comfort): while the summer switch is on. It needs no room value.\n- **Time schedule**: while an entry of the schedule that switches the pump off is in effect.\n\nThe thresholds are absolute (fixed room temperatures) or relative to the room target in effect. When several causes apply at once, one owns the off: schedule first, then summer, then wood stove; the off is handed over without switching the pump on in between, and the episode only ends when no cause holds it any more. A schedule entry that switches the pump on ends only the schedule’s own off, never one that summer, the stove or the panel caused.',
      target: 'pump-power.when',
    },
    {
      id: 'rules',
      kind: 'know',
      title: 'When it does not switch off',
      body: 'ovenbird does not switch the pump off during a defrost or a hot-water run, while the compressor is still inside its minimum run time, or while the pump’s power state is unknown. A switch (on or off) also waits for its minimum time: **Shortest time on** after the pump last came on and **Shortest time off** after it confirmed ovenbird’s off, so it cannot flip back and forth. In [[shadow|Shadow]] it only records that it would switch, and never claims the pump’s off as its own.',
      without: {
        hotWater: {
          body: 'ovenbird does not switch the pump off during a defrost, while the pump is busy elsewhere, while the compressor is still inside its minimum run time, or while the pump’s power state is unknown. A switch (on or off) also waits for its minimum time: **Shortest time on** after the pump last came on and **Shortest time off** after it confirmed ovenbird’s off, so it cannot flip back and forth. In [[shadow|Shadow]] it only records that it would switch, and never claims the pump’s off as its own.',
        },
      },
    },
    {
      id: 'on-again',
      kind: 'do',
      title: 'Switching on again',
      body: 'If **ovenbird** switched the pump off, it switches it on by itself when the cause ends: the wood-stove episode or the summer period is over, the scheduled off period ends, the room drops below the switch-on threshold or loses its trust, or the cause is no longer set up.\n\nIf the pump is off **at the wall panel**, switch it on there. ovenbird has no button that overrules the panel: it waits and resumes by itself when the pump reports on.',
      steps: [
        'Check Home or Status: who switched the pump off, ovenbird (with the reason) or the panel?',
        'Panel: press the power key on the wall panel. ovenbird resumes once the pump reports on.',
        'ovenbird: end the cause (stop the wood-stove episode, switch the summer mode off, or wait for the schedule), or switch the rule off in the settings.',
      ],
      target: 'pump-power.on-again',
    },
    {
      id: 'override',
      kind: 'know',
      title: 'If you switch it on at the panel during ovenbird’s off',
      body: 'The panel stays in charge. If you switch the pump on at the wall during an off period of ovenbird’s, ovenbird leaves it on until that off period ends (the wood-stove episode or summer period is over, or the cause is no longer set up). During that time the room’s threshold or trust no longer matter. A later off at the panel is the panel’s off again.',
      target: 'pump-power.override',
    },
    {
      id: 'stays-off',
      kind: 'know',
      title: 'When ovenbird stops while it has the pump off',
      body: 'If you set ovenbird to **Off**, pause it, or stop the service while ovenbird has the pump off, no power command goes out any more, so the pump **stays off** until ovenbird controls again or you switch it on at the wall panel. The screens warn about this with “ovenbird switched the pump off; it stays off after this.”\n\nAfter an error reset the pump can come back switched off (the reset restarts the pump’s controller). ovenbird treats that as off at the panel and leaves it off: switch it on at the panel.',
      target: 'pump-power.stays-off',
    },
  ],
  questions: [
    {
      id: 'frost',
      q: 'Does the pump freeze when it is off?',
      a: 'Not by itself: the pump runs its own frost protection as long as it has power, also when it is off at the panel or switched off by ovenbird. A pump whose power you cut at the mains has no protection.',
    },
    {
      id: 'schedule',
      q: 'My schedule switches the pump off but never on.',
      a: 'An entry that switches the pump off without a matching entry that switches it on keeps the pump off until the schedule changes. ovenbird warns about it when you check the settings. Add an entry that switches the pump on.',
    },
  ],
  related: ['settings/stove', 'summer', 'settings/schedule', 'status', 'home'],
  aliases: [
    'power off',
    'switch off',
    'panel',
    'wall panel',
    'off at the panel',
    'heatpump state',
    'aan uit',
  ],
};
