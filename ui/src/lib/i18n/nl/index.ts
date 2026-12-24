import type { Dictionary } from '$lib/i18n';
import { board as nlBoard } from './board';
import { activity as nlActivity } from './activity';
import { setup as nlSetup } from './setup';
import { status as nlStatus } from './status';
import { advice as nlAdvice } from './advice';
import { codes as nlCodes } from './codes';
import { data as nlData } from './data';
import { replay as nlReplay } from './replay';
import { fields as nlFields } from './fields';
import { features as nlFeatures } from './features';
import { help as nlHelp } from './help';
import { home as nlHome } from './home';
import { hotwater as nlHotwater } from './hotwater';
import { integrations as nlIntegrations } from './integrations';
import { notify as nlNotify } from './notify';
import { insight as nlInsight } from './insight';
import { pump as nlPump } from './pump';
import { settings as nlSettings } from './settings';
import { setpoint as nlSetpoint } from './setpoint';
import { shell as nlShell } from './shell';
import { system as nlSystem } from './system';
import { shadow as nlShadow } from './shadow';
import { trial as nlTrial } from './trial';
import { house as nlHouse } from './house';
import { weather as nlWeather } from './weather';
import { schedule as nlSchedule } from './schedule';
import { access as nlAccess } from './access';
import { housecurve as nlHousecurve } from './housecurve';

export const nl: Dictionary = {
  ...nlShell,
  ...nlHome,
  ...nlSetpoint,
  ...nlActivity,
  ...nlSetup,
  ...nlStatus,
  ...nlSystem,
  ...nlSettings,
  ...nlFields,
  ...nlFeatures,
  ...nlWeather,
  ...nlPump,
  ...nlInsight,
  ...nlCodes,
  ...nlHelp,
  ...nlAdvice,
  ...nlShadow,
  ...nlTrial,
  ...nlHouse,
  ...nlData,
  ...nlReplay,
  ...nlHotwater,
  ...nlIntegrations,
  ...nlNotify,
  ...nlBoard,
  ...nlSchedule,
  ...nlAccess,
  ...nlHousecurve,
};
