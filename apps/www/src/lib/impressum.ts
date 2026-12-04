import { getApiUrl } from './api-url';

export interface Impressum {
  configured: boolean;
  name?: string;
  address?: string;
  email?: string;
}

// Provider identity is served from the API (env-configured) rather than
// hardcoded, so it never lands in git history — see apps/api/src/env.ts.
export async function getImpressum(): Promise<Impressum> {
  try {
    const res = await fetch(`${getApiUrl()}/api/legal/impressum`, { next: { revalidate: 3600 } });
    return await res.json();
  } catch {
    return { configured: false };
  }
}
