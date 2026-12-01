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
  // A new apply replaces the last outcome: its own is what matters now.
  outcome = null;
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

/** How the last apply ended, until it is dismissed or another apply starts. */
export interface ApplyOutcome {
  ok: boolean;
  /** Failure: the CLI's `[FAIL]` / `[error]` lines, or its last line.
   *  Success: its plan line ("Plan: 3 apply, 0 restore"), or empty. */
  summary: string;
  /** Everything the CLI printed, minus progress records, for the details view. */
  details: string;
}

let outcome: ApplyOutcome | null = null;

export const getApplyOutcome = () => outcome;

function setOutcome(next: ApplyOutcome | null): void {
  if (next === outcome) return;
  outcome = next;
  for (const listener of listeners) listener();
}

export const dismissApplyOutcome = () => setOutcome(null);
export const reportApplyOutcome = (next: ApplyOutcome) => setOutcome(next);

// biome-ignore lint/suspicious/noControlCharactersInRegex: strips ANSI colour codes
const ANSI = /\u001b\[[0-9;]*m/g;

function outputLines(stdout: string, stderr: string): string[] {
  return `${stderr}\n${stdout}`
    .replace(ANSI, '')
    .split('\n')
    .map((line) => line.trimEnd())
    .filter((line) => line.trim() && !parseApplyProgress(line));
}

/** Turn an apply's output into what the notification shows. */
export function describeApplyOutcome(
  ok: boolean,
  stdout: string,
  stderr: string,
  code: number | null,
): ApplyOutcome {
  const lines = outputLines(stdout, stderr);
  const details = lines.join('\n');
  if (ok) {
    const plan = lines.find((line) => /^\s*(Plan:|Mods already in sync)/.test(line))?.trim();
    return { ok, summary: plan ?? '', details };
  }
  const errors = lines.filter((line) => /\[(FAIL|error|ERROR)\]/.test(line)).map((l) => l.trim());
  return {
    ok,
    summary:
      errors.join('\n') ||
      lines.at(-1)?.trim() ||
      `rsmm apply exited with code ${code ?? 'unknown'}`,
    details,
  };
}
