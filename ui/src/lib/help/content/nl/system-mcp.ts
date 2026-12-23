import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'system/mcp',
  title: 'AI-assistent (MCP)',
  lead: 'Laat een AI-assistent als Claude vragen over je warmtepomp beantwoorden en, als je dat toestaat, er ook iets mee doen, met een eigen sleutel.',
  art: 'system',
  sections: [
    {
      id: 'what',
      kind: 'know',
      title: 'Wat het is',
      body: '[[mcp|MCP]] (Model Context Protocol) is de gangbare manier waarop een assistent tools gebruikt. ovenbird heeft een klein programma, `ovenbird-mcp`, dat op de computer van de assistent draait en de API van ovenbird omzet in tools: “wat doet de warmtepomp nu?”, “waarom veranderde het setpoint?”, “hoeveel energie gebruikte hij vorige maand?”. Het programma bewaart zelf geen gegevens; elk antwoord komt van ovenbird, via een [[api-key|API-sleutel]].\n\nHet heeft uv nodig op die computer en werkt met Claude Code, Claude Desktop en andere clients die een lokaal programma kunnen starten.',
      target: 'system/mcp.what',
    },
    {
      id: 'can',
      kind: 'see',
      title: 'Wat de assistent kan doen',
      body: '**Vragen** (elke sleutel): de status nu (modus, temperaturen, setpoints, compressor, pompstroom, blokkades, houtkachel, alarmen), de laatste beslissing en haar reden, beslissingen over een periode, gekozen signalen over een periode, alarmen en blokkades, energie per dag en per maand, jaar of stookseizoen, de komende wijzigingen van het tijdschema, de stand van boost, afwezig en elke functie, en welke rol de assistent heeft.\n\n**Acties** (alleen met een bedien-sleutel en `OVENBIRD_MCP_ACTIONS=on`): een boost starten of stoppen, afwezig instellen of wissen, de regeling pauzeren of hervatten, en de houtkachelmodus starten of beëindigen. Elke actie vertelt de assistent dat ze de echte warmtepomp wijzigt en eerst met jou bevestigd moet worden.\n\nDe tools staan op de tab AI-assistent, gegenereerd uit het programma zelf, dus de lijst is altijd wat het programma aanbiedt.',
      target: 'system/mcp.can',
    },
    {
      id: 'cannot',
      kind: 'know',
      title: 'Wat het niet kan',
      body: 'Er zijn geen tools voor de instellingen, de eigen instellingen van de pomp, de verbindingen, sleutels, de regeling teruggeven of iets anders voor de beheerder, en de sleutel zou het ook niet kunnen: een sleutel is nooit beheerder. Antwoorden zijn ingekort voor een taalmodel (geen ruwe beslissingsrecords, notities kort afgekapt, geschiedenis uitgedund tot een puntenbudget).',
    },
    {
      id: 'key',
      kind: 'do',
      title: 'Een sleutel voor de assistent maken',
      body: 'Kies op de tab AI-assistent wat de assistent mag: **vragen beantwoorden** (een leessleutel, het veiligst) of **ook handelen** (een bedien-sleutel). Maak de sleutel en kopieer de kant-en-klare installatie. De sleutel wordt één keer getoond, in de commando’s; ze verdwijnen als je **Ik heb hem bewaard** kiest of de pagina verlaat.\n\nGeef elke assistent een eigen sleutel, zodat je er een kunt intrekken zonder de rest te raken, en “laatst gebruikt” op de tab API-sleutels laat zien welke actief is. Gebruik ook met de login uit altijd een sleutel: die beperkt wat de assistent kan doen.',
      steps: [
        'Open de tab AI-assistent en kies lezen of bedienen.',
        'Kies **Sleutel maken en installatie tonen**.',
        'Kopieer het commando voor Claude Code of de configuratie voor Claude Desktop en bewaar het.',
      ],
      target: 'system/mcp.key',
    },
    {
      id: 'claude-code',
      kind: 'do',
      title: 'Instellen in Claude Code',
      body: 'Voer het getoonde commando uit in een terminal. Het ziet er zo uit, met jouw adres en sleutel ingevuld:\n\n`claude mcp add ovenbird --env OVENBIRD_URL=http://ovenbird.local:8080 --env OVENBIRD_TOKEN=<sleutel> -- uvx --from "git+https://github.com/dennisbakhuis/ovenbird#subdirectory=packages/mcp" ovenbird-mcp`\n\nOm de acties toe te staan krijgt het commando ook `--env OVENBIRD_MCP_ACTIONS=on` en gebruik je een bedien-sleutel. Het adres is dat van deze pagina; draait de assistent op een andere computer, zorg dan dat die dat adres kan bereiken.',
      target: 'system/mcp.claude-code',
    },
    {
      id: 'claude-desktop',
      kind: 'do',
      title: 'Instellen in Claude Desktop',
      body: 'Voeg het getoonde blok toe onder `mcpServers` in `claude_desktop_config.json` en start Claude Desktop opnieuw. Het draait `uvx` met hetzelfde programma en zet `OVENBIRD_URL` en `OVENBIRD_TOKEN` (en `OVENBIRD_MCP_ACTIONS` als acties aan staan) in `env`.',
      target: 'system/mcp.claude-desktop',
    },
    {
      id: 'env',
      kind: 'know',
      title: 'De instellingen van het programma',
      body: '- `OVENBIRD_URL`: verplicht. Waar ovenbird draait.\n- `OVENBIRD_TOKEN`: de API-sleutel.\n- `OVENBIRD_MCP_ACTIONS`: `on` registreert de actietools; standaard uit.\n- `OVENBIRD_MCP_TIMEOUT_S`: time-out van elk verzoek, standaard 15 seconden.\n\nHet programma stuurt de sleutel bij elk verzoek mee, logt hem nooit en toont hem nooit in een antwoord. Het weigert te starten als de sleutel via gewoon `http` naar een adres buiten je eigen netwerk zou gaan; gebruik `https` voor zo’n adres. Het volgt geen doorverwijzingen.',
      target: 'system/mcp.env',
    },
    {
      id: 'caution',
      kind: 'know',
      title: 'Onbetrouwbare tekst kan een assistent sturen',
      body: 'Wat de tools teruggeven komt ongewijzigd bij de assistent: sensornamen, alarmteksten, beslissingsnotities, namen van Home Assistant-entiteiten. Wie in Home Assistant een entiteit kan noemen of naar je broker kan publiceren, kan daar tekst neerzetten, en een assistent kan tekst als opdracht behandelen. Daarom krijgt de assistent een eigen sleutel met de laagste rol die volstaat:\n\n- een **leessleutel** kan niet handelen, wat de tekst ook zegt;\n- een **bedien-sleutel** kan alleen de dagelijkse bediening, en alleen als `OVENBIRD_MCP_ACTIONS=on`;\n- een sleutel is direct in te trekken als iets niet klopt.\n\nHoud acties uit tenzij je wilt dat de assistent handelt, en bevestig elke actie die hij voorstelt.',
      target: 'system/mcp.caution',
    },
    {
      id: 'errors',
      kind: 'know',
      title: 'Als een tool faalt',
      body: 'Een mislukking komt terug als bericht dat de assistent kan lezen. 401: de sleutel ontbreekt, is fout, verlopen of ingetrokken: maak een nieuwe. 403: de rol van de sleutel is te laag (vragen vragen lezen, acties bedienen). 429: een tijd buitengesloten. Een time-out of een onbereikbare service noemt het adres. Een 409 zoals “boost is uit” wordt doorgegeven in de woorden van ovenbird zelf. De tool “get access” vertelt de assistent welke rol hij heeft.',
    },
  ],
  questions: [
    {
      id: 'actions-off',
      q: 'De assistent zegt dat hij geen boost kan starten.',
      a: 'De actietools bestaan alleen als `OVENBIRD_MCP_ACTIONS=on` voor het programma is ingesteld, en ze vragen een bedien-sleutel. Maak een bedien-sleutel, voeg de instelling toe en start de assistent opnieuw.',
    },
    {
      id: 'safe',
      q: 'Is het veilig om een assistent toegang te geven?',
      a: 'Met een leessleutel kan hij alleen kijken. Bedenk wel dat hij je temperaturen en beslissingen kan lezen, en die laten zien wanneer het huis bewoond is. Met een bedien-sleutel en acties aan kan hij boost, afwezig, pauze en de houtkachel wijzigen, nooit de instellingen.',
    },
  ],
  related: ['system/api-keys', 'system/api', 'system/access'],
  aliases: ['mcp', 'ai', 'assistent', 'claude', 'llm', 'model context protocol', 'ovenbird-mcp'],
};
