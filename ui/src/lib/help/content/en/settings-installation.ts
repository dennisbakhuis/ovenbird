import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'settings/installation',
  title: 'Installation fields',
  lead: 'The read-only fields marked “Set by the installation”: what each one does, and how to change it where ovenbird is started.',
  art: 'settings',
  sections: [
    {
      id: 'why',
      kind: 'know',
      title: 'Why they are read-only',
      body: 'These fields decide who may log in, what may reach the pump and where the data lives. They are set in the environment of the service (in the Home Assistant app: its options) so that a mistake, an attacker or a script in the app cannot change them. A switch in the app could remove the login or open the way to the pump. Each field shows its value, or only **set** or **not set** for a secret, and names its variable. To change one, set the variable where ovenbird is started and restart ovenbird.\n\nThey are listed in the section where they act: login and HTTP under [Connections](#/settings/connections), the publish gates under [Pump protection](#/settings/protection), data and paths under [Data & backup](#/settings/data), and the safety rule under [Heating](#/settings/heating). The access page shows the same facts together.',
      target: 'settings/installation.why',
    },
    {
      id: 'login',
      kind: 'know',
      title: 'Login and access',
      body: '- **Login** (`OVENBIRD_AUTH`): `on` (default) asks for the administrator login; `off` removes every login for a LAN-only network. See the help on access and login.\n- **Admin user name** (`OVENBIRD_ADMIN_USERNAME`, default `admin`) and **Admin password** (`OVENBIRD_ADMIN_PASSWORD`): the HTTP Basic login. Use at least 12 characters. Only whether a password is set is shown.\n- **Operate token** (`OVENBIRD_OPERATE_TOKEN`) and **Read-only token** (`OVENBIRD_READ_TOKEN`): fixed bearer tokens of at least 32 characters. API keys made in the app are the better way, since each can be revoked on its own.\n- **Home Assistant ingress** (`OVENBIRD_INGRESS`): whether ovenbird runs behind the Home Assistant panel, where requests count as administrator.\n- **Trusted proxies** (`OVENBIRD_TRUSTED_PROXIES`): the addresses of your reverse proxy.',
      target: 'settings/installation.login',
    },
    {
      id: 'http',
      kind: 'know',
      title: 'The web server',
      body: '- **Web server address** (`OVENBIRD_HTTP_HOST`): the address it listens on. `127.0.0.1` only this machine, `0.0.0.0` every network interface (the usual choice in a container). A network address needs an administrator password, unless the login is off.\n- **Web server port** (`OVENBIRD_HTTP_PORT`).\n- **Allowed web origins** (`OVENBIRD_HTTP_ALLOWED_ORIGINS`): the addresses from which a browser may use ovenbird, for example the public address behind a reverse proxy, such as `https://ovenbird.example`. Without the right origin, changes and the live connection from that address are refused.',
      target: 'settings/installation.http',
    },
    {
      id: 'gates',
      kind: 'know',
      title: 'Publish gates',
      body: 'Four conditions must all allow a command before anything reaches the pump:\n\n- **Control mode ceiling** (`OVENBIRD_CONTROL_MODE`): the highest mode: shadow (compute only) or auto. The app can go down from it and back, never above it.\n- **Send commands to the pump** (`OVENBIRD_ALLOW_COMMANDS`): while off, ovenbird only computes and records. It cannot be switched on from the app or the API.\n- **Command brokers** (`OVENBIRD_COMMAND_BROKERS`): the MQTT brokers commands may go to; a broker not listed is never written to. Empty means none.\n- **Simulation** (`OVENBIRD_SIMULATION`): must be off for a real pump.\n\nAdvanced → Access & API says whether commands go out now, and why not.',
      target: 'settings/installation.gates',
    },
    {
      id: 'data',
      kind: 'know',
      title: 'Data and paths',
      body: '- **Data folder** (`OVENBIRD_DATA_DIR`): the database, history and journals. **Back this folder up.**\n- **Web UI folder** (`OVENBIRD_UI_DIR`): the built interface the service serves; empty means the one that came with the install.\n- **Configuration seed file** (`OVENBIRD_CONFIG_SEED`): read once on the very first start to give the first settings version, then ignored.\n- **Log level** (`OVENBIRD_LOG_LEVEL`): how much the service writes to its log; `INFO` suits normal use.\n- **Safety band rule installed** (`OVENBIRD_ENVELOPE_RULE_INSTALLED`): whether you declared the safety band rule installed on the pump side. It only feeds the go-live checklist; it installs nothing.',
      target: 'settings/installation.data',
    },
    {
      id: 'simulation',
      kind: 'know',
      title: 'Simulation',
      body: 'For development and tests only. While **Simulation** is on, three more fields show: **Simulation clock speed**, **Simulation clock start** and **Simulated weather file**. The simulation runs against a simulated clock and weather and only accepts a local or development broker. Never use it on a real installation.',
      target: 'settings/installation.simulation',
    },
    {
      id: 'expert',
      kind: 'know',
      title: 'Tuning internals',
      body: 'Besides the fields above, [expert view](#/settings/app) lists the tuning internals the installation fixes (command timing, safety limits, envelope and similar). They are not installation choices and normally stay as they are.',
    },
  ],
  questions: [
    {
      id: 'change',
      q: 'How do I change one of them?',
      a: 'Set its variable (for example `OVENBIRD_AUTH=off`) where ovenbird is started: the environment of the container, your deployment file or, for the Home Assistant app, its options. Then restart ovenbird. The field here shows the new value afterwards.',
    },
    {
      id: 'ha-app',
      q: 'I run the Home Assistant app. Where are the variables?',
      a: 'In the app’s options. The app passes only the options it lists, so the tokens cannot be set there: use API keys from the app instead.',
    },
  ],
  related: ['system/access', 'settings', 'settings/mqtt'],
  aliases: [
    'environment',
    'env',
    'variables',
    'locked',
    'read-only',
    'http',
    'proxy',
    'data dir',
    'log level',
  ],
};
