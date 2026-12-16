import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'dayshift',
  title: 'Sun day shift',
  lead: 'Experimental. On a sunny, mild day the room target goes up a little, and down a little the night after, so the house stores the sun’s heat and the pump runs less at night.',
  art: 'settings',
  sections: [
    {
      id: 'switch',
      kind: 'do',
      title: 'Off, Shadow or On',
      body: 'In [Settings → Heating](#/settings/heating) choose **Off**, **Shadow** or **On**. [[shadow|Shadow]] only records what the day shift would do and sends nothing: start there. **On** needs a tick that you want to try an experimental feature; in the simulator it made houses with large sun-facing windows too warm.',
      target: 'dayshift.switch',
    },
    {
      id: 'times',
      kind: 'know',
      title: 'Day, night and the offsets',
      body: '**Day starts** and **Day ends** give the window in which the room target rises by **Warmer by day**. After a sunny day the night between **Night starts** and **Night ends** may be **Cooler at night**, and the room is warm again at **Warm again at**, with **Time to warm up** to spare. Floor heating needs about 4 to 5 hours.',
    },
    {
      id: 'guards',
      kind: 'know',
      title: 'When it holds back',
      body: 'It needs enough sun forecast, outside not colder than the limit you set, a trusted room temperature and a fresh forecast. It stays out while [[wood-stove|wood-stove mode]] or away is active. The card on [Insights → Why](#/insights/why) says what it is doing now and what held it back.',
    },
  ],
  questions: [
    {
      id: 'try',
      q: 'How do I try it safely?',
      a: 'Set it to **Shadow** for a week or two and look at what it says it would do. Switch to **On** only when that matches how your house behaves.',
    },
  ],
  related: ['setpoint', 'settings/room', 'weather'],
  aliases: ['sun', 'solar gain', 'day shift', 'experimental'],
};
