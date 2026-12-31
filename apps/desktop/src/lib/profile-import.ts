import { modSlugSchema } from '@rsmm/schemas';
import type { QueryClient } from '@tanstack/react-query';
import { create } from 'zustand';
import { useApp } from '../store';
import { t } from './i18n';
import { localModsQueryOptions } from './local-mods-query';
import type { InstallProgress } from './profile-mods';
import { installModFromIndex } from './rsmm';

/**
 * Whether the import dialog is open.
 *
 * The dialog is mounted at the app root, not in the profile picker that opens
 * it: the Library swaps its whole layout when a profile's first mod lands,
 * which would unmount a dialog living there in the middle of an import.
 */
export const useProfileImport = create<{ open: boolean; setOpen: (open: boolean) => void }>(
  (set) => ({ open: false, setOpen: (open) => set({ open }) }),
);

export interface ImportFailure {
  id: string;
  error: string;
}

export interface ProfileImport {
  /** Null when no profile is left: no mod could be downloaded, or the user
   *  deleted the profile meanwhile (then `failed` is empty). */
  profileId: string | null;
  /** The new profile's name. */
  name: string;
  installed: number;
  failed: ImportFailure[];
}

/**
 * Turn a share code into a profile and download its mods.
 *
 * A code only lists mods, and the Library hides a listed mod whose folder is
 * missing, so importing the row alone gives a profile that looks empty.
 *
 * The downloads go straight into the new profile's folder. `installMod` is not
 * used, because it turns a mod on and the code says which ones are off. One mod
 * failing does not stop the rest: a code can name a mod that was never published
 * or has since been removed. Returns null when `code` is not a profile code.
 */
export async function importProfileWithMods(
  code: string,
  queryClient: QueryClient,
  onProgress?: (progress: InstallProgress) => void,
): Promise<ProfileImport | null> {
  const previousId = useApp.getState().activeProfileId;
  const profileId = useApp.getState().importProfile(code);
  if (profileId === null) return null;
  const find = () => useApp.getState().profiles.find((p) => p.id === profileId);
  const wanted = find()?.loadOrder ?? [];
  const name = find()?.name ?? '';

  const landed: string[] = [];
  const failed: ImportFailure[] = [];
  for (const [index, id] of wanted.entries()) {
    // The dialog can be closed while this runs, and the profile deleted.
    if (!find()) break;
    onProgress?.({ value: index, max: wanted.length, slug: id });
    try {
      // The id comes from a pasted code and becomes a command-line argument.
      if (!modSlugSchema.safeParse(id).success) throw new Error(t('This mod is not on Browse.'));
      const result = await installModFromIndex(id, profileId);
      if (!result?.ok)
        throw new Error(result?.error ?? t('failed to install {slug}', { slug: id }));
      landed.push(id);
    } catch (err) {
      failed.push({ id, error: err instanceof Error ? err.message : String(err) });
    }
  }

  if (!find()) return { profileId: null, name, installed: 0, failed: [] };
  if (wanted.length > 0 && landed.length === 0) {
    const wasActive = useApp.getState().activeProfileId === profileId;
    useApp.getState().deleteProfile(profileId);
    if (wasActive) useApp.getState().setActiveProfile(previousId);
    return { profileId: null, name, installed: 0, failed };
  }

  // An older folder read must not reconcile away a mod that has just landed.
  await queryClient.cancelQueries({ queryKey: ['rsmm', 'list', profileId] });
  await queryClient.fetchQuery(localModsQueryOptions(profileId)).catch(() => null);
  // Judged by what failed, not by that listing: it may have failed itself.
  const missing = new Set(failed.map((f) => f.id));
  useApp.getState().pruneMissingMods(
    profileId,
    (find()?.loadOrder ?? []).filter((id) => !missing.has(id)),
  );
  return { profileId, name, installed: landed.length, failed };
}
