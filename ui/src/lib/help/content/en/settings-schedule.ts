import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/schedule',
  title: 'Time schedule',
  lead: 'Let the house follow a weekly rhythm: a lower room temperature at night, a quiet pump while you sleep, or the pump switched off for a few hours.',
  art: 'settings',
  sections: [
    {
      id: 'week',
      kind: 'see',
      title: 'The week at a glance',
      body: 'Seven rows, one per day, each with 24 hours. The top lane is the **room target**: a warm band with its temperature, warmer for a higher target. Below it the **quiet level**, then the **pump power** (an off period is red and says "off") and the switches for wood-stove detection, the summer switch and the day shift.\n\nA **hatched** band applies only while its conditions hold. A blank lane means nothing is scheduled there, so the setting as you configured it applies. The line marks now. The view follows your edits straight away, before you save. On a phone you pick a day and see its timeline.',
      target: 'settings/schedule.entries',
    },
    {
      id: 'entries',
      kind: 'do',
      title: 'Entries',
      body: 'An entry says what changes, on which days and at what time. Up to 16 entries.',
      steps: [
        '**Add entry** adds one. The copy button duplicates an entry, the cross deletes it, the switch turns it off without deleting it.',
        'Pick the days with the chips, or **weekdays**, **weekend** and **every day**.',
        'Pick the **time**, in your time zone, and the **action**: comfort temperature, setback, a room target of your own, a quiet level, the pump on or off, or a feature on or off.',
        '**Only when…** limits the entry to a cold or warm night, see below.',
        'Review and apply the changes like any other setting.',
      ],
    },
    {
      id: 'state',
      kind: 'know',
      title: 'What an entry sets lasts',
      body: 'An entry does not fire once. For each kind of setting, the latest entry that has started is in effect, until the next one starts. So a "setback at 23:00" holds all night, also across Sunday into Monday, and after a restart of ovenbird or a power cut the house lands in the state the schedule describes for that moment.\n\nTwo enabled entries of one kind cannot start at the same time on the same day: the service refuses them and marks the entries.',
    },
    {
      id: 'precedence',
      kind: 'know',
      title: 'Who wins',
      body: 'For the room target: **away** wins over **boost**, boost over the **schedule**, the schedule over the plain **comfort** target. A wood-stove episode and the summer switch pause a scheduled target; Home says so ("waits while the wood stove runs") and the schedule takes over again when they end. The room-temperature plan from the day shift still adds on top of the target in effect.\n\nFor the quiet level the stricter of a quiet window and a scheduled level applies.',
    },
    {
      id: 'conditions',
      kind: 'know',
      title: 'Only when…',
      body: 'A condition makes an entry apply "only while" it holds: outside above or below a temperature, room above or below a temperature. When it does not hold, the entry is skipped and the setting from the entry before it stays.\n\nThe conditions are checked when the entry starts and then every few minutes (**Check conditions every**, 30 min by default), with a small margin, so a temperature near the limit does not flip the entry back and forth. A room condition needs a room sensor.',
    },
    {
      id: 'power',
      kind: 'know',
      title: 'Switching the pump off on a schedule',
      body: 'Pump power entries only work with **Let the schedule switch the pump** on. They follow the same safety rules as the wood-stove power-off: minimum on and off times, no switch-off during a defrost.\n\nThe wall panel still wins. If the pump is switched off at the panel, ovenbird sends nothing; if someone switches it on at the wall during a scheduled off period, it stays on until that period ends. ovenbird only switches back on what it switched off itself, so a pump you switched off at the panel stays off.',
    },
    {
      id: 'clock',
      kind: 'know',
      title: 'Time zone and daylight saving time',
      body: 'Times follow the time zone in Settings → Quiet hours. When the clocks go forward, an entry at a time that does not exist (02:30) happens at the next valid minute (03:00); when they go back, an entry in the repeated hour happens once, the first time. The week view shows the wall clock, so the changeover day looks the same as the others.',
    },
  ],
  questions: [
    {
      id: 'nothing',
      q: 'I added entries, but nothing happens.',
      a: 'Check that the **Time schedule** switch is on, that the entries are on, and that the changes are applied. Pump power entries also need **Let the schedule switch the pump**.',
    },
    {
      id: 'setback',
      q: 'How far does a setback lower the temperature?',
      a: 'By the **Setback** setting (2 K by default) under the comfort target. Each setback entry shows the resulting temperature. For another value, use a room target entry.',
    },
  ],
  related: ['settings/room', 'settings/quiet', 'boost', 'away', 'pump-power'],
};
