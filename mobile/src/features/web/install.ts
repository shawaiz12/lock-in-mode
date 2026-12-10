/**
 * Where is the web app running (ADR 0042)? Pure: the screen passes what the browser says.
 *
 * iPhone keeps a Safari tab's storage and the Home Screen app's storage apart, and Safari
 * can clear a site's data after 7 days away. So on an iPhone, in the browser, the app asks
 * to be added to the Home Screen BEFORE anything is created. Inside Instagram or TikTok's
 * own browser there's no "Add to Home Screen" at all: open it in Safari first.
 */

export type Where = {
  userAgent: string;
  /** iOS Safari's own flag, true when opened from the Home Screen. */
  standalone: boolean | undefined;
  /** `(display-mode: standalone)` matches: opened as an installed app (any browser). */
  displayStandalone: boolean;
  /** iPads say they're Macs; a touch screen gives them away. */
  maxTouchPoints: number;
};

export type HomeScreenAsk = 'none' | 'add-to-home-screen' | 'open-in-safari';

const IN_APP = /Instagram|FBAN|FBAV|FB_IAB|TikTok|musical_ly|BytedanceWebview|Snapchat|Twitter|LinkedInApp/i;

export function isIos(where: Pick<Where, 'userAgent' | 'maxTouchPoints'>): boolean {
  if (/iPhone|iPad|iPod/.test(where.userAgent)) return true;
  return /Macintosh/.test(where.userAgent) && where.maxTouchPoints > 1; // iPadOS
}

export function isInstalled(where: Pick<Where, 'standalone' | 'displayStandalone'>): boolean {
  return where.standalone === true || where.displayStandalone;
}

/** What to ask before starting, on the web. Android and computers: nothing (their browser
 * storage stays, and Android Chrome offers its own install). */
export function homeScreenAsk(where: Where): HomeScreenAsk {
  if (!isIos(where) || isInstalled(where)) return 'none';
  return IN_APP.test(where.userAgent) ? 'open-in-safari' : 'add-to-home-screen';
}
