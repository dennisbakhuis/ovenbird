import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings',
  title: 'Instellingen',
  lead: 'Alles wat ovenbird aan je verwarming mag veranderen, op één plek. Elke wijziging wordt gecontroleerd en doorgerekend voordat ze ingaat, en elke eerdere versie kun je terugzetten.',
  art: 'settings',
  sections: [
    {
      id: 'cards',
      kind: 'see',
      title: 'De kaarten van het overzicht',
      body: 'Elke kaart toont de huidige waarde van één onderdeel: de [[heating-curve|stooklijn]] bij drie buitentemperaturen, je comforttemperatuur met de kamer nu, het pompvermogen, de grenzen, de stille tijdvakken, de houtkachelmodus, het soort verwarming, het weer en de [[config-version|configuratieversie]].\n\nEen gekleurde stip betekent dat er in dat onderdeel niet-opgeslagen wijzigingen zijn. Klik op een kaart om het te openen.',
      target: 'settings.cards',
    },
    {
      id: 'search',
      kind: 'do',
      title: 'Instellingen zoeken',
      body: 'Het zoekvak bovenaan het overzicht vindt een instelling op haar naam, haar uitleg, haar onderdeel of een synoniem (probeer **afwezig**, **stil** of **stooklijn**). Een resultaat opent de instelling in haar onderdeel en markeert hem. Staat de instelling er alleen onder een voorwaarde, dan zegt het resultaat dat.',
      target: 'settings.search',
    },
    {
      id: 'switched',
      kind: 'see',
      title: 'Wat staat aan',
      body: 'Een lijst van alle functies met hun stand: **Aan**, **Uit**, **Schaduw** of **Nu actief**. De lijst is alleen-lezen; elke regel opent de schakelaar in zijn onderdeel.',
      target: 'settings.switched',
    },
    {
      id: 'quick',
      kind: 'do',
      title: 'Snel opslaan en ongedaan maken',
      body: 'Een paar alledaagse instellingen slaan zichzelf even na je wijziging op: de comforttemperatuur, de standaardwaarden van boost en afwezig, de zomerdrempel, de stille tijdvakken, de schakelaar van de houtkachel en de voorkeuren voor meldingen. Een bericht zegt **Opslaan over … s**, daarna **Opgeslagen**, met **Ongedaan maken**. Elke snelle opslag is nog steeds een versie die je kunt terugdraaien.\n\nEen snelle opslag wacht in plaats daarvan als niet-opgeslagen wijziging als je niet als beheerder bent ingelogd, er andere wijzigingen wachten, de instelling vergrendeld is of de waarde buiten het gebruikelijke bereik valt. De opmerking onder het veld zegt waarom.',
    },
    {
      id: 'change',
      kind: 'do',
      title: 'Niet-opgeslagen wijzigingen en opslaan',
      body: 'De meeste instellingen gaan niet meteen in. Ze verzamelen zich als [[draft|niet-opgeslagen wijzigingen]] in deze browser, en een balk onderaan laat zien hoeveel het er zijn en of ze door de controles komen.',
      steps: [
        'Open een onderdeel: in de lijst links, of met de keuzelijst bovenaan op een telefoon.',
        'Wijzig een waarde. Een stip markeert hem; de pijl voor ongedaan maken zet hem terug.',
        '**Controleren en toepassen** in de balk onderaan controleert je wijzigingen en bewaart ze. **Weggooien** gooit ze weg.',
      ],
    },
    {
      id: 'preview',
      kind: 'know',
      title: 'Wat je bij het controleren ziet',
      body: 'Voordat er iets wordt bewaard, wordt je wijziging [[preview|doorgerekend]]: de beslissing van dit moment met de huidige instellingen en met de jouwe, en een terugblik op de afgelopen 24 uur met de jouwe.\n\nProblemen blokkeren het toepassen; waarschuwingen moet je aanvinken. De terugblik is een open lus: hij laat zien hoe de [[setpoint|aanvoertemperatuur]] was afgeweken, niet hoe warm het huis was geweest.',
    },
    {
      id: 'apply',
      kind: 'know',
      title: 'Wanneer een wijziging ingaat',
      body: '**Toepassen** bewaart een nieuwe versie. De regelaar neemt haar over tussen twee beslissingen, binnen ongeveer een minuut. Wat hij geleerd heeft blijft behouden, dus de watertemperatuur verandert in haar gewone stappen, nooit met een sprong.\n\nToch niet goed? Draai het terug bij [Data & back-up](#/settings/data).',
    },
    {
      id: 'locked',
      kind: 'know',
      title: 'Vastgezette instellingen',
      body: 'Een slotje betekent dat de waarde uit de installatie komt: een omgevingsvariabele of het opties-bestand. Je ziet hem wel, maar je kunt hem hier niet wijzigen. De kaart Versies en back-up telt deze instellingen; dat onderdeel noemt ze allemaal, met hun variabele.',
      target: 'settings.locked',
    },
    {
      id: 'expert',
      kind: 'know',
      title: 'Expertweergave',
      body: 'Een schakelaar onder **Dit apparaat** die alleen op dit apparaat wordt onthouden. Hij toont de pagina’s van [Geavanceerd](#/advanced), de tabbladen Opdrachten en Logboek van Status, en onder elke instelling de sleutel en de standaardwaarde. Instellingen die de installatie vastlegt, worden dan ook getoond.',
      target: 'settings.expert',
    },
    {
      id: 'reset',
      kind: 'know',
      title: 'Als de opgeslagen instellingen kwijt zijn',
      body: 'Zijn de opgeslagen instellingen weg of beschadigd, dan start ovenbird met de standaardwaarden van de installatie in [[shadow|Schaduw]]: hij beslist, maar stuurt niets. Een gele melding vraagt je de instellingen na te lopen en op **Bevestigen** te klikken. Pas dan gaat hij terug naar zijn gewone modus.',
    },
  ],
  questions: [
    {
      id: 'safe',
      q: 'Kan ik veilig iets uitproberen?',
      a: 'Ja. Er gaat niets naar de warmtepomp totdat je toepast, behalve de instellingen die snel opslaan en een **Ongedaan maken** hebben. Je ziet eerst het effect, de service bewaakt harde grenzen, en elke versie kun je terugdraaien.',
    },
    {
      id: 'undo',
      q: 'Hoe maak ik een toegepaste wijziging ongedaan?',
      a: 'Bij een snelle opslag druk je direct erna op **Ongedaan maken** in het bericht. Later open je [Data & back-up](#/settings/data) en klik bij de versie daarvoor op **Deze versie herstellen**. Dat bewaart een nieuwe versie met de oude waarden.',
    },
    {
      id: 'default',
      q: 'Hoe zet ik een instelling terug naar de standaard?',
      a: 'Klik op het **?** ernaast. Daar staat de standaardwaarde of de waarde van de voorinstelling en, als jouw waarde afwijkt, een knop **Terug naar standaard** of **Terug naar voorinstelling**. Dat is een niet-opgeslagen wijziging totdat je toepast.',
    },
    {
      id: 'busy',
      q: 'Waarom staat er “Te veel wijzigingen kort na elkaar”?',
      a: 'De service accepteert één keer toepassen per minuut en hooguit 30 keer per dag. Wacht een minuut en probeer het opnieuw, of morgen als de daggrens van 30 wijzigingen is bereikt.',
    },
  ],
  related: ['settings/curve', 'settings/room', 'data'],
};
