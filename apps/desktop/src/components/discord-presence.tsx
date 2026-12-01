import { invoke } from '@tauri-apps/api/core';
import { useEffect, useRef } from 'react';
import { inTauri } from '../lib/platform';
import { isEnabledIn, useApp } from '../store';
import { type LaunchMode, useLaunch } from './launch';

export interface PresenceActivity {
  details: string;
  state?: string;
  /** Unix seconds, for Discord's "elapsed" counter. */
  start?: number;
}

/**
 * What Discord friends see. Deliberately the state and a count only: no
 * profile names and no mod names, which can be personal. English on purpose:
 * the people reading it are the user's friends, whose language the app
 * cannot know.
 */
export function presenceFor(
  running: LaunchMode | null,
  enabledMods: number,
  start?: number,
): PresenceActivity {
  const mods = `${enabledMods} ${enabledMods === 1 ? 'mod' : 'mods'}`;
  if (running === 'modded') return { details: 'Playing modded', state: mods, start };
  if (running === 'vanilla') return { details: 'Playing vanilla', start };
  return { details: 'Managing mods', state: `${mods} enabled` };
}

/** Keeps Discord Rich Presence in step with the app. Renders nothing. */
export function DiscordPresence() {
  const optedIn = useApp((s) => s.settings.discordPresence);
  const enabledMods = useApp((s) => {
    const p = s.profiles.find((x) => x.id === s.activeProfileId);
    return p ? p.loadOrder.filter((id) => isEnabledIn(p, id)).length : 0;
  });
  const { running } = useLaunch();
  const startedAt = useRef<number | undefined>(undefined);

  useEffect(() => {
    if (!inTauri()) return;
    if (running && startedAt.current === undefined) {
      startedAt.current = Math.floor(Date.now() / 1000);
    } else if (!running) {
      startedAt.current = undefined;
    }
    // Turning the setting off sends `null`, which clears the activity at once
    // rather than leaving the last one up until RSMM closes.
    const activity = optedIn ? presenceFor(running, enabledMods, startedAt.current) : null;
    // Discord not running is normal; the next change tries again.
    invoke('set_discord_presence', { activity }).catch(() => {});
  }, [optedIn, running, enabledMods]);

  return null;
}
