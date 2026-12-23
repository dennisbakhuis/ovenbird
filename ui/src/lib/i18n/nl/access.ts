export const access = {
  tab_access: 'Toegang & API',
  moreAccessLine: 'Je rol, API-sleutels, de API en de AI-assistent',
  accTabs: 'Onderdelen van toegang & API',
  accTab_login: 'Jij en de login',
  accTab_keys: 'API-sleutels',
  accTab_api: 'API',
  accTab_mcp: 'AI-assistent (MCP)',
  accIntro:
    'Wie er bij ovenbird kan, met welke rol, en hoe programma’s en AI-assistenten verbinding maken.',
  accLoadFailed: 'De toegangsgegevens konden niet worden geladen. Laad de pagina opnieuw.',
  accEnvOnly:
    'Ingesteld in de omgeving van de service (in de Home Assistant-app: de opties) en hier alleen te lezen. Pas het daar aan en start ovenbird opnieuw.',
  accEnvOnlyWhy1:
    'De login en de verzendpoorten zijn bewust niet vanuit de app te schakelen. Met een schakelaar hier kan één beheerderssessie, of één script dat in de pagina is gekomen, de login uitzetten of de weg naar de warmtepomp openen.',
  accEnvOnlyWhy2:
    'Daarom noemt elk onderdeel hieronder zijn omgevingsvariabele. Pas die aan waar ovenbird wordt gestart en start opnieuw.',
  accChange: 'Wijzigen: stel {env} in en start opnieuw.',
  accYes: 'Ja',
  accNo: 'Nee',
  accSet: 'Ingesteld',
  accUnset: 'Niet ingesteld',
  accNone: 'geen',

  accYouTitle: 'Jij',
  accYouIntro: 'De rol van deze browser en hoe ovenbird die heeft bepaald.',
  accYouWhyTitle: 'Rollen',
  accYouWhy1:
    'Lezen mag alles bekijken en niets wijzigen. Bedienen mag ook de dagelijkse bediening gebruiken: pauzeren en hervatten, boost, afwezig, de houtkachel, een testmelding en een replay. Beheerder mag alles wijzigen, ook instellingen en API-sleutels.',
  accYouWhy2:
    'De rol hangt af van hoe je binnenkomt: de beheerderslogin, Home Assistant (ingress), een sleutel of token uit de omgeving, of open toegang als de login uit staat.',
  accRole: 'Rol',
  accRole_admin: 'Beheerder',
  accRole_operate: 'Bedienen',
  accRole_read: 'Alleen lezen',
  accRoleText_admin: 'Mag alles wijzigen: instellingen, API-sleutels, downloads van privégegevens.',
  accRoleText_operate:
    'Mag alles bekijken en de dagelijkse bediening gebruiken: pauzeren, boost, afwezig, houtkachel, testmelding, replay. Geen instellingen of sleutels.',
  accRoleText_read: 'Mag alles bekijken en niets wijzigen.',
  accVia: 'Je komt binnen via',
  accVia_ingress: 'Home Assistant (ingress)',
  accVia_basic: 'De beheerderslogin',
  accVia_token: 'Een token uit de omgeving',
  accVia_key: 'Een API-sleutel',
  accVia_ticket: 'Een pas voor live-updates',
  accVia_anonymous: 'Geen login (alleen deze machine)',
  accVia_open: 'Open toegang (login uit)',
  accKeyUsed: 'Sleutel',
  accKeyUsedValue: '{name} (verloopt {when})',
  accKeyNoExpiry: 'verloopt niet',

  accLoginTitle: 'Login',
  accLoginIntro: 'Of ovenbird om een login vraagt, en wie beheerder kan zijn.',
  accAuth: 'Login',
  accAuth_on: 'Aan',
  accAuth_off: 'Uit',
  accAuthOffTitle: 'De login staat uit',
  accAuthOffText:
    'Elk apparaat op je lokale netwerk is beheerder zonder wachtwoord, dus ovenbird mag nooit vanaf internet bereikbaar zijn. Een API-sleutel beperkt degene die hem gebruikt nog steeds tot de rol van de sleutel: geef elk script en elke AI-assistent een eigen sleutel.',
  accAdminConfigured: 'Beheerder',
  accAdminConfiguredYes: 'Beschikbaar',
  accAdminConfiguredNo: 'Niet ingesteld',
  accAdminUser: 'Gebruikersnaam beheerder',
  accAdminPassword: 'Wachtwoord beheerder',
  accIngress: 'Home Assistant ingress',
  accIngressOn: 'Actief (het app-paneel is alleen voor beheerders)',
  accIngressOff: 'Niet in gebruik',
  accProxies: 'Vertrouwde proxy’s',
  accProxiesText:
    'Alleen deze netwerken mogen ovenbird het echte adres van een bezoeker doorgeven (X-Forwarded-For). Laat het leeg tenzij er een reverse proxy voor staat.',

  accGatesTitle: 'Verzendpoorten',
  accGatesIntro: 'Een commando bereikt de warmtepomp alleen als elke poort hieronder open is.',
  accGatesWhyTitle: 'Verzendpoorten',
  accGatesWhy1:
    'Vier onafhankelijke voorwaarden bewaken de warmtepomp: het plafond van de modus (Auto, Schaduw of Uit), de toestemming om commando’s te sturen, de lijst met brokers waar commando’s heen mogen en de simulatieschakelaar.',
  accGatesWhy2:
    'Ze staan buiten de app zodat een fout of een aanvaller in de app de pomp niet kan bewegen. De onderste regel zegt of er nu commando’s uitgaan, en zo niet, waarom niet.',
  accGateMode: 'Plafond van de modus',
  accGateEffective: 'Modus nu',
  accGateCommands: 'Commando’s toegestaan',
  accGateBrokers: 'Brokers waar commando’s heen mogen',
  accGateBrokerListed: 'Verbonden broker staat op die lijst',
  accGateSimulation: 'Simulatie',
  accGatePublishing: 'Commando’s sturen nu',
  accGateRefusals: 'Niet sturen omdat',

  accKeysTitle: 'API-sleutels',
  accKeysIntro:
    'Met een sleutel kan een script of AI-assistent ovenbird gebruiken zonder het beheerderswachtwoord. Elke sleutel heeft een eigen rol en is direct in te trekken.',
  accKeysWhyTitle: 'API-sleutels',
  accKeysWhy1:
    'Een sleutel is een lang willekeurig geheim dat met ovb_ begint. Hij gaat bij elk verzoek mee als Authorization: Bearer. ovenbird bewaart alleen een vingerafdruk, dus het geheim is maar één keer te zien: bij het aanmaken.',
  accKeysWhy2:
    'Een sleutel is lezen of bedienen, nooit beheerder. Intrekken werkt direct, ook voor verbindingen die openstaan. Geef elk programma een eigen sleutel, dan kun je er één intrekken zonder de rest te raken.',
  accKeysWhy3:
    'De tokens uit de omgeving (OVENBIRD_READ_TOKEN en OVENBIRD_OPERATE_TOKEN) blijven werken. Ze staan hieronder, maar zijn hier niet in te trekken.',
  accKeysEmpty:
    'Nog geen API-sleutels. Maak er een als een script of assistent toegang nodig heeft.',
  accKeysCount: '{n} van {max} sleutels in gebruik',
  accKeyNew: 'Nieuwe sleutel',
  accKeysLoadFailed: 'De sleutels konden niet worden geladen.',
  accKeysForbidden:
    'Alleen een beheerder kan sleutels maken en intrekken. Je bent aangemeld als {role}. De tokens uit de omgeving staan hieronder ter informatie.',
  accColName: 'Naam',
  accColRole: 'Rol',
  accColPurpose: 'Doel',
  accColPrefix: 'Begint met',
  accColState: 'Status',
  accColCreated: 'Gemaakt',
  accColLastUsed: 'Laatst gebruikt',
  accColExpires: 'Verloopt',
  accColActions: 'Acties',
  accNever: 'nooit',
  accNotUsed: 'nog niet gebruikt',
  accCreatedBy: '{when} door {by}',
  accLastUsedFrom: '{when} vanaf {from}',
  accRevokedAt: 'ingetrokken {when}',
  accPurpose_api: 'API',
  accPurpose_mcp: 'AI-assistent',
  accState_active: 'Actief',
  accState_expired: 'Verlopen',
  accState_revoked: 'Ingetrokken',
  accRevoke: 'Intrekken',
  accRevokeLabel: 'Sleutel {name} intrekken',
  accRevokeTitle: '“{name}” intrekken?',
  accRevokeText:
    'De sleutel werkt direct niet meer, ook niet voor verbindingen die nu openstaan. Dit is niet terug te draaien; maak een nieuwe sleutel als je er weer een nodig hebt.',
  accRevokeConfirm: 'Sleutel intrekken',
  accRevokeDone: 'Sleutel “{name}” ingetrokken.',
  accCancel: 'Annuleren',
  accEnvTitle: 'Uit de omgeving',
  accEnvText:
    'Deze tokens zijn ingesteld in de omgeving van de service. Ze werken als een sleutel, maar zijn hier niet in te trekken.',
  accEnvRole: 'Token voor {role}',
  accEnvFrom: 'uit de omgeving',

  accNewTitle: 'Nieuwe API-sleutel',
  accName: 'Naam',
  accNameHint:
    'Zodat je hem later herkent, bijvoorbeeld “Grafana” of “Laptop”. Maximaal 64 tekens.',
  accRoleLabel: 'Rol',
  accRoleReadText:
    'Lezen: mag alles bekijken en niets wijzigen. Geschikt voor dashboards en vragen aan een assistent.',
  accRoleOperateText:
    'Bedienen: ook de dagelijkse bediening (pauzeren, boost, afwezig, houtkachel, testmelding, replay). Nooit instellingen of sleutels.',
  accPurposeLabel: 'Doel',
  accPurposeHint:
    'Verandert alleen de uitleg die je ziet: een AI-assistent krijgt kant-en-klare installatiecommando’s.',
  accMcpExpiryHint:
    'Een sleutel die verloopt stopt vanzelf met werken. Je kunt hem altijd eerder intrekken.',
  accExpiryLabel: 'Verloopt',
  accExp_none: 'Nooit',
  accExp_30: 'Over 30 dagen',
  accExp_90: 'Over 90 dagen',
  accExp_365: 'Over een jaar',
  accExp_custom: 'Zelf kiezen',
  accExpDays: 'Aantal dagen (1 tot 3650)',
  accCreate: 'Sleutel maken',
  accCreating: 'Maken…',

  accSecretTitle: 'Kopieer je sleutel nu',
  accSecretWarn:
    'Dit is de enige keer dat de sleutel te zien is. ovenbird bewaart alleen een vingerafdruk en kan hem dus niet nog eens tonen. Bewaar hem in een wachtwoordmanager of plak hem waar hij nodig is. Kwijt? Trek hem in en maak een nieuwe.',
  accSecretLabel: 'Je nieuwe sleutel',
  accCopy: 'Kopiëren',
  accCopied: 'Gekopieerd',
  accCopyFailed: 'Kopiëren is mislukt. Selecteer de tekst en kopieer hem zelf.',
  accStored: 'Ik heb hem bewaard',

  accErr_name_taken: 'Er is al een sleutel met deze naam. Kies een andere naam.',
  accErr_name_invalid:
    'De naam moet 1 tot 64 tekens zijn, zonder spaties aan het begin of einde, en mag het woord “from” niet als los woord bevatten.',
  accErr_key_limit:
    'Het maximum aantal sleutels is bereikt. Trek eerst een sleutel in die je niet meer gebruikt.',
  accErr_expiry_invalid: 'Het aantal dagen moet een heel getal van 1 tot 3650 zijn.',
  accErr_role_invalid: 'Kies lezen of bedienen.',
  accErr_purpose_invalid: 'Kies API of AI-assistent.',
  accErr_not_found: 'Die sleutel bestaat niet meer.',
  accErr_revoked: 'Die sleutel is al ingetrokken.',
  accErr_forbidden: 'Alleen een beheerder mag dit.',
  accErr_failed: 'Dat is niet gelukt. Probeer het opnieuw.',

  accApiTitle: 'De API gebruiken',
  accApiIntro:
    'Alles wat deze app laat zien en doet loopt via een gedocumenteerde HTTP-API. Scripts, dashboards en andere tools kunnen hem gebruiken met een API-sleutel.',
  accApiWhyTitle: 'De API',
  accApiWhy1:
    'De API heeft een versie (v1) en wordt beschreven door een OpenAPI-document dat je kunt downloaden en aan een client-generator of assistent kunt geven.',
  accApiWhy2:
    'Lezen kan met een sleutel van elke rol. Iets wijzigen vraagt bedienen of beheerder, per endpoint hieronder aangegeven. Verzoeken die iets wijzigen sturen een JSON-body, Content-Type: application/json en de header X-Ovenbird-Request: 1 mee.',
  accApiBase: 'Basisadres',
  accApiAuthTitle: 'Aanmelden',
  accApiAuthText:
    'Stuur de sleutel als bearer-token mee met elk verzoek. Maak een sleutel onder API-sleutels.',
  accApiPostText:
    'Een verzoek dat iets wijzigt heeft ook een JSON-body en twee headers nodig: Content-Type: application/json en X-Ovenbird-Request: 1.',
  accApiWsTitle: 'Live updates (WebSocket)',
  accApiWsText:
    'Doe een POST naar het ticketadres met je sleutel voor een pas voor eenmalig gebruik die 30 seconden geldig is, en open dan het WebSocket-adres met ?ticket=<pas> erachter. Een verbinding eindigt na ongeveer een uur; open hem dan opnieuw.',
  accApiWsAddress: 'WebSocket-adres',
  accApiTicketAddress: 'Ticketadres',
  accApiOpenapi: 'OpenAPI-document',
  accApiOpenapiText: 'De volledige beschrijving van elk endpoint, voor tools en assistenten.',
  accApiDownload: 'openapi.json downloaden',
  accRefTitle: 'Overzicht van de endpoints',
  accRefIntro: 'Elk endpoint van deze ovenbird, uit het OpenAPI-document.',
  accRefWhyTitle: 'Het overzicht lezen',
  accRefWhy1:
    'Endpoints zijn gegroepeerd op het eerste deel van hun pad. De rol is de laagste rol die het endpoint mag aanroepen; het OpenAPI-document zegt dat zelf niet, dus het komt uit een tabel die de API-documentatie volgt.',
  accRefWhy2:
    'Paden zijn relatief aan het basisadres hierboven. Queryparameters zijn optioneel tenzij ze als verplicht staan aangemerkt.',
  accRefSearch: 'Zoek endpoints',
  accRefSearchHint: 'Op pad, methode, samenvatting of omschrijving',
  accRefAll: 'Alles',
  accRefCount: '{n} van {total} endpoints',
  accRefEmpty: 'Geen endpoint gevonden.',
  accRefLoading: 'Overzicht laden…',
  accRefFailed: 'Het OpenAPI-document kon niet worden geladen.',
  accRefNeeds: 'Vraagt {role}',
  accRefParams: 'Parameters',
  accRefBody: 'Body van het verzoek',
  accRefRequired: 'verplicht',
  accRefIn_path: 'in het pad',
  accRefIn_query: 'query',
  accRefIn_header: 'header',
  accRefResponse: 'Antwoord',

  accMcpTitle: 'AI-assistent (MCP)',
  accMcpIntro:
    'Met MCP kan een AI-assistent je warmtepomp uitlezen en, als je dat toestaat, bedienen. Een klein programma op de computer van de assistent praat met deze ovenbird met een eigen sleutel.',
  accMcpWhyTitle: 'MCP',
  accMcpWhy1:
    'MCP (Model Context Protocol) is de gangbare manier waarop een assistent als Claude tools gebruikt. Het MCP-programma van ovenbird maakt van de API tools die de assistent kan aanroepen: vragen als “waarom is de setpoint zo?”, en eventueel acties.',
  accMcpWhy2:
    'De sleutel bepaalt wat de assistent kan, wat hem ook wordt verteld. Tekst van sensoren, alarmen en Home Assistant komt ongewijzigd bij de assistent, dus wie een entiteit een naam kan geven kan hem proberen te sturen. Een leessleutel kan niets bedienen, en met de login uit begrenst de sleutel de assistent nog steeds tot zijn rol.',
  accMcpClients: 'Werkt met',
  accMcpClientsText:
    'Claude Code, Claude Desktop en andere MCP-clients die een lokaal programma kunnen starten. Op die computer is uv nodig.',
  accMcpToolsTitle: 'Wat de assistent kan',
  accMcpToolsIntro:
    'Vragen werken met een leessleutel. Acties vragen een bedieningssleutel en OVENBIRD_MCP_ACTIONS=on.',
  accMcpToolsRead: 'Vragen',
  accMcpToolsAction: 'Acties',
  accMcpEnvTitle: 'Instellingen van het MCP-programma',
  accMcpEnvIntro: 'Deze omgevingsvariabelen stellen het programma aan de kant van de assistent in.',
  accMcpEnvRequired: 'verplicht',
  accMcpEnvDefault: 'standaard {value}',
  accMcpCreateTitle: 'Maak een sleutel voor de assistent',
  accMcpCreateIntro:
    'Maak een eigen sleutel en kopieer dan de kant-en-klare installatie. De sleutel is één keer te zien.',
  accMcpMode: 'Wat mag de assistent?',
  accMcpMode_read: 'Vragen beantwoorden (leessleutel)',
  accMcpMode_operate: 'Ook handelen: boost, afwezig, pauzeren, houtkachel (bedieningssleutel)',
  accMcpModeReadText: 'Het veiligst: hij kan kijken en niets veranderen.',
  accMcpModeOperateText:
    'Hij kan een boost starten, afwezig instellen, de regeling pauzeren en hervatten en de houtkachelmodus starten. Bevestig elke actie die hij voorstelt.',
  accMcpNameDefault: 'AI-assistent',
  accMcpCreate: 'Sleutel maken en installatie tonen',
  accMcpForbidden:
    'Alleen een beheerder kan een sleutel maken. Vraag er een, of plak een sleutel die je hebt gekregen in de commando’s hieronder.',
  accMcpSetupKeyOnce:
    'Deze commando’s bevatten de nieuwe sleutel. Kopieer ze nu; ze verdwijnen zodra je op “Ik heb hem bewaard” drukt of deze pagina verlaat.',
  accMcpUrlNote:
    'Het adres is dat van deze pagina. Draait de assistent op een andere computer, zorg dan dat die dit adres kan bereiken.',
  accMcpClaudeCode: 'Claude Code',
  accMcpClaudeCodeText: 'Voer dit uit in een terminal:',
  accMcpDesktop: 'Claude Desktop',
  accMcpDesktopText: 'Voeg dit toe aan claude_desktop_config.json en start Claude Desktop opnieuw:',
  accMcpHttpNote:
    'Het MCP-programma weigert een sleutel via gewoon http te sturen naar een adres buiten je lokale netwerk. Gebruik https voor zo’n adres.',

  accBadge_admin: 'beheer',
  accBadge_operate: 'bedienen',
  accBadge_read: 'lezen',
  accBadgeOff: 'login uit',
  accBadgeTitle: 'Je bent {role}. Open Toegang & API.',
  accBadgeTitleOff: 'Login uit: elk lokaal apparaat is beheerder. Open Toegang & API.',
};
