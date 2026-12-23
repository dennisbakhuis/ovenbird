import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'system/api-keys',
  title: 'API-sleutels',
  lead: 'Met een sleutel kan een script, een dashboard of een AI-assistent ovenbird gebruiken zonder het beheerderswachtwoord. Elke sleutel heeft een eigen rol en kan direct worden ingetrokken.',
  art: 'system',
  sections: [
    {
      id: 'what',
      kind: 'know',
      title: 'Wat een sleutel is',
      body: 'Een [[api-key|API-sleutel]] is een lang, willekeurig geheim dat met `ovb_` begint. Een programma stuurt hem bij elk verzoek mee als [[bearer-token|bearer-token]]: `Authorization: Bearer ovb_…`. Hij heeft een naam, een rol (**lezen** of **bedienen**, nooit beheerder), een doel en eventueel een vervaldatum. Alleen een beheerder kan sleutels maken of intrekken, en beide komen in het auditlogboek.',
    },
    {
      id: 'create',
      kind: 'do',
      title: 'Een sleutel maken',
      body: 'Kies **Nieuwe sleutel** op de tab API-sleutels.\n\n- **Naam**: zodat je hem later herkent, bijvoorbeeld “Grafana” of “Laptop”. 1 tot 64 tekens, zonder spaties aan het begin of eind, en niet gelijk aan een andere sleutel die niet is ingetrokken, en zonder het woord “ from ” erin.\n- **Rol**: **lezen** bekijkt alles en wijzigt niets; **bedienen** kan ook pauzeren en hervatten, boost, afwezig, de houtkachel, een testmelding en replays. Kies de laagste rol die volstaat.\n- **Doel**: **API** of **AI-assistent**. Het verandert alleen de help die je ziet: een assistent krijgt kant-en-klare installatiecommando’s. De sleutel zelf werkt hetzelfde.\n- **Verloopt**: nooit, over 30 dagen, 90 dagen, een jaar, of een aantal dagen van 1 tot 3650.',
      steps: [
        'Kies **Nieuwe sleutel** en vul naam, rol, doel en vervaldatum in.',
        'Kies **Sleutel maken**.',
        'Kopieer het geheim dat verschijnt en bewaar het, kies dan **Ik heb hem bewaard**.',
      ],
    },
    {
      id: 'secret',
      kind: 'know',
      title: 'Het geheim wordt één keer getoond',
      body: 'ovenbird bewaart alleen een vingerafdruk (een SHA-256-hash) en de eerste 8 tekens, zodat je de sleutel in de lijst herkent. Het geheim zelf staat alleen in het antwoord op het maken en nergens anders: niet in de lijst, het auditlogboek, de export van instellingen of de diagnostiek. Een kwijtgeraakt geheim is niet terug te halen; trek de sleutel in en maak een nieuwe.\n\nBewaar het in een wachtwoordmanager of plak het direct in het programma dat het nodig heeft, en behandel het als een wachtwoord: wie het heeft kan alles wat de rol toestaat. Zet het niet in een webpagina, een gedeeld document of een repository.',
    },
    {
      id: 'list',
      kind: 'see',
      title: 'De lijst',
      body: 'Elke sleutel toont naam, rol, doel, de eerste tekens, zijn **status** (actief, verlopen of ingetrokken), wanneer en door wie hij is gemaakt, **laatst gebruikt** (het tijdstip en het adres waarvandaan) en wanneer hij verloopt. “Laatst gebruikt” wordt hooguit één keer per minuut bijgewerkt. Er bestaan er tegelijk hooguit 32 die niet zijn ingetrokken; een verlopen sleutel houdt zijn plek tot je hem intrekt. De nieuwste 100 ingetrokken sleutels blijven zichtbaar.',
    },
    {
      id: 'rotate',
      kind: 'do',
      title: 'Een sleutel vervangen (roteren)',
      body: 'Wissel een sleutel zonder onderbreking, bijvoorbeeld elke paar maanden of als hij mogelijk is uitgelekt:',
      steps: [
        'Maak een nieuwe sleutel met dezelfde rol en hetzelfde doel en een nieuwe naam (de oude naam is bezet tot de oude sleutel is ingetrokken).',
        'Zet het nieuwe geheim in het script of de assistent en controleer dat het werkt.',
        'Trek de oude sleutel in. Kijk eerst naar **laatst gebruikt**: verandert dat niet meer, dan gebruikt niets hem nog.',
      ],
    },
    {
      id: 'revoke',
      kind: 'do',
      title: 'Een sleutel intrekken',
      body: 'Kies **Intrekken** naast de sleutel en bevestig. Het werkt voordat het antwoord terugkomt: het volgende verzoek met de sleutel krijgt een weigering (401), en live verbindingen die ermee zijn geopend worden gesloten. Een ingetrokken sleutel is niet te herstellen; maak een nieuwe.',
    },
    {
      id: 'expiry',
      kind: 'know',
      title: 'Vervaldatum',
      body: 'Een verlopen sleutel wordt net als een ingetrokken sleutel geweigerd (401), maar blijft als **Verlopen** in de lijst staan en telt mee voor de 32 tot je hem intrekt. Een sleutel zonder vervaldatum werkt tot je hem intrekt. Een korte vervaldatum is een goede gewoonte voor een sleutel die je aan een tool geeft die je uitprobeert.',
    },
    {
      id: 'environment',
      kind: 'know',
      title: 'Tokens uit de omgeving',
      body: 'Waar ovenbird wordt gestart kunnen twee vaste tokens worden ingesteld: `OVENBIRD_READ_TOKEN` (lezen) en `OVENBIRD_OPERATE_TOKEN` (bedienen), elk minstens 32 tekens en anders dan de andere geheimen. Ze werken als sleutels, maar je kunt ze niet vanuit de app maken, intrekken of een vervaldatum geven: de pagina toont ze alleen-lezen met of ze zijn ingesteld. Sleutels uit de app verdienen de voorkeur omdat je ze stuk voor stuk kunt intrekken. De Home Assistant-app kan de tokens helemaal niet instellen.',
    },
    {
      id: 'login-off',
      kind: 'know',
      title: 'Sleutels met de login uit',
      body: 'Met de login uit is een verzoek zonder sleutel beheerder. Een verzoek met een geldige sleutel krijgt hooguit de rol van die sleutel, dus een sleutel beperkt degene die hem heeft nog steeds. Een foute, verlopen of ingetrokken sleutel krijgt 401 en telt mee voor de blokkade, nooit beheerderstoegang.',
    },
    {
      id: 'wrong',
      kind: 'know',
      title: 'Wanneer een sleutel wordt geweigerd',
      body: '- **401**: de sleutel is fout, verlopen of ingetrokken. Een typfout, een mee gekopieerde spatie of een ontbrekend `Bearer ` is de gewone oorzaak.\n- **403**: de sleutel is geldig maar de rol is te laag voor deze aanroep, bijvoorbeeld een leessleutel die een boost probeert te starten.\n- **429**: te veel foute pogingen vanaf die bron; wacht tot de blokkade verloopt.',
    },
  ],
  questions: [
    {
      id: 'lost',
      q: 'Ik ben het geheim van een sleutel kwijt.',
      a: 'Het kan niet opnieuw getoond worden. Trek de sleutel in en maak een nieuwe; die heeft een nieuw geheim.',
    },
    {
      id: 'admin-key',
      q: 'Kan ik een sleutel met beheerdersrechten maken?',
      a: 'Nee, bewust. Beheerdersacties (instellingen, pompinstellingen, de regeling teruggeven, sleutels) vragen iemand die inlogt, zodat een uitgelekte sleutel de configuratie nooit kan wijzigen.',
    },
    {
      id: 'many',
      q: 'Eén sleutel voor alles, of één per programma?',
      a: 'Eén per programma. Dan trek je er één in zonder de rest te raken, en “laatst gebruikt” laat zien welk programma nog aanroept.',
    },
  ],
  related: ['system/access', 'system/api', 'system/mcp'],
  aliases: [
    'api-sleutel',
    'api key',
    'token',
    'bearer',
    'geheim',
    'intrekken',
    'roteren',
    'vervaldatum',
    'ovb_',
  ],
};
