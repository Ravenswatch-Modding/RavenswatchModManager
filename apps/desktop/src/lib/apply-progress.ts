/** Apply reports completed files per phase; cooking and commit have no known total. */
export type ApplyPhase = 'preparing' | 'building' | 'restoring' | 'installing' | 'finalizing';
export interface ApplyProgress {
  phase: ApplyPhase;
  completed: number;
  total: number | null;
}

const phases = new Set<string>(['preparing', 'building', 'restoring', 'installing', 'finalizing']);

export function parseApplyProgress(line: string): ApplyProgress | null {
  try {
    const value = JSON.parse(line)?.applyProgress;
    if (
      !value ||
      !phases.has(value.phase) ||
      !Number.isSafeInteger(value.completed) ||
      value.completed < 0 ||
      (value.total !== null &&
        (!Number.isSafeInteger(value.total) || value.total < value.completed))
    ) {
      return null;
    }
    return { phase: value.phase, completed: value.completed, total: value.total };
  } catch {
    return null;
  }
}

const runs = new Map<symbol, ApplyProgress>();
const listeners = new Set<() => void>();
let current: ApplyProgress | null = null;

export const getApplyProgress = () => current;
export function subscribeApplyProgress(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
function publish(): void {
  const next = [...runs.values()].at(-1) ?? null;
  if (next === current) return;
  current = next;
  for (const listener of listeners) listener();
}

/** Keep overlapping requests separate so a late completion cannot clear another apply. */
export function beginApplyProgress() {
  const id = Symbol('apply');
  runs.set(id, { phase: 'preparing', completed: 0, total: null });
  publish();
  return {
    onStderr(line: string) {
      const progress = parseApplyProgress(line);
      if (!progress || !runs.has(id)) return;
      runs.set(id, progress);
      publish();
    },
    finish() {
      runs.delete(id);
      publish();
    },
  };
}
