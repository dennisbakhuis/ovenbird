import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/sensors',
  title: 'Sensoren',
  lead: 'Wat ovenbird naast de warmtepomp leest: de kamerthermometer, de elektriciteitsmeter en zonnepanelen, en elke extra sensor die naar MQTT publiceert.',
  art: 'settings',
  sections: [
    {
      id: 'overview',
      kind: 'see',
      title: 'Wat er op deze pagina staat',
      body: '- **Kamersensor** met zijn live status en gedrag (periodiek of bij wijziging, stap, intervallen, de controlesensor).\n- **Extra MQTT-sensoren**: thermometers en meters die naar je broker publiceren.\n- **Net & zon**: de elektriciteitsmeter en de zonnepanelen.\n- **Home Assistant-entiteiten**: welke entiteiten ovenbird leest, alleen-lezen.\n\nDe warmtepomp zelf wordt via MQTT van HeishaMon gelezen, nooit via Home Assistant.',
      target: 'settings/sensors.overview',
    },
    {
      id: 'room',
      kind: 'do',
      title: 'Kamersensor',
      body: 'Kies de thermometer van de kamer die het meest telt, meestal de woonkamer. Zonder sensor draait ovenbird alleen op de [[heating-curve|stooklijn]], zonder [[room-feedback|ruimtecorrectie]]. De statuslabels laten zien of de waarde vers is, hoe lang hij onveranderd is en hoeveel ovenbird hem vertrouwt. Ook de gemeten kamertemperatuur van een thermostaat kan de kamersensor zijn. De volledige uitleg, met de gedragsopties en de controlesensor, staat in de help over **Comforttemperatuur**, bij de verwante onderwerpen.',
      target: 'settings/sensors.room',
    },
    {
      id: 'mqtt-inputs',
      kind: 'do',
      title: 'Extra MQTT-sensoren',
      body: 'Een thermometer die naar MQTT publiceert kan ook een sensor zijn. Voeg zijn topic toe; de signaalnaam is optioneel (anders `mqtt/<topic>`); geef zijn eenheid, zoals °C, en eventueel een bereik waarbuiten waarden worden genegeerd. Dit zijn gewone instellingen: ze worden gecontroleerd en toegepast als elke andere wijziging, en verschijnen dan in de sensorlijsten, bijvoorbeeld als kamersensor of buitensensor van de stooklijn. De broker is die bij [Verbindingen](#/settings/connections).',
      target: 'settings/sensors.mqtt-inputs',
    },
    {
      id: 'grid-pv',
      kind: 'do',
      title: 'Net en zon',
      body: 'Optioneel: kies de elektriciteitsmeter en de zonnepanelen uit Home Assistant. Voor het net kies je de **energietellers** (beide tarieven worden opgeteld) en het **momentane vermogen**, als paar import en export of als één netto vermogen met een teken; voor de panelen de opwekteller en het vermogen. Watt en kilowatt, wattuur en kilowattuur worden allebei geaccepteerd.\n\novenbird slaat ze met de geschiedenis op en rekent het live overschot uit (export min import). Niets in de regeling gebruikt ze nog, en elk is optioneel.',
      target: 'settings/sensors.grid-pv',
    },
    {
      id: 'ha-entities',
      kind: 'know',
      title: 'Welke Home Assistant-entiteiten worden gelezen',
      body: 'ovenbird leest precies de entiteiten die je instellingen gebruiken (de kamersensor, zijn leef- en controlesignalen, de referentie van de houtkachel, de buitenthermometer van de stooklijn en de net- en zonsignalen), plus alles wat de installatie in `OVENBIRD_HA_ENTITIES` noemt. De pagina toont ze alleen-lezen. Home Assistant zelf verbind je bij [Verbindingen](#/settings/connections).',
      target: 'settings/sensors.ha-entities',
    },
    {
      id: 'units',
      kind: 'know',
      title: 'Eenheden en vertrouwen',
      body: 'Temperaturen in °F of K worden bij binnenkomst naar °C omgerekend. Een temperatuursensor zonder eenheid wordt alleen vertrouwd als Home Assistant het metrische stelsel gebruikt; anders negeert ovenbird de waarde, geeft een alarm en draait op de stooklijn. Een te oude waarde is [[stale|verouderd]] en wordt niet voor de regeling gebruikt.',
    },
  ],
  questions: [
    {
      id: 'missing',
      q: 'Mijn sensor staat niet in de lijst.',
      a: 'ovenbird toont temperatuursensoren die hij kent: die van Home Assistant (zodra verbonden) en de extra MQTT-sensoren die je hier hebt toegevoegd en toegepast. Controleer de verbinding bij Verbindingen, of voeg de sensor toe als extra MQTT-sensor.',
    },
  ],
  related: ['settings/room', 'settings/ha', 'settings/mqtt', 'system/signals'],
  aliases: [
    'net',
    'pv',
    'zon',
    'zonnepanelen',
    'mqtt-sensoren',
    'meter',
    'p1',
    'thermometer',
    'sensoren',
    'grid',
  ],
};
