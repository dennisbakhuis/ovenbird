import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'pump-power',
  title: 'Pompstroom en het wandpaneel',
  lead: 'Wie de pomp heeft uitgezet, waarom ovenbird een pomp die aan het wandpaneel uit staat met rust laat, wanneer ovenbird hem zelf uitzet en hoe hij weer aangaat.',
  art: 'pump',
  sections: [
    {
      id: 'who',
      kind: 'know',
      title: 'Twee manieren waarop de pomp uit kan staan',
      body: '- **Uit aan het wandpaneel** (of door een andere regeling): ovenbird deed het niet. Hij rekent het hele systeem als uit, stuurt niets en wacht. Status toont **Pomp uit aan het paneel**.\n- **Uit door ovenbird**: je hebt een uitschakelregel aangezet (houtkachel, zomer of het tijdschema) en ovenbird vroeg de pomp zelf uit. De schermen zeggen **ovenbird heeft de pomp uitgezet** en noemen de reden.\n\novenbird noemt een uit-stand alleen de zijne nadat de pomp heeft teruggemeld dat hij uit ging na ovenbirds commando, en hij onthoudt dat over een herstart heen. Elke andere uit-stand, ook vlak ervoor of terwijl een commando wacht, is die van het paneel.',
      target: 'pump-power.who',
    },
    {
      id: 'panel',
      kind: 'know',
      title: 'Het wandpaneel is de algemene voorrangsregel',
      body: 'Altijd aan, zonder instelling: staat de pomp uit en veroorzaakte ovenbird dat niet, dan stuurt ovenbird **geen enkel commando**. De geleerde ruimtecorrectie en de houtkacheldetectie blijven waar ze zijn, en een eigen episode van ovenbird die de pomp nog niet had uitgezet wordt laten vallen. Lezen en vastleggen gaan door. Meldt de pomp zich weer aan, dan gaat de regeling verder; de startramp geldt voor de eerste compressorstart zoals altijd.\n\nDe pomp houdt zijn eigen vorstbeveiliging zolang hij stroom heeft, ook als hij aan het paneel uit staat, dus een pomp die uit staat bevriest niet vanzelf; ovenbird hoeft daarvoor niets te doen.',
      target: 'pump-power.panel',
    },
    {
      id: 'when',
      kind: 'know',
      title: 'Wanneer ovenbird de pomp uitzet',
      body: 'Nooit, tenzij je het aanzette: elke oorzaak is opt-in.\n\n- **Houtkachel** (Instellingen → Houtkachel): tijdens een houtkacheleisode, terwijl de kamerwaarde betrouwbaar is en op of boven de uitschakeldrempel zit.\n- **Zomer** (Instellingen → Comfort): zolang de zomerschakelaar aan staat. Daarvoor is geen kamerwaarde nodig.\n- **Tijdschema**: zolang een regel van het schema die de pomp uitzet van kracht is.\n\nDe drempels zijn absoluut (vaste kamertemperaturen) of relatief aan het geldende kamerdoel. Gelden meerdere oorzaken tegelijk, dan is er één eigenaar van de uit-stand: eerst het schema, dan zomer, dan de houtkachel; de uit-stand wordt overgedragen zonder de pomp er tussendoor aan te zetten, en de episode eindigt pas als geen oorzaak hem meer vasthoudt. Een schemaregel die de pomp aanzet beëindigt alleen de eigen uit-stand van het schema, nooit een die zomer, de kachel of het paneel veroorzaakte.',
      target: 'pump-power.when',
    },
    {
      id: 'rules',
      kind: 'know',
      title: 'Wanneer hij niet uitzet',
      body: 'ovenbird zet de pomp niet uit tijdens een ontdooicyclus of een run voor warm water, zolang de compressor nog binnen zijn minimale looptijd zit, of zolang de stroomstand van de pomp onbekend is. Een schakeling (aan of uit) wacht ook op zijn minimale tijd: **Kortste tijd aan** nadat de pomp voor het laatst aanging en **Kortste tijd uit** nadat hij ovenbirds uit-stand bevestigde, zodat hij niet heen en weer schakelt. In [[shadow|Schaduw]] legt hij alleen vast dat hij zou schakelen, en eist hij de uit-stand van de pomp nooit als de zijne op.',
      without: {
        hotWater: {
          body: 'ovenbird zet de pomp niet uit tijdens een ontdooicyclus, terwijl de pomp elders bezig is, zolang de compressor nog binnen zijn minimale looptijd zit, of zolang de stroomstand van de pomp onbekend is. Een schakeling (aan of uit) wacht ook op zijn minimale tijd: **Kortste tijd aan** nadat de pomp voor het laatst aanging en **Kortste tijd uit** nadat hij ovenbirds uit-stand bevestigde, zodat hij niet heen en weer schakelt. In [[shadow|Schaduw]] legt hij alleen vast dat hij zou schakelen, en eist hij de uit-stand van de pomp nooit als de zijne op.',
        },
      },
    },
    {
      id: 'on-again',
      kind: 'do',
      title: 'Weer aanzetten',
      body: 'Heeft **ovenbird** de pomp uitgezet, dan zet hij hem zelf weer aan als de oorzaak eindigt: de houtkacheleisode of de zomerperiode is voorbij, de geplande uit-periode eindigt, de kamer zakt onder de inschakeldrempel of verliest zijn betrouwbaarheid, of de oorzaak is niet meer ingesteld.\n\nStaat de pomp **aan het wandpaneel** uit, zet hem daar aan. ovenbird heeft geen knop die het paneel overrulet: hij wacht en gaat zelf verder zodra de pomp zich weer aanmeldt.',
      steps: [
        'Kijk bij Thuis of Status: wie zette de pomp uit, ovenbird (met reden) of het paneel?',
        'Paneel: druk op de aan/uit-toets van het wandpaneel. ovenbird gaat verder zodra de pomp zich weer aanmeldt.',
        'ovenbird: beëindig de oorzaak (stop de houtkacheleisode, zet de zomermodus uit, of wacht op het schema), of zet de regel in de instellingen uit.',
      ],
      target: 'pump-power.on-again',
    },
    {
      id: 'override',
      kind: 'know',
      title: 'Als je hem aan het paneel aanzet tijdens ovenbirds uit-stand',
      body: 'Het paneel blijft de baas. Zet je de pomp aan de wand aan tijdens een uit-periode van ovenbird, dan laat ovenbird hem aan tot die uit-periode eindigt (de houtkacheleisode of zomerperiode is voorbij, of de oorzaak is niet meer ingesteld). Zolang spelen de drempel of de betrouwbaarheid van de kamer geen rol meer. Een latere uit-stand aan het paneel is weer die van het paneel.',
      target: 'pump-power.override',
    },
    {
      id: 'stays-off',
      kind: 'know',
      title: 'Als ovenbird stopt terwijl hij de pomp uit heeft',
      body: 'Zet je ovenbird op **Uit**, pauzeer je hem of stop je de service terwijl ovenbird de pomp uit heeft, dan gaat er geen stroomcommando meer uit, dus de pomp **blijft uit** tot ovenbird weer regelt of jij hem aan het wandpaneel aanzet. De schermen waarschuwen hiervoor met “ovenbird heeft de pomp uitgezet; hij blijft hierna uit.”\n\nNa een foutreset kan de pomp uitgeschakeld terugkomen (de reset herstart de regelaar van de pomp). ovenbird behandelt dat als uit aan het paneel en laat hem uit: zet hem aan het paneel aan.',
      target: 'pump-power.stays-off',
    },
  ],
  questions: [
    {
      id: 'frost',
      q: 'Bevriest de pomp als hij uit staat?',
      a: 'Niet vanzelf: de pomp draait zijn eigen vorstbeveiliging zolang hij stroom heeft, ook als hij aan het paneel uit staat of door ovenbird is uitgezet. Een pomp waarvan je de stroom op de groep afsluit heeft geen bescherming.',
    },
    {
      id: 'schedule',
      q: 'Mijn schema zet de pomp uit maar nooit aan.',
      a: 'Een regel die de pomp uitzet zonder bijbehorende regel die hem aanzet houdt de pomp uit tot het schema verandert. ovenbird waarschuwt hiervoor als je de instellingen controleert. Voeg een regel toe die de pomp aanzet.',
    },
  ],
  related: ['settings/stove', 'summer', 'settings/schedule', 'status', 'home'],
  aliases: [
    'uitzetten',
    'uitschakelen',
    'paneel',
    'wandpaneel',
    'uit aan het paneel',
    'pompstroom',
    'aan uit',
  ],
};
