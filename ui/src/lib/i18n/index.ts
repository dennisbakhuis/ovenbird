import { activity as enActivity } from './en/activity';
import { setup as enSetup } from './en/setup';
import { status as enStatus } from './en/status';
import { advice as enAdvice } from './en/advice';
import { codes as enCodes } from './en/codes';
import { data as enData } from './en/data';
import { replay as enReplay } from './en/replay';
import { fields as enFields } from './en/fields';
import { features as enFeatures } from './en/features';
import { help as enHelp } from './en/help';
import { home as enHome } from './en/home';
import { hotwater as enHotwater } from './en/hotwater';
import { integrations as enIntegrations } from './en/integrations';
import { notify as enNotify } from './en/notify';
import { insight as enInsight } from './en/insight';
import { pump as enPump } from './en/pump';
import { settings as enSettings } from './en/settings';
import { setpoint as enSetpoint } from './en/setpoint';
import { shell as enShell } from './en/shell';
import { system as enSystem } from './en/system';
import { shadow as enShadow } from './en/shadow';
import { trial as enTrial } from './en/trial';
import { house as enHouse } from './en/house';
import { weather as enWeather } from './en/weather';
import { board as enBoard } from './en/board';
import { schedule as enSchedule } from './en/schedule';
import { access as enAccess } from './en/access';
import { housecurve as enHousecurve } from './en/housecurve';

export const en = {
  ...enShell,
  ...enHome,
  ...enSetpoint,
  ...enActivity,
  ...enSetup,
  ...enStatus,
  ...enSystem,
  ...enSettings,
  ...enFields,
  ...enFeatures,
  ...enWeather,
  ...enPump,
  ...enInsight,
  ...enCodes,
  ...enHelp,
  ...enAdvice,
  ...enShadow,
  ...enTrial,
  ...enHouse,
  ...enData,
  ...enReplay,
  ...enHotwater,
  ...enIntegrations,
  ...enNotify,
  ...enBoard,
  ...enSchedule,
  ...enAccess,
  ...enHousecurve,
};

export type MessageKey = keyof typeof en;
export type Dictionary = Record<MessageKey, string>;

export type Language = 'en' | 'nl';
export type Dictionaries = Partial<Record<Language, Dictionary>>;

export const LANGUAGES: Language[] = ['en', 'nl'];

const LOADERS: Record<Language, () => Promise<Dictionary>> = {
  en: () => Promise.resolve(en),
  nl: () => import('./nl/index').then((module) => module.nl),
};

const loaded: Dictionaries = { en };

/**
 * Load a language's messages; English is always there. Until a language is loaded its keys
 * read in English.
 */
export async function loadLanguage(language: Language): Promise<void> {
  loaded[language] ??= await LOADERS[language]();
}

/**
 * Load every supported language, for the settings search that matches in all of them.
 */
export async function loadAllLanguages(): Promise<Dictionaries> {
  await Promise.all(LANGUAGES.map((language) => loadLanguage(language)));
  return { ...loaded };
}

/**
 * The languages loaded so far.
 */
export function loadedDictionaries(): Dictionaries {
  return { ...loaded };
}

function dictionary(language: Language): Dictionary {
  return loaded[language] ?? en;
}
export type LanguagePreference = Language | 'auto';

export type Params = Record<string, string | number>;

/**
 * Pick the best supported language from browser language tags.
 */
export function detectLanguage(browserLanguages: readonly string[]): Language {
  for (const tag of browserLanguages) {
    const base = tag.toLowerCase().split('-')[0];
    if (base === 'en' || base === 'nl') return base;
  }
  return 'en';
}

function fill(template: string, params: Params): string {
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in params ? String(params[name]) : match,
  );
}

/**
 * Translate a key, substituting `{name}` placeholders.
 */
export function translate(language: Language, key: MessageKey, params: Params = {}): string {
  return fill(dictionary(language)[key], params);
}

/**
 * Translate a dynamic key (built from a server code); undefined when the key is unknown.
 */
export function translateOptional(
  language: Language,
  key: string,
  params: Params = {},
): string | undefined {
  const messages: Record<string, string> = dictionary(language);
  const template = messages[key];
  return template === undefined ? undefined : fill(template, params);
}

/**
 * Translate a server code through `prefix + code`, falling back to the raw code.
 */
export function translateCode(
  language: Language,
  prefix: string,
  code: string,
  params: Params = {},
): string {
  return translateOptional(language, `${prefix}${code}`, params) ?? code;
}
