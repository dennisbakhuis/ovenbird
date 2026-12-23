import type { HelpTopic } from '$lib/help/types';

export const topic: HelpTopic = {
  id: 'system/api-keys',
  title: 'API keys',
  lead: 'A key lets a script, a dashboard or an AI assistant use ovenbird without the administrator password. Each key has its own role and can be revoked at once.',
  art: 'system',
  sections: [
    {
      id: 'what',
      kind: 'know',
      title: 'What a key is',
      body: 'An [[api-key|API key]] is a long random secret that starts with `ovb_`. A program sends it with every request as a [[bearer-token|bearer token]]: `Authorization: Bearer ovb_…`. It has a name, a role (**read** or **operate**, never administrator), a purpose and an optional expiry. Only an administrator can make or revoke keys, and both are written to the audit log.',
      target: 'system/api-keys.what',
    },
    {
      id: 'create',
      kind: 'do',
      title: 'Make a key',
      body: 'Press **New key** on the API keys tab.\n\n- **Name**: so you recognise it later, for example “Grafana” or “Laptop”. 1 to 64 characters, without spaces at the start or end, and not the same as another key that is not revoked.\n- **Role**: **read** looks at everything and changes nothing; **operate** also pauses and resumes, boost, away, the wood stove, a test notification and replays. Pick the lowest role that does the job.\n- **Purpose**: **API** or **AI assistant**. It only changes the help you see: an assistant gets ready-made setup commands. The key itself works the same.\n- **Expires**: never, 30 days, 90 days, a year, or a number of days from 1 to 3650.',
      steps: [
        'Press **New key** and fill in name, role, purpose and expiry.',
        'Press **Create key**.',
        'Copy the secret that appears and store it, then press **I stored it**.',
      ],
      target: 'system/api-keys.create',
    },
    {
      id: 'secret',
      kind: 'know',
      title: 'The secret is shown once',
      body: 'ovenbird keeps only a fingerprint (a SHA-256 hash) and the first 8 characters, so you can recognise the key in the list. The secret itself is in the answer to the creation and nowhere else: not in the list, the audit log, the settings export or the diagnostics. A lost secret cannot be recovered; revoke the key and make a new one.\n\nStore it in a password manager or paste it straight into the program that needs it, and treat it like a password: anyone who has it can do what its role allows. Do not put it in a web page, a shared document or a repository.',
      target: 'system/api-keys.secret',
    },
    {
      id: 'list',
      kind: 'see',
      title: 'The list',
      body: 'Each key shows its name, role, purpose, the first characters, its **state** (active, expired or revoked), when it was made and by whom, **last used** (the time and the address it came from) and when it expires. “Last used” is updated at most once a minute. Up to 32 keys that are not revoked exist at a time; an expired key keeps its place until you revoke it. The newest 100 revoked keys stay listed.',
      target: 'system/api-keys.list',
    },
    {
      id: 'rotate',
      kind: 'do',
      title: 'Replace a key (rotate)',
      body: 'Swap a key without a gap, for example every few months or after it may have leaked:',
      steps: [
        'Make a new key with the same role and purpose and a new name (the old name is taken until the old key is revoked).',
        'Put the new secret into the script or assistant and check that it works.',
        'Revoke the old key. Check **last used** first: if it no longer changes, nothing still uses it.',
      ],
      target: 'system/api-keys.rotate',
    },
    {
      id: 'revoke',
      kind: 'do',
      title: 'Revoke a key',
      body: 'Press **Revoke** next to the key and confirm. It takes effect before the answer arrives: the next request with the key gets a refusal (401), and live connections opened with it are closed. A revoked key cannot be restored; make a new one.',
      target: 'system/api-keys.revoke',
    },
    {
      id: 'expiry',
      kind: 'know',
      title: 'Expiry',
      body: 'An expired key is refused like a revoked one (401), but it stays in the list as **Expired** and still counts towards the 32 until you revoke it. A key made without an expiry works until you revoke it. A short expiry is a good habit for a key you hand to a tool you try out.',
      target: 'system/api-keys.expiry',
    },
    {
      id: 'environment',
      kind: 'know',
      title: 'Tokens from the environment',
      body: 'Two fixed tokens can be set where ovenbird is started: `OVENBIRD_READ_TOKEN` (read) and `OVENBIRD_OPERATE_TOKEN` (operate), each at least 32 characters and different from the other secrets. They work like keys but cannot be made, revoked or given an expiry from the app: the page lists them read-only with whether they are set. Keys made in the app are the better choice because each can be revoked on its own. The Home Assistant app cannot set the tokens at all.',
      target: 'system/api-keys.environment',
    },
    {
      id: 'login-off',
      kind: 'know',
      title: 'Keys with the login off',
      body: 'With the login off, a request without a key is administrator. A request that presents a valid key gets at most that key’s role, so a key still limits whoever holds it. A wrong, expired or revoked key gets 401 and counts towards the lockout, never administrator access.',
    },
    {
      id: 'wrong',
      kind: 'know',
      title: 'When a key is refused',
      body: '- **401**: the key is wrong, expired or revoked. A typo, a copied space or a missing `Bearer ` is the usual cause.\n- **403**: the key is valid but its role is too low for this call, for example a read key that tries to start a boost.\n- **429**: too many wrong attempts from that source; wait for the lockout to lapse.',
    },
  ],
  questions: [
    {
      id: 'lost',
      q: 'I lost the secret of a key.',
      a: 'It cannot be shown again. Revoke the key and make a new one; the new key has a new secret.',
    },
    {
      id: 'admin-key',
      q: 'Can I make a key with administrator rights?',
      a: 'No, on purpose. Administrator actions (settings, pump settings, releasing control, keys) need a person who logs in, so a leaked key can never change the configuration.',
    },
    {
      id: 'many',
      q: 'One key for everything, or one per program?',
      a: 'One per program. Then you can revoke one without touching the others, and “last used” tells you which program still calls.',
    },
  ],
  related: ['system/access', 'system/api', 'system/mcp'],
  aliases: ['api key', 'token', 'bearer', 'secret', 'revoke', 'rotate', 'expiry', 'ovb_'],
};
