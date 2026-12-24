import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/house-curve',
  title: 'Huiscurve',
  lead: 'De huiscurve leert hoeveel warmte je huis verliest en hoe je vloer die afgeeft, en stelt daaruit de watertemperatuur voor bij elke buitentemperatuur. Ze stelt alleen voor: er verandert niets totdat je goedkeurt, en terugdraaien kan altijd.',
  art: 'settings',
  sections: [
    {
      id: 'card',
      kind: 'know',
      title: 'Wat de huiscurve is',
      body: 'De stookcurve is een vaste lijn die jij instelt. De kamercorrectie reageert pas als de kamer is afgedwaald. De huiscurve werkt van de andere kant: ze leert van elke dag, ook van dagen waarop een andere regelaar de pomp bediende (Shadow), hoeveel warmte het huis bij elke buitentemperatuur nodig heeft en hoe warm het water moet zijn om die door de vloer te laten afgeven. Ze gebruikt de weersvoorspelling om vooruit te kijken, omdat een vloer langzaam reageert.\n\nZe kan niet ontsporen: ze blijft binnen een paar kelvin van je stookcurve en komt nooit buiten de veiligheidsgrenzen. Zie [Inzichten → Huiscurve](#/insights/house-curve) voor elk onderdeel.',
      target: 'settings/house-curve.card',
    },
    {
      id: 'mode',
      kind: 'do',
      title: 'Kies de stand',
      body: 'Drie standen, opgeslagen zoals elke instelling:',
      steps: [
        '**Uit**: de huiscurve wordt niet gebruikt. De stookcurve beslist, zoals eerder.',
        '**Alleen adviseren**: de huiscurve wordt berekend en bij elke beslissing getoond ("de huiscurve zou 30,2 °C vragen"), maar de stookcurve beslist nog. Gebruik dit een paar dagen om te vergelijken.',
        '**Aan**: de goedgekeurde huiscurve bepaalt de watertemperatuur, binnen de grenzen. Zet haar pas aan nadat je in de adviesstand hebt vergeleken.',
      ],
      target: 'settings/house-curve.mode',
    },
    {
      id: 'candidate',
      kind: 'see',
      title: 'De curve in gebruik en de kandidaat',
      body: 'Elke nacht berekent ovenbird een **kandidaat** uit de laatste 60 dagen. De kaart toont die in gewone woorden ("je huis verliest 320 W per graad"), uit hoeveel dagen en welk temperatuurbereik ze is geleerd, hoe onzeker ze is bij −10 °C, hoe de watertemperaturen over de laatste 7 dagen zouden zijn uitgekomen ten opzichte van wat de kamer op temperatuur hield, en het effect bij −10, 0 en 10 °C buiten.\n\nBadges zeggen waar elke waarde vandaan komt: een **beginwaarde uit de analyse**, **geleerd terwijl een andere regelaar regelde** of **geleerd uit het eigen regelen van ovenbird**. Een kandidaat is pas **klaar om goed te keuren** met genoeg dagen over een breed genoeg bereik en een geloofwaardige vloerwaarde.',
      target: 'settings/house-curve.candidate',
    },
    {
      id: 'reasons',
      kind: 'see',
      title: 'Waarom er niets wordt aangeboden of gebruikt',
      body: 'Dit deel somt op wat de huiscurve tegenhoudt: nog te weinig dagen, alle dagen ongeveer even koud, een vloerwaarde die nog niet geloofwaardig is, een te oude voorspelling (dan wordt de gemeten buitentemperatuur gebruikt), goedgekeurde waarden buiten het bereik of een onbekende kamerwens. De meeste lossen zichzelf op naarmate ovenbird dagen verzamelt.',
      target: 'settings/house-curve.reasons',
    },
    {
      id: 'approve',
      kind: 'do',
      title: 'Goedkeuren, terugdraaien, opnieuw berekenen',
      body: 'Alleen een beheerder kan deze knoppen gebruiken; met de rol lezen of bedienen zie je ze wel, maar kun je ze niet indrukken.',
      steps: [
        '**Goedkeuren** toont wat verandert (de watertemperatuur bij −10, 0 en 10 °C) en vraagt om bevestiging. De kandidaat wordt de huiscurve in gebruik; de eerdere waarden blijven bewaard.',
        '**Terugdraaien** gaat na een bevestiging terug naar de vorige goedgekeurde waarden.',
        '**Nu opnieuw berekenen** vraagt om een nieuwe berekening in plaats van op de nacht te wachten. Dat kan eens per tien minuten.',
      ],
      target: 'settings/house-curve.approve',
    },
    {
      id: 'limits',
      kind: 'know',
      title: 'Grenzen',
      body: 'Onder **Grenzen**: hoe ver de huiscurve van de stookcurve mag afwijken (standaard 3 K) en hoe groot de kamercorrectie mag worden zolang de huiscurve in gebruik is (1,5 K). De zonvoorspelling gebruiken is vergrendeld totdat die de evaluatie heeft gehaald.',
    },
  ],
  questions: [
    {
      id: 'safe',
      q: 'Kan ze mijn huis koud of mijn vloer te warm maken?',
      a: 'De huiscurve is beperkt tot een paar kelvin rond je stookcurve en wordt begrensd door de veiligheidsgrenzen en de maximale aanvoertemperatuur. De kamercorrectie werkt er nog steeds bovenop.',
    },
    {
      id: 'stuck',
      q: 'De kandidaat is dagenlang niet klaar. Waarom?',
      a: 'Ze heeft 20 bruikbare dagen nodig met minstens 6 K spreiding in buitentemperatuur. Een zachte periode geeft dagen die allemaal ongeveer even warm zijn; de koudere dagen komen nog. Het deel met redenen zegt wat er ontbreekt.',
    },
  ],
  related: ['settings/curve', 'insights/house-curve', 'settings/room'],
};
