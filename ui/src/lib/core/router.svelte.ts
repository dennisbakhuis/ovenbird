import {
  buildHash,
  parseLocation,
  redirectFor,
  startsAtTop,
  type Location,
  type Route,
} from './location';

export {
  ADVANCED_TABS,
  buildHash,
  INSIGHT_TABS,
  isNewPage,
  parseLocation,
  parseRoute,
  redirectFor,
  ROUTES,
  startsAtTop,
  STATUS_TABS,
  tabHash,
  tabOf,
} from './location';
export type { AdvancedTab, InsightTab, Location, Route, StatusTab } from './location';

/**
 * Show an old route's new hash in the address bar without adding a history entry.
 */
function redirect(): void {
  const target = redirectFor(window.location.hash);
  if (target) history.replaceState(history.state, '', target);
}

class Router {
  location = $state<Location>(parseLocation(typeof window === 'undefined' ? '' : location.hash));

  get route(): Route {
    return this.location.route;
  }

  constructor() {
    if (typeof window !== 'undefined') {
      redirect();
      window.addEventListener('hashchange', () => {
        redirect();
        const previous = this.location;
        this.location = parseLocation(window.location.hash);
        if (startsAtTop(previous, this.location)) window.scrollTo({ top: 0, left: 0 });
      });
    }
  }

  navigate(route: Route, sub: string[] = [], query: Record<string, string | undefined> = {}): void {
    window.location.hash = buildHash(route, sub, query);
  }
}

export const router = new Router();
