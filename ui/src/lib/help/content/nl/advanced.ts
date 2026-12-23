import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'advanced',
  title: 'Geavanceerd',
  lead: 'De gereedschappen om van een andere regeling over te nemen en om onder de motorkap te kijken. Zichtbaar zolang de expertweergave aan staat (Instellingen → Dit apparaat).',
  art: 'system',
  sections: [
    {
      id: 'tabs',
      kind: 'see',
      title: 'De zeven tabbladen',
      body: '- [Overstap](#/advanced/golive): de checklist voordat ovenbird overneemt, de eerste weken vergeleken met daarvoor, en de regeling teruggeven.\n- [Schaduw](#/advanced/shadow): wat ovenbird vraagt naast wat de pomp gebruikt, terwijl een andere regeling schrijft.\n- [Naspelen](#/advanced/replay): hoe een afgelopen periode eruit had gezien met andere instellingen.\n- [Signalen](#/advanced/signals): elke waarde die ovenbird leest, met hoe oud die is.\n- [Gezondheid](#/advanced/health): verbindingen, meldingen, het vangnet en de installatie.\n- [Data](#/advanced/data): grootte, bewaartermijn en downloads van de historie.\n- [Toegang & API](#/advanced/access): je rol, de login, API-sleutels, de API en de AI-assistent (MCP).',
      target: 'advanced.tabs',
    },
    {
      id: 'modes',
      kind: 'know',
      title: 'De modi: schaduw, automatisch, uit',
      body: 'ovenbird draait in een van drie modi. **[[shadow|Schaduw]]**: hij leest de pomp en beslist maar stuurt niets, zodat je hem kunt vergelijken met je huidige regeling. **[[auto-mode|Automatisch]]**: hij regelt de pomp. **Uit** (uitgezet of gepauzeerd): hij blijft beslissen maar stuurt niets, net als Schaduw. De installatie stelt een plafond in (`OVENBIRD_CONTROL_MODE`) waar de app niet boven kan; de app kan eronder schakelen en weer omhoog. Automatisch vraagt ook toestemming om commando’s te sturen en een commandobroker die op de lijst staat: zie de poorten bij [Toegang & API](#/advanced/access).',
      target: 'advanced.modes',
    },
    {
      id: 'roles',
      kind: 'know',
      title: 'Rollen',
      body: 'Wat je mag hangt af van je rol: **lezen** kijkt alleen, **bedienen** gebruikt ook de dagelijkse bediening (pauzeren, boost, afwezig, de houtkachel, een testmelding, replay), **beheerder** wijzigt alles, ook instellingen, pompinstellingen, het teruggeven van de regeling en sleutels. Wat een tab met je rol doet staat in de lijst hieronder. Het rollabel in de bovenbalk toont de jouwe; de help over toegang en login legt uit hoe die wordt bepaald.',
    },
    {
      id: 'per-tab',
      kind: 'see',
      title: 'Waar elke tab voor is',
      body: '- **Overstap**: de checklist die zegt of ovenbird klaar is om over te nemen, de eerste weken vergeleken met ervoor, en de regeling teruggeven. Vooral beheerder.\n- **Schaduw**: wat ovenbird zou sturen naast wat de pomp gebruikt, met de episodes waarin ze verschillen.\n- **Replay**: een afgelopen periode opnieuw afspelen met andere instellingen om te zien hoe het setpoint zou verschillen (bedienen om er een te starten).\n- **Signalen**: elke waarde die ovenbird leest, met zijn leeftijd, en welke verouderd zijn.\n- **Gezondheid**: verbindingen, meldingen en de waakhondping, het vangnet, en Over deze installatie (de versie en de installatievelden).\n- **Data**: de grootte en bewaartermijn van de geschiedenis, downloads en het jaararchief. Sommige downloads zijn alleen voor beheerders.\n- **Toegang & API**: je rol, de login en de verzendpoorten, API-sleutels, de API met zijn overzicht, en de AI-assistent (MCP). Sleutels maken vraagt beheerder.',
      target: 'advanced.per-tab',
    },
    {
      id: 'order',
      kind: 'know',
      title: 'In welke volgorde',
      body: 'Om van een andere regeling over te nemen: kijk minstens 14 dagen mee in [[shadow|Schaduw]], loop de checklist van de Overstap af en ga dan live in Auto. De [Installatiegids](#/setup) loopt dezelfde stappen met je door.',
    },
  ],
  questions: [
    {
      id: 'expert',
      q: 'Waar is Geavanceerd gebleven?',
      a: 'Het staat er alleen als de [[expert-view|expertweergave]] aan staat. Zet die aan bij [Instellingen → Dit apparaat](#/settings/app).',
    },
  ],
  related: [
    'system/access',
    'system',
    'system/trial',
    'system/shadow',
    'system/replay',
    'system/signals',
    'system/data',
    'settings/installation',
  ],
  aliases: ['expert', 'systeem'],
};
