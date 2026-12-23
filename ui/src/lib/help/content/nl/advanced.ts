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
    'system',
    'system/trial',
    'system/shadow',
    'system/replay',
    'system/signals',
    'system/data',
    'system/access',
  ],
  aliases: ['expert', 'systeem'],
};
