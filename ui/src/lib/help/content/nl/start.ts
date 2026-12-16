import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'start',
  title: 'Begin hier',
  lead: 'Wat ovenbird met je warmtepomp doet, wie de pomp nu aanstuurt, wat er gebeurt als ovenbird stopt, en waar je eerst kijkt.',
  art: 'welcome',
  sections: [
    {
      id: 'what',
      kind: 'know',
      title: 'Wat ovenbird doet',
      body: 'Elke minuut rekent ovenbird één getal uit: de watertemperatuur voor de pomp, de [[setpoint|aanvoertemperatuur]]. Hij begint bij de [[heating-curve|stooklijn]] voor de buitentemperatuur en telt er [[room-feedback|ruimtecorrectie]] bij op als de kamer kouder of warmer is dan je comforttemperatuur.\n\novenbird stuurt dat getal via [[heishamon|HeishaMon]] en controleert of de pomp het overnam. Wanneer de pomp start en stopt, beslist ze nog steeds zelf.',
    },
    {
      id: 'modes',
      kind: 'know',
      title: 'De standen',
      body: '- **Automatisch**: ovenbird leest de pomp, beslist en stuurt ([[auto-mode|automatisch]]).\n- **Schaduw**: hij leest en beslist elke minuut maar stuurt nooit ([[shadow|Schaduw]]). De pomp draait dan op haar eigen instellingen of op een andere regelaar.\n- **Uitgezet**: ovenbird stuurt niets tot je hem aanzet; hij blijft lezen en beslissen.\n- **Uit**: hij beslist en stuurt niets.\n\nDe modusknop in de bovenbalk opent het venster met de details.',
    },
    {
      id: 'who',
      kind: 'see',
      title: 'Wie stuurt de pomp',
      body: 'De regel onder de statusbalk zegt in één zin wat ovenbird nu doet, bijvoorbeeld "ovenbird stuurt de warmtepomp aan", "ovenbird kijkt alleen mee; een andere regelaar stuurt de pomp" of "ovenbird wacht tot 18:25". Hij volgt wat er echt gebeurt, niet alleen de modus ([[control-state|wie stuurt de pomp]]).\n\nStuurt ovenbird niet, dan zie je **ovenbird vraagt** (de waarde van ovenbird) naast **pomp gebruikt** (waar de pomp op draait).',
    },
    {
      id: 'stops',
      kind: 'know',
      title: 'Als ovenbird stopt',
      body: 'De pomp houdt de laatste watertemperatuur die ze kreeg en verwarmt daarop door: ze gaat niet uit. Alleen het bijsturen stopt: geen aanpassingen voor het weer of de kamer tot ovenbird weer draait.\n\nNa een herstart stuurt ovenbird niets tot er verse gegevens van de pomp zijn, en gaat hij verder met wat hij geleerd had. Een veiligheidsregel op HeishaMon zelf kan de watertemperatuur binnen een veilige band houden terwijl ovenbird uit is; ovenbird maakt de regeltekst voor je onder [Geavanceerd → Gezondheid](#/advanced/health), in de kaart Vangnet (zet eerst de expertweergave aan).',
    },
    {
      id: 'first',
      kind: 'do',
      title: 'Waar je eerst kijkt',
      body: 'Begin op [Thuis](#/home). De regel bovenaan vat het huis samen: "Het huis is op temperatuur", "Aan het opwarmen" of "Aandacht nodig: …".\n\nIs er iets mis, dan geeft ovenbird een [[alarm]]. De statusbalk telt ze, en [Status](#/status) toont elk alarm, met wat ovenbird er nu aan doet en wat jij kunt doen. Nog niet ingesteld? De [Installatiegids](#/setup) loopt de controles een voor een met je door.',
    },
    {
      id: 'where',
      kind: 'see',
      title: 'Waar vind je wat',
      body: '- [Thuis](#/home): het huis nu, met snelle acties zoals Boost en Afwezig.\n- [Inzichten](#/insights): energie, de warmtepomp, het weer, het huis en **Waarom** de watertemperatuur is zoals ze is.\n- [Status](#/status): alarmen, de modus en zijn schakelaar, blokkades, opdrachten en logboek.\n- [Instellingen](#/settings): alles wat je kunt wijzigen. **Instellingen zoeken** bovenaan vindt een instelling op naam; **Wat staat aan** toont elke functie.\n- [Geavanceerd](#/advanced): Overstap, Schaduw, Naspelen, Signalen, Gezondheid en Data. Zichtbaar zolang de [[expert-view|expertweergave]] aan staat.\n- [Installatiegids](#/setup): de controles voordat ovenbird overneemt.',
    },
    {
      id: 'warmer',
      kind: 'do',
      title: 'Warmer of koeler',
      body: 'Tik op het doel op de kamerkaart van Thuis ("Doel 21,0 °C") om de comforttemperatuur in stappen van 0,1 °C te veranderen, of open [Instellingen → Comfort & afwezig](#/settings/comfort). Een wijziging gaat binnen ongeveer een minuut in, en elke eerdere versie kun je terugzetten.',
    },
  ],
  questions: [
    {
      id: 'notification',
      q: 'Krijg ik een melding als er iets mis is?',
      a: 'Ja, zodra je een kanaal instelt: Telegram of een notify-dienst van Home Assistant bij [Instellingen → Alarmen & meldingen](#/settings/alerts), of ntfy via de add-on-opties of de omgeving. Waarschuwingen en kritieke alarmen gaan standaard naar elk kanaal; dat wijzig je bij Alarmen & meldingen, waar **Test sturen** ook laat zien dat er een bericht aankomt. Zonder kanaal zie je alarmen alleen in de app: in de statusbalk, op Thuis en bij [Status](#/status).',
    },
    {
      id: 'fallback',
      q: 'Is er een terugval als ovenbird of het netwerk uitvalt?',
      a: 'De pomp houdt de laatste watertemperatuur die ze kreeg, dus het huis blijft verwarmd, alleen zonder bijsturing. Daarbovenop kan een regel op HeishaMon de pomp binnen de [[envelope|veiligheidsband]] houden terwijl ovenbird uitligt. ovenbird maakt de regeltekst voor je onder [Geavanceerd → Gezondheid](#/advanced/health), in de kaart Vangnet (zet eerst de expertweergave aan); je plakt hem op het bord. Zolang ovenbird draait, blijft elke aanvoertemperatuur binnen die band.',
    },
    {
      id: 'home-assistant',
      q: 'Wat gebeurt er als Home Assistant herstart?',
      a: 'ovenbird draait door: het is een aparte service die via HeishaMon met de pomp praat. De kamersensor leest hij uit Home Assistant; zonder die sensor regelt hij op de stooklijn en laat hij een opgebouwde correctie die verwarmt in 24 uur afzwakken.',
    },
    {
      id: 'try',
      q: 'Kan ik ovenbird proberen zonder dat hij de pomp aanstuurt?',
      a: 'Ja, daar is [[shadow|Schaduw]] voor. ovenbird beslist elke minuut naast je huidige regelaar, zoals Node-RED, zonder iets te schrijven. Op [Inzichten → Waarom](#/insights/why) zie je wat ovenbird vraagt naast wat de pomp gebruikt.',
    },
  ],
  related: ['switching', 'home', 'status', 'settings', 'advanced'],
  aliases: [
    'wie stuurt',
    'who controls',
    'melding',
    'notificatie',
    'notification',
    'beginnen',
    'overzicht',
    'navigatie',
    'waar vind ik',
  ],
};
