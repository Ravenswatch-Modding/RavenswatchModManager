import { modSlugSchema } from '@rsmm/schemas';
import type { QueryClient } from '@tanstack/react-query';
import { create } from 'zustand';
import { useApp } from '../store';
import { t } from './i18n';
import { localModsQueryOptions } from './local-mods-query';
import { type InstallProgress, modIdsOf } from './profile-mods';
import { installModFromIndex, listLocalModsForProfile } from './rsmm';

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
  /** How many of the code's mods the profile has. */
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
 * or has since been removed. The profile is in use while this runs, so whatever
 * the user adds to it meanwhile is kept, even when every download fails.
 * Returns null when `code` is not a profile code.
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

  let landed = 0;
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
      landed++;
    } catch (err) {
      failed.push({ id, error: err instanceof Error ? err.message : String(err) });
    }
  }

  if (!find()) return { profileId: null, name, installed: 0, failed: [] };
  const useless = wanted.length > 0 && landed === 0 && !(await mayHaveOtherMods(profileId, wanted));
  const { profiles, activeProfileId } = useApp.getState();
  // The last profile cannot be deleted; it is kept, without the missing mods.
  if (useless && profiles.length > 1) {
    useApp.getState().deleteProfile(profileId);
    // The user may have deleted the previous profile meanwhile.
    if (activeProfileId === profileId && profiles.some((p) => p.id === previousId))
      useApp.getState().setActiveProfile(previousId);
    return { profileId: null, name, installed: 0, failed };
  }

  // An older folder read must not reconcile away a mod that has just landed.
  await queryClient.cancelQueries({ queryKey: ['rsmm', 'list', profileId] });
  const listed = await queryClient.fetchQuery(localModsQueryOptions(profileId)).catch(() => null);
  // Judged by what failed, not by that listing alone: it may have failed itself.
  // A mod that failed here can still be there, if the user installed it too.
  const onDisk = modIdsOf(listed);
  const missing = failed.filter((f) => !onDisk.has(f.id));
  const missingIds = new Set(missing.map((f) => f.id));
  useApp.getState().pruneMissingMods(
    profileId,
    (find()?.loadOrder ?? []).filter((id) => !missingIds.has(id)),
  );
  return { profileId, name, installed: wanted.length - missing.length, failed: missing };
}

/** Whether the user may have put a mod in the profile while nothing from the code
 *  landed. A folder that cannot be read is not known to be empty. */
async function mayHaveOtherMods(profileId: string, wanted: string[]): Promise<boolean> {
  const listed = await listLocalModsForProfile(profileId).catch(() => null);
  // Read after the listing, so an install that finished meanwhile counts.
  const profile = useApp.getState().profiles.find((p) => p.id === profileId);
  return listed?.length !== 0 || (profile?.loadOrder ?? []).some((id) => !wanted.includes(id));
}
