'use client';

import { usePathname } from 'next/navigation';
import Script from 'next/script';
import { ADS_ENABLED, adsAllowed } from '../../lib/ads';

/**
 * Google AdSense loader (Auto Ads), mounted only on the routes `adsAllowed`
 * lists. Production only: Google rejects the script from localhost/preview.
 * Website only, never the desktop app.
 */
export function AdsLoader() {
  const pathname = usePathname();
  if (!ADS_ENABLED || process.env.NODE_ENV !== 'production' || !adsAllowed(pathname)) return null;
  return (
    <Script
      id="adsbygoogle-init"
      strategy="afterInteractive"
      async
      crossOrigin="anonymous"
      src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-9139637424510522"
    />
  );
}

type GoogleFc = { callbackQueue?: Array<() => void>; showRevocationMessage?: () => void };

/**
 * Reopens Google's consent message (AdSense Privacy & messaging) so a visitor
 * can withdraw or change consent as easily as they gave it. Needs the GDPR
 * message turned on in the AdSense dashboard; without it the queue is never
 * drained and the button does nothing.
 */
export function CookieSettingsButton() {
  const open = () => {
    const w = window as unknown as { googlefc?: GoogleFc };
    w.googlefc = w.googlefc ?? {};
    w.googlefc.callbackQueue = w.googlefc.callbackQueue ?? [];
    w.googlefc.callbackQueue.push(() => w.googlefc?.showRevocationMessage?.());
  };
  return (
    <button
      type="button"
      onClick={open}
      className="underline underline-offset-2 hover:text-foreground"
    >
      Privacy and cookie settings
    </button>
  );
}
