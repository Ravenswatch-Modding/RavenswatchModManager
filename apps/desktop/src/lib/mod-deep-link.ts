/**
 * The mod slug a deep link points at, or null when the link is not a mod link.
 *
 * The website's "Open in mod manager" button links to `rsmm://mods/<slug>`.
 * The desktop app registers the `rsmm://` scheme, but until now it only acted
 * on `rsmm://desktop-auth` links and dropped mod links on the floor, so the
 * button opened the app (or did nothing visible) without showing the mod.
 */
export function modSlugFromDeepLink(raw: string): string | null {
  try {
    const url = new URL(raw);
    if (url.protocol !== 'rsmm:') return null;
    // rsmm://mods/<slug> parses with host "mods" and pathname "/<slug>".
    if (url.host !== 'mods') return null;
    const slug = decodeURIComponent(url.pathname.replace(/^\/+/, '')).trim();
    if (!slug || slug.includes('/')) return null;
    return slug;
  } catch {
    // URL accepts malformed percent escapes; decoding them can still throw.
    return null;
  }
}
