import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'system/trial',
  title: 'Advanced: go-live',
  lead: 'What is still needed before ovenbird takes over from your old controller, how the first weeks compare with before, and how to hand control back.',
  art: 'system',
  sections: [
    {
      id: 'checklist',
      kind: 'see',
      title: 'Go-live checklist',
      body: 'Each item is worked out from live facts every time you open the page: days in [[shadow|Shadow]], the [[divergence]] with the other controller, the fallback rule on the HeishaMon, notifications, a rehearsed hand-back, open alarms, the room value and the pump state recorded at go-live. **Done**, **Check** or **Missing** says where it stands; the arrow opens the page with the facts. A newer service splits the list: **Before go-live** is what ready means; **In the first trial week** (the fallback rule seen acting, a real rehearsal) can only be done once ovenbird controls. Corrections of the fallback rule are recognised from readings over MQTT, which any device on the broker can send, so an administrator reviews them under that item and confirms them as proof (or clears them).',
      target: 'system/trial.checklist',
    },
    {
      id: 'criteria',
      kind: 'see',
      title: 'Trial against before',
      body: 'The trial period (from go-live, at most 30 days) next to the same length just before it. The room may differ at most half a degree on average, the share of runs under 20 minutes may not grow, the pump may report no errors and the writes stay within the daily budget. Rows marked **Info** are for comparison only. The line below says whether this is a trial at all: without a go-live the numbers compare the other controller with itself, and the criteria are only judged after 7 days of trial.',
      target: 'system/trial.criteria',
    },
    {
      id: 'runs',
      kind: 'see',
      title: 'Run lengths',
      body: 'How long the compressor ran each time over the last 7 days. Short runs (under 20 minutes, in amber) wear the pump and cost efficiency; see [[short-cycling]]. A run cut off by missing data is left out.',
      target: 'system/trial.runs',
    },
    {
      id: 'release',
      kind: 'do',
      title: 'Release control',
      body: '[[release-control|Release control]] hands the pump back: ovenbird switches off and writes back the water temperature, pump duty and quiet level it found at go-live, checks each one and stays switched off. Nothing else is touched.',
      steps: [
        'Choose **Rehearse** for a drill, or **Release control now** to hand over for real.',
        'For a real release, type the word shown to confirm.',
        'Watch each setting come back and the time against the 5-minute target.',
        'Follow the next steps to switch your previous controller back on.',
      ],
      target: 'system/trial.release',
    },
    {
      id: 'check-shadow_days',
      kind: 'do',
      title: 'Check: Days in Shadow',
      body: '**What it measures:** how long ovenbird has been in [[shadow|Shadow]] in its decision journal: it counts the time between decisions, but at most two intervals each, so a period when the service was stopped does not count. **Done** from 14 days, **Check** from the first day, **Missing** while there is no shadow time.\n\n**Why it matters:** two weeks cover different weather and a full weekly pattern, so the comparison with your old controller is not based on one lucky day.\n\n**How to get it Done:** keep ovenbird running in Shadow and wait. A restart barely costs time, but a long stop does not count.',
    },
    {
      id: 'check-divergence',
      kind: 'do',
      title: 'Check: Difference with the other controller',
      body: '**What it measures:** the last 14 days of [[divergence|divergence]]: how far the setpoint ovenbird would send is from the one the pump actually uses. **Missing** without comparison data; **Check** when the comparison covers less than 80 % of those 14 days, or when there are episodes of 120 minutes or longer that nobody marked as explained; **Done** when the coverage is enough and every long episode is explained (or there are none).\n\n**Why it matters:** a long difference means ovenbird would behave differently from what you run now. You should know why before it takes over.\n\n**How to get it Done:** open [Shadow](#/advanced/shadow), look at each long episode, and mark it as explained once you know the cause (for example a boost, an away period or a deliberate difference). If the coverage is low, make sure ovenbird saw the old controller’s writes for the whole period.',
    },
    {
      id: 'check-envelope_rule',
      kind: 'do',
      title: 'Check: Fallback rule on the HeishaMon',
      body: '**What it measures:** whether you declared the fallback rule installed on the pump side (the installation setting `OVENBIRD_ENVELOPE_RULE_INSTALLED`). **Done** once it is declared, **Missing** while it is not. It does not install anything and does not check the rule itself; that is the next, separate check.\n\n**Why it matters:** the rule on the HeishaMon keeps the setpoint inside a safe band by itself, also when ovenbird stops, so a crashed ovenbird cannot leave the pump with a wild setpoint.\n\n**How to get it Done:** install the rule on the HeishaMon (see the deployment guide), then declare it installed in the environment and restart ovenbird. The proof that it acts comes in the first trial week.',
    },
    {
      id: 'check-notifications',
      kind: 'do',
      title: 'Check: Notifications',
      body: '**What it measures:** whether an alert would reach you. **Missing** without any channel (ntfy, Telegram or a Home Assistant notify service) or when alerts fail; **Check** when no test was sent yet, or when a watchdog ping is set but has not succeeded, failed or is held back; **Done** when alerts arrive and the watchdog ping, if set, is alive. A watchdog ping is optional: without one the check is Done as soon as alerts arrive.\n\n**Why it matters:** once ovenbird controls, you hear about a cold room or a pump error only through a notification when no page is open.\n\n**How to get it Done:** set up a channel in [Settings → Alerts](#/settings/alerts), press **Send test** and see the message arrive. Add a [[watchdog-ping|watchdog ping]] too.',
    },
    {
      id: 'check-release_plan',
      kind: 'do',
      title: 'Check: Hand-back planned',
      body: '**What it measures:** whether a rehearsal (a dry one, or a real one) planned every setting it has to hand back, from a complete snapshot of the pump, without a refusal. **Missing** with no rehearsal yet; **Check** when the last one could not plan something; **Done** when one succeeded.\n\n**Why it matters:** the way back must work before you need it. A plan that fails now would fail on the day you want out.\n\n**How to get it Done:** in [Go-live](#/advanced/golive) press **Capture pump state now** in Shadow, then **Rehearse without sending**: ovenbird shows what a hand-back would send and sends nothing.',
    },
    {
      id: 'check-alarms',
      kind: 'do',
      title: 'Check: Open alarms',
      body: '**What it measures:** the active alarms. A critical alarm makes it **Missing**, warnings make it **Check**, none makes it **Done**.\n\n**Why it matters:** taking over while an alarm is open mixes an existing problem with the change of controller.\n\n**How to get it Done:** open [Status](#/status), read each alarm and its advice, and fix its cause. An alarm clears itself once the situation is over; some can be acknowledged.',
    },
    {
      id: 'check-room',
      kind: 'do',
      title: 'Check: Room value',
      body: '**What it measures:** the room temperature ovenbird controls on. **Missing** when no room sensor is set or its value is not fresh; **Check** when the cross-check sensor does not trust it, or when the sensor has been silent or unchanged longer than is set as normal, so its cooling effect is reduced; **Done** when it is fresh and trusted.\n\n**Why it matters:** [[room-feedback|room correction]] steers the water temperature on this value. A wrong or frozen room value would steer the house wrong.\n\n**How to get it Done:** choose a sensor in [Settings → Sensors](#/settings/sensors), check that it reports (see its status chips), and if it only reports on change, set its type and normal silence correctly.',
    },
    {
      id: 'check-pump_snapshot',
      kind: 'do',
      title: 'Check: Pump state at go-live',
      body: '**What it measures:** whether an armed, complete and recent snapshot of the pump’s settings exists: the water temperature, pump duty and quiet level the pump has now, which ovenbird writes back on a hand-back. **Check** when there is none, when it was already used by a release, when some values were unknown, or when it is too old (7 days for one taken by hand, 30 days for the go-live one); **Done** when it is good.\n\n**Why it matters:** handing back means restoring exactly what your old controller had set. Without the snapshot ovenbird would not know what to restore.\n\n**How to get it Done:** in Shadow press **Capture pump state now** on [Go-live](#/advanced/golive). ovenbird also records one itself the moment it first goes live in Auto, before it sends anything.',
    },
    {
      id: 'check-envelope_proof',
      kind: 'do',
      title: 'Check: Fallback rule seen acting',
      body: '**What it measures:** (first trial week) whether the fallback rule was seen correcting the pump while ovenbird was the only controller, and an administrator confirmed it. **Check** with no corrections seen yet, or with corrections recorded that you have not confirmed; **Done** when confirmed. The corrections are recognised from readings over MQTT, which any device on the broker could send, so ovenbird needs your confirmation.\n\n**Why it matters:** declaring the rule installed is a promise. This is the evidence that it works when ovenbird is not there.\n\n**How to get it Done:** while ovenbird controls, stop the service at night-time load and let the rule correct the setpoint. Then open the check, review the recorded corrections and confirm them.',
    },
    {
      id: 'check-rollback_rehearsal',
      kind: 'do',
      title: 'Check: Hand-back rehearsed',
      body: '**What it measures:** (first trial week) whether a real, rehearsed release restored everything within 5 minutes. **Missing** with no rehearsal yet; **Check** when the last one did not restore everything or took longer than 5 minutes; **Done** when it did, with its duration.\n\n**Why it matters:** this is the proof that you can give control back quickly. A rehearsal is a real hand-back recorded as a drill.\n\n**How to get it Done:** once ovenbird controls, press **Rehearse** under Release control, watch each setting come back, then press **Switch on** to let ovenbird resume.',
    },
    {
      id: 'safe',
      kind: 'know',
      title: 'Nothing happens by itself',
      body: 'The page never starts a release on its own, and only an administrator can start one. A rehearsal is a real hand-back recorded as a drill: afterwards ovenbird is switched off until you choose **Switch on**.',
    },
  ],
  questions: [
    {
      id: 'rehearse',
      q: 'Why should I rehearse the hand-back?',
      a: 'The cut-over needs proof that you can give control back within 5 minutes. A rehearsal records how long it took and whether every value came back; the checklist turns **Done** when it did.',
    },
    {
      id: 'no-snapshot',
      q: 'It says no pump state is recorded. What now?',
      a: 'ovenbird records it the moment it first goes live in Auto, before it sends anything. In Shadow an administrator can **Capture pump state now** and then **Rehearse without sending**: a plan of what a hand-back would send, with nothing sent or switched off. That is the checklist item Hand-back planned.',
    },
    {
      id: 'after-release',
      q: 'After a release, who controls the pump?',
      a: 'Nobody, until you switch your old controller back on. The pump keeps the values ovenbird restored. Check its first write on [Shadow](#/advanced/shadow).',
    },
  ],
  related: ['system/shadow', 'system', 'status'],
};
