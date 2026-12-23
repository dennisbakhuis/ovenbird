import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/schedule',
  title: 'Tijdschema',
  lead: 'Laat het huis een weekritme volgen: ’s nachts een lagere kamertemperatuur, een stille pomp als je slaapt, of de pomp een paar uur uit.',
  art: 'settings',
  sections: [
    {
      id: 'week',
      kind: 'see',
      title: 'De week in één oogopslag',
      body: 'Zeven rijen, één per dag, elk met 24 uur. De bovenste baan is het **kamerdoel**: een warme balk met de temperatuur, warmer bij een hoger doel. Daaronder het **stilteniveau**, dan **pomp aan of uit** (een uitperiode is rood en zegt "uit") en de schakelaars voor houtkachelherkenning, zomerstand en dagverschuiving.\n\nEen **gearceerde** balk geldt alleen als de voorwaarden kloppen. Een lege baan betekent dat daar niets gepland is, dus geldt de instelling zoals je die hebt gekozen. De lijn is nu. Het overzicht volgt je wijzigingen meteen, nog voor je opslaat. Op een telefoon kies je een dag en zie je de tijdlijn ervan.',
      target: 'settings/schedule.entries',
    },
    {
      id: 'entries',
      kind: 'do',
      title: 'Regels',
      body: 'Een regel zegt wat er verandert, op welke dagen en hoe laat. Maximaal 16 regels.',
      steps: [
        '**Regel toevoegen** voegt er een toe. De kopieerknop dupliceert een regel, het kruisje verwijdert hem, met de schakelaar zet je hem uit zonder te verwijderen.',
        'Kies de dagen met de knopjes, of **werkdagen**, **weekend** en **elke dag**.',
        'Kies de **tijd**, in jouw tijdzone, en de **actie**: comforttemperatuur, verlaging, een eigen kamerdoel, een stilteniveau, de pomp aan of uit, of een functie aan of uit.',
        '**Alleen als…** beperkt de regel tot een koude of warme nacht, zie hieronder.',
        'Controleer en pas de wijzigingen toe zoals bij elke andere instelling.',
      ],
    },
    {
      id: 'state',
      kind: 'know',
      title: 'Wat een regel instelt, blijft gelden',
      body: 'Een regel gaat niet één keer af. Per soort instelling geldt de laatste regel die is ingegaan, tot de volgende ingaat. Een "verlaging om 23:00" geldt dus de hele nacht, ook van zondag naar maandag, en na een herstart van ovenbird of een stroomstoring komt het huis in de toestand die het schema voor dat moment beschrijft.\n\nTwee actieve regels van dezelfde soort mogen niet op dezelfde dag op hetzelfde tijdstip ingaan: de service weigert dat en markeert de regels.',
    },
    {
      id: 'precedence',
      kind: 'know',
      title: 'Wie wint',
      body: 'Voor het kamerdoel wint **afwezig** van **boost**, boost van het **schema**, en het schema van de gewone **comfort**temperatuur. Een houtkachelperiode en de zomerstand laten een gepland doel wachten; Home zegt dat ("wacht zolang de houtkachel brandt") en het schema pakt het weer op als ze voorbij zijn. De plancorrectie van de dagverschuiving komt nog steeds bovenop het geldende doel.\n\nVoor het stilteniveau geldt het strengste van een stiltevenster en een gepland niveau.',
    },
    {
      id: 'conditions',
      kind: 'know',
      title: 'Alleen als…',
      body: 'Met een voorwaarde geldt een regel "alleen zolang" die klopt: buiten boven of onder een temperatuur, kamer boven of onder een temperatuur. Klopt ze niet, dan wordt de regel overgeslagen en blijft de instelling van de regel ervoor gelden.\n\nDe voorwaarden worden gecontroleerd als de regel ingaat en daarna om de zoveel minuten (**Voorwaarden controleren elke**, standaard 30 min), met een kleine marge, zodat een temperatuur vlak bij de grens de regel niet heen en weer schakelt. Een kamervoorwaarde heeft een kamersensor nodig.',
    },
    {
      id: 'power',
      kind: 'know',
      title: 'De pomp op een schema uitzetten',
      body: 'Regels voor pomp aan of uit werken alleen met **Schema mag de pomp schakelen** aan. Ze volgen dezelfde veiligheidsregels als het uitzetten voor de houtkachel: minimale aan- en uittijden, niet uitzetten tijdens een ontdooicyclus.\n\nHet bedieningspaneel heeft voorrang. Staat de pomp aan het paneel uit, dan stuurt ovenbird niets; zet iemand hem tijdens een geplande uitperiode aan de muur weer aan, dan blijft hij aan tot die periode voorbij is. ovenbird zet alleen weer aan wat het zelf heeft uitgezet, een pomp die jij aan het paneel hebt uitgezet blijft dus uit.',
    },
    {
      id: 'clock',
      kind: 'know',
      title: 'Tijdzone en zomertijd',
      body: 'Tijden volgen de tijdzone bij Instellingen → Stille uren. Gaat de klok vooruit, dan gebeurt een regel op een tijd die niet bestaat (02:30) op de eerstvolgende geldige minuut (03:00); gaat de klok terug, dan gebeurt een regel in het herhaalde uur één keer, de eerste keer. Het weekoverzicht toont de klok aan de muur, dus de dag van de omschakeling ziet er hetzelfde uit als de andere.',
    },
  ],
  questions: [
    {
      id: 'nothing',
      q: 'Ik heb regels toegevoegd, maar er gebeurt niets.',
      a: 'Controleer of de schakelaar **Tijdschema** aan staat, of de regels aan staan en of de wijzigingen zijn toegepast. Regels voor de pomp hebben ook **Schema mag de pomp schakelen** nodig.',
    },
    {
      id: 'setback',
      q: 'Hoeveel verlaagt een nachtverlaging de temperatuur?',
      a: 'Met de instelling **Verlaging** (standaard 2 K) onder het comfortdoel. Elke verlagingsregel toont de temperatuur die eruit volgt. Wil je een andere waarde, gebruik dan een regel met een eigen kamerdoel.',
    },
  ],
  related: ['settings/room', 'settings/quiet', 'boost', 'away', 'pump-power'],
};
