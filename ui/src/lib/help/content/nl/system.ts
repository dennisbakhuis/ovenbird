import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'system',
  title: 'Geavanceerd: gezondheid',
  lead: 'Of de verbindingen van ovenbird gezond zijn, of meldingen je bereiken, het vangnet en de gegevens van de installatie. De regelmodus en de schakelaar staan bij Status.',
  art: 'system',
  sections: [
    {
      id: 'health',
      kind: 'see',
      title: 'Status',
      body: 'Eén tegel per onderdeel: [[mqtt|MQTT]], de berichtenserver; [[heishamon|HeishaMon]], het printje op de pomp, met zijn laatste hartslag; Home Assistant ([[ha-link|koppeling met Home Assistant]]); de opslag van de geschiedenis; de alarmen, met het ernstigste; en de weersverwachting. Groen is goed; **uitgeschakeld** betekent niet ingesteld.\n\nDaaronder: de versie van de service, de API-versie, en of hij live en gereed is.',
      target: 'system.health',
    },
    {
      id: 'notifications',
      kind: 'see',
      title: 'Meldingen',
      body: 'Of waarschuwingen op je telefoon aankomen als er geen pagina openstaat. Elk kanaal dat is ingesteld krijgt een eigen regel: **ntfy**, **Telegram** of **Home Assistant**. Een regel zegt of het kanaal werkt, nog niet is getest of mislukt, en waarom. Waarschuwingen en kritieke alarmen gaan naar elk kanaal.\n\nMet **Test sturen** controleer je of een bericht aankomt. De test gaat naar elk kanaal en toont per kanaal de uitkomst. Telegram en Home Assistant stel je in bij [Alarmen & meldingen](#/settings/alerts). ntfy stel je in bij de add-on-opties of de omgeving.\n\nDe **waakhond-ping** is optioneel. Hij belt elke paar minuten een dienst buiten je huis; stoppen de pings, dan waarschuwt die dienst je dat ovenbird zelf gestopt is. Waarschuwingen werken ook zonder.',
      target: 'system.notifications',
    },
    {
      id: 'safety',
      kind: 'know',
      title: 'Vangnet',
      body: 'Als ovenbird stopt, houdt een kleine [[envelope|veiligheidsregel]] op de HeishaMon de watertemperatuur binnen een veilige band. ovenbird kan die regel niet zien en toont wat hij weet: **Niet opgegeven**, **Opgegeven** (de installateur zegt dat hij er is), **Vastgelegd** (de pomp werd zonder ovenbird terug de band in gezet; een beheerder moet dit nog bevestigen op het tabblad Overstap) of **Bewezen** (een beheerder heeft het bevestigd). Daaronder: de band van nu en de eigen grenzen van ovenbird. **Regel voor de HeishaMon** bevat de regeltekst om op de HeishaMon te plakken; die volgt deze grenzen, dus vervang hem daar nadat je ze hebt gewijzigd.',
      target: 'system.safety',
    },
    {
      id: 'about',
      kind: 'know',
      title: 'Over deze installatie',
      body: 'Versie, de klok en tijdzone van de service, hoe lang hij draait en hoe vaak hij startte. **Meer over deze installatie** toont de regellus, de verbindingen en het setpointregister. **Diagnose downloaden** bewaart een bundel voor een probleemmelding, zonder wachtwoorden of tokens; alleen een beheerder kan hem downloaden.',
      target: 'system.about',
    },
  ],
  questions: [
    {
      id: 'offline',
      q: 'HeishaMon is offline. Wat nu?',
      a: 'ovenbird krijgt geen verse gegevens van de pomp en stuurt niets. Kijk of HeishaMon stroom en wifi heeft. De pomp draait door op zijn laatste instellingen.',
    },
    {
      id: 'ready',
      q: 'Bij Gereed staat nee. Is er iets kapot?',
      a: 'De service draait, maar niet alles is in orde: meestal speelt er een kritiek alarm of ligt een nodige verbinding eruit. Zie [Status](#/status) en de tegels hierboven.',
    },
    {
      id: 'alerts',
      q: "Hoe weet ik dat een alarm 's nachts bij mij aankomt?",
      a: "Kijk bij **Meldingen**: daar hoort te staan dat de waarschuwingen werken, met elk kanaal in orde. Stuur na elke wijziging een test. Zonder meldingen staat een alarm alleen op deze pagina's.",
    },
  ],
  related: ['system/signals', 'system/shadow', 'system/trial', 'activity'],
};
