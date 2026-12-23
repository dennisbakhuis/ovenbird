import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'system/api',
  title: 'De API',
  lead: 'Alles wat deze app toont en doet loopt via een gedocumenteerde HTTP-API. Scripts, dashboards en andere tools kunnen hem gebruiken met een API-sleutel.',
  art: 'system',
  sections: [
    {
      id: 'base',
      kind: 'see',
      title: 'Adres en versie',
      body: 'De API staat onder `api/v1/` op hetzelfde adres als deze pagina, bijvoorbeeld `http://ovenbird.local:8080/api/v1/snapshot`. Paden zijn relatief, dus het werkt achter een pad-voorvoegsel zoals Home Assistant ingress. Inhoud is JSON, tijden zijn ISO 8601 in UTC en leeftijden zijn in seconden. De versie in het pad verandert alleen bij een niet-compatibele wijziging.',
      target: 'system/api.base',
    },
    {
      id: 'auth',
      kind: 'do',
      title: 'Aanmelden met een sleutel',
      body: 'Maak een [[api-key|API-sleutel]] en stuur hem bij elk verzoek mee als [[bearer-token|bearer-token]]:',
      steps: [
        'Maak een sleutel op de tab [API-sleutels](#/advanced/access/keys) en kopieer hem.',
        'Stuur hem in de header `Authorization: Bearer ovb_…`.',
        'Probeer een leesaanroep: `curl -H "Authorization: Bearer $KEY" http://ovenbird.local:8080/api/v1/snapshot`.',
      ],
      target: 'system/api.auth',
    },
    {
      id: 'roles',
      kind: 'know',
      title: 'Welke rol een aanroep nodig heeft',
      body: 'Elke `GET` vraagt lezen, behalve een paar die privégegevens tonen en beheerder vragen: het auditlogboek, de export van instellingen, de signaallijst voor instellingen, de diagnostiek, de archiefdownloads, de lijst met sleutels en de eigen instellingen van het bord. Aanroepen die de dagelijkse bediening wijzigen (pauzeren en hervatten, boost, afwezig, houtkachel, een testmelding, een instellingswijziging controleren, replays) vragen bedienen. Al het andere dat iets wijzigt vraagt beheerder. Het overzicht van endpoints toont de laagste rol per endpoint; een te lage rol krijgt 403.',
    },
    {
      id: 'changing',
      kind: 'know',
      title: 'Regels voor verzoeken die iets wijzigen',
      body: 'Elk verzoek dat geen `GET` is moet deze controles halen, anders wordt het geweigerd:\n\n- een inhoud van hooguit 64 kB;\n- een JSON-inhoud (een object, `{}` als er niets te sturen is) met `Content-Type: application/json`;\n- de header `X-Ovenbird-Request: 1`. Een webpagina op een andere site kan hem niet toevoegen zonder een toestemming die ovenbird nooit geeft, en dat houdt vreemde pagina’s weg van acties namens jou;\n- heeft het verzoek een `Origin`-header (een browser stuurt er een), dan moet die het eigen adres van ovenbird of een toegestane oorsprong zijn. Scripts die geen browser zijn sturen er geen.\n\nVoorbeeld: `curl -X POST -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" -H "X-Ovenbird-Request: 1" -d \'{}\' http://ovenbird.local:8080/api/v1/control/pause`. Een geweigerde wijziging komt in het auditlogboek.',
      target: 'system/api.changing',
    },
    {
      id: 'examples',
      kind: 'see',
      title: 'Handige aanroepen',
      body: '- `GET api/v1/snapshot`: de toestand nu: temperaturen, setpoints, compressor, modus.\n- `GET api/v1/decisions/latest`: de laatste beslissing en waarom.\n- `GET api/v1/history?signals=<id>,<id>&from=<tijd>&to=<tijd>&step=900`: gekozen signalen over een periode.\n- `GET api/v1/insight/daily?days=7`: energie, warmte en COP per dag.\n- `GET api/v1/alarms`: actieve alarmen en het logboek.\n- `GET api/v1/health`: geen login nodig; of de service draait.\n\nTijden zijn ISO 8601, bijvoorbeeld `2026-12-23T10:00:00Z`. De tab met het overzicht toont elk endpoint met zijn parameters.',
    },
    {
      id: 'reference',
      kind: 'see',
      title: 'Overzicht van endpoints en OpenAPI',
      body: 'Het overzicht op de tab API toont elk endpoint van deze ovenbird, gegroepeerd op het eerste deel van het pad, met de laagste rol, parameters en verzoekinhoud. Zoek op pad, methode of tekst. Het is gebouwd uit het [[openapi|OpenAPI]]-document, dat je kunt downloaden als `openapi.json` (of ophalen met `GET api/v1/openapi.json`) en aan een client-generator of een assistent kunt geven. De rol per endpoint staat niet in het OpenAPI-document zelf; het overzicht voegt haar toe uit de API-documentatie.',
      target: 'system/api.reference',
    },
    {
      id: 'csv',
      kind: 'know',
      title: 'CSV-downloads',
      body: 'De lijsten achter de grafieken en tabellen accepteren `format=csv` en antwoorden met een download (UTF-8, een kopregel). De kolommen zijn:\n\n- **history**: `signal,unit,at,value`, één rij per punt en signaal;\n- **decisions**: `at,controller,mode,ladder,reason,setpoint,config_version,note,arbiter,commands`;\n- **commands**: `at,kind,value,status,attempt,topic,payload,detail`;\n- **alarms**: `at,code,severity,event,message,detail`;\n- **audit**: `at,actor,source_ip,action,detail`.\n\nGeneste waarden zijn compacte JSON-tekst, en een tekstcel die met `=`, `+`, `-` of `@` begint krijgt een aanhalingsteken ervoor, zodat een spreadsheet hem nooit uitvoert. Deze downloads per pagina houden de grenzen van de endpoints: 5.000 rijen, 50 signalen en 100.000 punten. Voor alles gebruik je de exports hieronder.',
      target: 'system/api.csv',
    },
    {
      id: 'exports',
      kind: 'know',
      title: 'Complete exports',
      body: 'Gestreamde downloads zonder rijgrens, per dag gelezen (rol lezen):\n\n- `export/series`: signaalgeschiedenis als CSV of NDJSON, lang (`at,signal,unit,value`) of breed (een kolom per signaal), ruw of in stappen van 60, 900 of 3600 seconden;\n- `export/capture`: de opgeslagen wijzigingen als JSONL in capture-formaat, het formaat van de map `capture/` dat de replay- en simulatietools lezen;\n- `export/journal/{kind}`: beslissingen, commando’s, alarmen of voorspellingen volledig.\n\n**Carry** (`carry=true|false`): standaard is de eerste waarde van elk signaal de waarde die het aan het begin van je periode had, zodat een periode op zichzelf staat. Met `carry=false` worden alleen wijzigingen binnen de periode geëxporteerd, zodat opeenvolgende dagelijkse downloads nooit een waarde herhalen. Bij capture markeert carry die eerste waarden als vastgehouden. Een archief van de hele database (zip, alleen beheerder) bestaat ook; zie Geavanceerd → Data. Exports tonen wanneer het huis bewoond is, dus deel ze zorgvuldig.',
      target: 'system/api.exports',
    },
    {
      id: 'websocket',
      kind: 'know',
      title: 'Live updates (WebSocket)',
      body: 'De app opent een WebSocket voor live updates; een programma kan dat ook. Safari kan geen login op een WebSocket meesturen, dus een programma koopt eerst een pas: `POST api/v1/live/ticket` met zijn sleutel (inhoud `{}`) antwoordt met een eenmalige pas die 30 seconden geldt, en verbindt dan met `api/v1/ws?ticket=<pas>`. De verbinding houdt de rol van de sleutel en sluit met code 4001 als de sleutel wordt ingetrokken.\n\nIn totaal worden hooguit 32 live verbindingen bediend, met plekken gereserveerd voor beheerder en bedienen, en één bron of sleutel mag er hooguit 8 hebben. Een verbinding eindigt na ongeveer een uur (code 4000); open hem opnieuw.',
      target: 'system/api.websocket',
    },
    {
      id: 'errors',
      kind: 'know',
      title: 'Antwoorden die je kunt krijgen',
      body: '- **400 / 422**: het verzoek is misvormd of een veld is ongeldig; het antwoord zegt welk.\n- **401**: geen geldige login of sleutel. **403**: geldig, maar de rol is te laag of een cross-site-regel faalde. **413**: inhoud te groot. **415**: geen JSON.\n- **429**: geblokkeerd na te veel foute pogingen.\n- **409**: het verzoek botst met de toestand, bijvoorbeeld boost terwijl de functie uit staat; het antwoord legt het uit.',
    },
  ],
  questions: [
    {
      id: 'no-browser',
      q: 'Mijn script krijgt 403 op een POST terwijl de sleutel bedienen is.',
      a: 'Een wijziging vraagt de header `X-Ovenbird-Request: 1`, een JSON-inhoud en `Content-Type: application/json`. Laat een `Origin`-header weg die een script uit een browser heeft overgenomen.',
    },
    {
      id: 'pump',
      q: 'Kan de API de pomp rechtstreeks wijzigen?',
      a: 'Alleen een beheerder kan een van enkele pompinstellingen of -acties sturen, en die doorlopen dezelfde controles en grenzen als in de app. Bedien- en leessleutels kunnen de pompinstellingen of de configuratie niet aanraken.',
    },
  ],
  related: ['system/api-keys', 'system/mcp', 'system/access', 'system/data'],
  aliases: ['api', 'openapi', 'rest', 'curl', 'websocket', 'csv', 'export', 'endpoint'],
};
