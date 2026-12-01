import type { QueryClient } from '@tanstack/react-query';
import { invoke } from '@tauri-apps/api/core';
import { useApp } from '../store';
import { t } from './i18n';
import { localModsQueryOptions } from './local-mods-query';
import { inTauri } from './platform';
import { installLocalMod } from './rsmm';

/** Capture the profile before opening the picker; cancellation does no work. */
export async function importLocalMod(
  profileId: string,
  queryClient: QueryClient,
): Promise<string | null> {
  if (!inTauri()) {
    throw new Error(t('Open the desktop app to install a ZIP from your computer.'));
  }
  const path = await invoke<string | null>('pick_mod_archive', { title: t('Install from ZIP') });
  if (!path) return null;
  const result = await installLocalMod(path, profileId);
  if (!result?.ok || !result.slug) {
    throw new Error(result?.error || t('Could not install the selected mod.'));
  }
  // An older folder read must not reconcile away the newly installed mod.
  await queryClient.cancelQueries({ queryKey: ['rsmm', 'list', profileId] });
  // A failed refresh does not undo a successful disk install. Keep it in the
  // profile so the next Library read can recover its metadata.
  const local = await queryClient.fetchQuery(localModsQueryOptions(profileId)).catch(() => null);
  useApp.getState().installMod(result.slug, profileId, result.slug);
  if (local) useApp.getState().syncLocalMods(local, profileId);
  return result.name || result.slug;
}
