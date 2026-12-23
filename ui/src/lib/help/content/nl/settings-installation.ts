import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/installation',
  title: 'Installatievelden',
  lead: 'De alleen-lezen velden met het label “Ingesteld door de installatie”: wat elk doet, en hoe je het wijzigt waar ovenbird wordt gestart.',
  art: 'settings',
  sections: [
    {
      id: 'why',
      kind: 'know',
      title: 'Waarom ze alleen-lezen zijn',
      body: 'Deze velden bepalen wie mag inloggen, wat de pomp mag bereiken en waar de gegevens staan. Ze worden ingesteld in de omgeving van de service (in de Home Assistant-app: de opties), zodat een vergissing, een aanvaller of een script in de app ze niet kan wijzigen. Met een schakelaar in de app zou de login weg kunnen of de weg naar de pomp open. Elk veld toont zijn waarde, of bij een geheim alleen **ingesteld** of **niet ingesteld**, en noemt zijn variabele. Om er een te wijzigen stel je de variabele in waar ovenbird wordt gestart en start je ovenbird opnieuw.\n\nZe staan in de sectie waar ze werken: login en HTTP bij [Verbindingen](#/settings/connections), de verzendpoorten bij [Pompbescherming](#/settings/protection), data en paden bij [Data & back-up](#/settings/data) en de vangnetregel bij [Verwarming](#/settings/heating). De toegangspagina toont dezelfde feiten bij elkaar.',
      target: 'settings/installation.why',
    },
    {
      id: 'login',
      kind: 'know',
      title: 'Login en toegang',
      body: '- **Login** (`OVENBIRD_AUTH`): `on` (standaard) vraagt de beheerderslogin; `off` haalt elke login weg voor een alleen-LAN-netwerk. Zie de help over toegang en login.\n- **Gebruikersnaam beheerder** (`OVENBIRD_ADMIN_USERNAME`, standaard `admin`) en **Beheerderswachtwoord** (`OVENBIRD_ADMIN_PASSWORD`): de HTTP Basic-login. Gebruik minstens 12 tekens. Alleen of er een wachtwoord is wordt getoond.\n- **Bedieningstoken** (`OVENBIRD_OPERATE_TOKEN`) en **Alleen-lezen-token** (`OVENBIRD_READ_TOKEN`): vaste bearer-tokens van minstens 32 tekens. API-sleutels uit de app verdienen de voorkeur, omdat je ze stuk voor stuk kunt intrekken.\n- **Home Assistant-ingress** (`OVENBIRD_INGRESS`): of ovenbird achter het Home Assistant-paneel draait, waar verzoeken als beheerder tellen.\n- **Vertrouwde proxy’s** (`OVENBIRD_TRUSTED_PROXIES`): de adressen van je reverse proxy.',
      target: 'settings/installation.login',
    },
    {
      id: 'http',
      kind: 'know',
      title: 'De webserver',
      body: '- **Adres van de webserver** (`OVENBIRD_HTTP_HOST`): het adres waarop hij luistert. `127.0.0.1` alleen deze machine, `0.0.0.0` elke netwerkinterface (de gebruikelijke keuze in een container). Een netwerkadres vraagt een beheerderswachtwoord, tenzij de login uit staat.\n- **Poort van de webserver** (`OVENBIRD_HTTP_PORT`).\n- **Toegestane web-origins** (`OVENBIRD_HTTP_ALLOWED_ORIGINS`): de adressen waarvandaan een browser ovenbird mag gebruiken, bijvoorbeeld het publieke adres achter een reverse proxy, zoals `https://ovenbird.example`. Zonder de juiste oorsprong worden wijzigingen en de live verbinding vanaf dat adres geweigerd.',
      target: 'settings/installation.http',
    },
    {
      id: 'gates',
      kind: 'know',
      title: 'Verzendpoorten',
      body: 'Vier voorwaarden moeten een commando allemaal toestaan voordat er iets bij de pomp komt:\n\n- **Hoogste regelmodus** (`OVENBIRD_CONTROL_MODE`): de hoogste modus: schaduw (alleen rekenen) of automatisch. De app kan eronder schakelen en terug, nooit erboven.\n- **Opdrachten naar de warmtepomp sturen** (`OVENBIRD_ALLOW_COMMANDS`): zolang dit uit staat rekent en legt ovenbird alleen vast. Het kan niet vanuit de app of de API worden aangezet.\n- **Brokers voor opdrachten** (`OVENBIRD_COMMAND_BROKERS`): de MQTT-brokers waar commando’s heen mogen; een broker die niet op de lijst staat wordt nooit beschreven. Leeg betekent geen.\n- **Simulatie** (`OVENBIRD_SIMULATION`): moet uit staan voor een echte pomp.\n\nGeavanceerd → Toegang & API zegt of er nu commando’s uitgaan, en zo niet waarom.',
      target: 'settings/installation.gates',
    },
    {
      id: 'data',
      kind: 'know',
      title: 'Data en paden',
      body: '- **Gegevensmap** (`OVENBIRD_DATA_DIR`): de database, geschiedenis en logboeken. **Maak een back-up van deze map.**\n- **Map van de webinterface** (`OVENBIRD_UI_DIR`): de gebouwde interface die de service aanbiedt; leeg betekent die van de installatie.\n- **Startbestand voor de configuratie** (`OVENBIRD_CONFIG_SEED`): eenmalig bij de allereerste start gelezen voor de eerste versie van de instellingen, daarna genegeerd.\n- **Logniveau** (`OVENBIRD_LOG_LEVEL`): hoeveel de service in zijn log schrijft; `INFO` past bij normaal gebruik.\n- **Regel voor veiligheidsband geplaatst** (`OVENBIRD_ENVELOPE_RULE_INSTALLED`): of je hebt verklaard dat de vangnetregel aan de pompkant is geïnstalleerd. Het voedt alleen de overstapchecklist; het installeert niets.',
      target: 'settings/installation.data',
    },
    {
      id: 'simulation',
      kind: 'know',
      title: 'Simulatie',
      body: 'Alleen voor ontwikkeling en tests. Zolang **Simulatie** aan staat verschijnen er drie velden meer: **Snelheid simulatieklok**, **Start simulatieklok** en **Bestand met gesimuleerd weer**. De simulatie draait op een gesimuleerde klok en gesimuleerd weer en accepteert alleen een lokale of ontwikkelbroker. Gebruik haar nooit op een echte installatie.',
      target: 'settings/installation.simulation',
    },
    {
      id: 'expert',
      kind: 'know',
      title: 'Afstelwaarden',
      body: 'Naast de velden hierboven toont de [expertweergave](#/settings/app) de afstelwaarden die de installatie vastlegt (commandotiming, veiligheidsgrenzen, vangnet en dergelijke). Het zijn geen installatiekeuzes en ze blijven normaal zoals ze zijn.',
    },
  ],
  questions: [
    {
      id: 'change',
      q: 'Hoe wijzig ik er een?',
      a: 'Stel de variabele in (bijvoorbeeld `OVENBIRD_AUTH=off`) waar ovenbird wordt gestart: de omgeving van de container, je deploy-bestand of, voor de Home Assistant-app, de opties. Start ovenbird daarna opnieuw. Het veld hier toont daarna de nieuwe waarde.',
    },
    {
      id: 'ha-app',
      q: 'Ik draai de Home Assistant-app. Waar staan de variabelen?',
      a: 'In de opties van de app. De app geeft alleen de opties door die hij noemt, dus de tokens zijn daar niet in te stellen: gebruik API-sleutels uit de app.',
    },
  ],
  related: ['system/access', 'settings', 'settings/mqtt'],
  aliases: [
    'omgeving',
    'env',
    'variabelen',
    'vergrendeld',
    'alleen-lezen',
    'http',
    'proxy',
    'datamap',
    'logniveau',
  ],
};
