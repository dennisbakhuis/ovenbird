import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'more',
  title: 'Meer',
  lead: 'Het vijfde tabblad van de onderbalk op de telefoon: de installatiegids, de hulp en Over, en in de expertweergave de geavanceerde pagina’s.',
  art: 'welcome',
  sections: [
    {
      id: 'links',
      kind: 'see',
      title: 'De pagina’s',
      body: '- **Installatiegids**: de controles voordat ovenbird de pomp overneemt, elk met een link naar de pagina met de feiten.\n- **Help**: opent deze hulp.\n- **Over**: de regelmodus en of HeishaMon online is; opent Geavanceerd → Gezondheid met de controles, meldingen, het vangnet en de gegevens van de installatie.\n- In de **expertweergave** volgt een lijst met de geavanceerde pagina’s: Overstap, Schaduw, Naspelen, Signalen, Gezondheid en Data.',
      target: 'more.links',
    },
    {
      id: 'badge',
      kind: 'know',
      title: 'Het alarmbolletje',
      body: 'Het bolletje met het aantal alarmen staat bij **Status**, niet bij Meer. Het krijgt de kleur van het ernstigste alarm: rood bij kritiek, oranje bij een waarschuwing, blauw bij alleen informatie. Geen bolletje: geen alarmen.',
    },
    {
      id: 'expert',
      kind: 'do',
      title: 'Expertweergave',
      body: 'Zet **Expertweergave** aan onder het tandwiel bovenaan om hier de geavanceerde pagina’s te zien en bij Status de tabbladen Opdrachten en Logboek. Dit wordt alleen op dit apparaat onthouden en staat standaard uit.',
    },
    {
      id: 'help',
      kind: 'know',
      title: 'Hulp op elke pagina',
      body: 'Het **?** bovenaan opent de hulp bij de pagina waar je bent; op een toetsenbord druk je op **?**. **Laat zien** wijst het deel van de pagina aan waar een onderdeel over gaat.',
    },
  ],
  questions: [
    {
      id: 'desktop',
      q: 'Waar staan deze pagina’s op een computer?',
      a: 'Een breed scherm heeft geen Meer: Thuis, Inzichten, Status en Instellingen staan in de bovenbalk, in de expertweergave met Geavanceerd ernaast. De installatiegids staat onder het tandwiel rechtsboven, en Over opent vanaf de versie naast het logo.',
    },
    {
      id: 'badge-stays',
      q: 'Hoe krijg ik het bolletje weg?',
      a: 'Alarmen verdwijnen vanzelf als de oorzaak weg is. [Status](#/status) laat zien wat er nog speelt en waarom.',
    },
  ],
  related: ['activity', 'system', 'settings'],
};
