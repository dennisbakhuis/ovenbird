import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/device',
  title: 'Dit apparaat',
  lead: 'De voorkeuren die deze browser voor zichzelf bewaart: de taal, het thema en de expertweergave. Ze gelden direct en horen niet bij de versies van de instellingen.',
  art: 'settings',
  sections: [
    {
      id: 'about',
      kind: 'know',
      title: 'Alleen voor deze browser',
      body: 'Taal, thema en expertweergave staan in deze browser. Een andere telefoon of computer heeft zijn eigen. Ze worden niet op de ovenbird-server bewaard, horen niet bij de [[config-version|versies van de instellingen]] en kunnen niet worden teruggedraaid; ze vragen ook geen beheerdersrechten, dus iedereen die ovenbird kan openen kan ze voor het eigen apparaat wijzigen.',
      target: 'settings/device.about',
    },
    {
      id: 'language',
      kind: 'do',
      title: 'Taal',
      body: 'Kies **English**, **Nederlands** of **Browser**. Bij Browser volgt de app de taal van je browser en de regel eronder zegt welke dat is. Dit is de taal van de app en van deze help. De taal van de berichten op je telefoon is een aparte instelling bij [Alarmen & meldingen](#/settings/alerts) (**Taal van de berichten**).',
      target: 'settings/device.language',
    },
    {
      id: 'theme',
      kind: 'do',
      title: 'Thema',
      body: 'Kies **Apparaat** (volg de licht- of donkerinstelling van je telefoon of computer), **Licht** of **Donker**.',
      target: 'settings/device.theme',
    },
    {
      id: 'expert',
      kind: 'do',
      title: 'Expertweergave',
      body: 'Zet **Expertweergave** aan om de pagina’s van [Geavanceerd](#/advanced) te tonen (overstap, schaduw, replay, signalen, gezondheid, data, toegang) en de tabs Commando’s en Audit van Status. Onder elke instelling toont ze ook de configuratiesleutel en de standaardwaarde, en ze toont de afstelwaarden die de installatie vastlegt, alleen-lezen. Voor normaal gebruik heb je er niets van nodig. Uitzetten verbergt alleen de pagina’s; er wordt niets uitgeschakeld.',
      target: 'settings/device.expert',
    },
    {
      id: 'units',
      kind: 'know',
      title: 'Eenheden',
      body: 'Er is geen eenhedenschakelaar: ovenbird toont temperaturen in °C, vermogen in W of kW, energie in kWh en debiet in l/min. Sensoren die °F of K melden worden bij binnenkomst naar °C omgerekend.',
    },
    {
      id: 'links',
      kind: 'see',
      title: 'De links op deze pagina',
      body: 'Onder de voorkeuren staan twee snelkoppelingen: de [Installatiegids](#/setup) en **Over deze installatie** ([Geavanceerd → Gezondheid](#/advanced/health)) met de versie, de verbindingen en de installatievelden.',
    },
  ],
  questions: [
    {
      id: 'gone',
      q: 'Mijn taal of thema was weg na het wissen van de browsergegevens.',
      a: 'Ze staan in de browser. Het wissen van de sitegegevens, of een privévenster, vergeet ze; stel ze hier opnieuw in.',
    },
  ],
  related: ['settings', 'advanced', 'settings/installation'],
  aliases: ['taal', 'language', 'thema', 'donkere modus', 'expert', 'eenheden', 'units', 'browser'],
};
