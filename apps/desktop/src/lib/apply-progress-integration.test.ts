import { beforeEach, describe, expect, it, vi } from 'vitest';

const sidecar = vi.fn();
vi.mock('@tauri-apps/api/core', () => ({
  invoke: async (cmd: string) => {
    if (cmd === 'rsmm_runtime_env') return { repoRoot: '/repo', path: '/usr/bin' };
    throw new Error('unavailable in test');
  },
}));
vi.mock('@tauri-apps/plugin-shell', () => ({
  Command: { sidecar: (...args: unknown[]) => sidecar(...args), create: vi.fn() },
}));

beforeEach(() => {
  vi.resetModules();
  sidecar.mockReset();
});

async function setup() {
  const stream: {
    stdout?: (chunk: string) => void;
    stderr?: (chunk: string) => void;
    close?: (event: { code: number }) => void;
  } = {};
  sidecar.mockImplementation(() => ({
    stdout: {
      on: (_event: string, cb: (chunk: string) => void) => {
        stream.stdout = cb;
      },
    },
    stderr: {
      on: (_event: string, cb: (chunk: string) => void) => {
        stream.stderr = cb;
      },
    },
    on: (event: string, cb: (event: { code: number }) => void) => {
      if (event === 'close') stream.close = cb;
    },
    spawn: async () => ({ pid: 123, kill: vi.fn(async () => {}) }),
  }));
  const { applyMods } = await import('./rsmm');
  const { getApplyProgress } = await import('./apply-progress');
  return { applyMods, getApplyProgress, stream };
}

describe('apply lifecycle', () => {
  it('streams split CRLF events, retains diagnostics and clears after success', async () => {
    const { applyMods, getApplyProgress, stream } = await setup();
    const onStderr = vi.fn();
    const run = applyMods({ onStderr });
    expect(getApplyProgress()?.total).toBeNull();
    await vi.waitFor(() => expect(stream.close).toBeDefined());
    stream.stderr?.('{"applyProgress":{"phase":"installing","completed":');
    stream.stderr?.('3,"total":10}}\r\nwarning\n');
    expect(getApplyProgress()).toEqual({ phase: 'installing', completed: 3, total: 10 });
    expect(onStderr).toHaveBeenCalledWith('warning');
    stream.stdout?.('{"ok":true,"code":0,"stdout":"done","stderr":""}');
    stream.close?.({ code: 0 });
    expect((await run)?.ok).toBe(true);
    expect(getApplyProgress()).toBeNull();
  });

  it.each([true, false])('clears on %s process/result failure', async (processFailure) => {
    const { applyMods, getApplyProgress, stream } = await setup();
    const run = applyMods();
    const checked = processFailure
      ? expect(run).rejects.toThrow()
      : expect(run).resolves.toMatchObject({ ok: false });
    await vi.waitFor(() => expect(stream.close).toBeDefined());
    stream.stdout?.('{"ok":false,"code":1,"stdout":"","stderr":"failed"}');
    stream.close?.({ code: processFailure ? 1 : 0 });
    await checked;
    expect(getApplyProgress()).toBeNull();
  });

  it('clears on timeout when no progress stream is available', async () => {
    const { applyMods, getApplyProgress } = await setup();
    await expect(applyMods({ timeoutMs: 20 })).rejects.toThrow('timed out');
    expect(getApplyProgress()).toBeNull();
  });

  it('clears on cancellation', async () => {
    const { applyMods, getApplyProgress, stream } = await setup();
    const controller = new AbortController();
    const run = applyMods({ signal: controller.signal });
    const checked = expect(run).rejects.toThrow();
    await vi.waitFor(() => expect(stream.close).toBeDefined());
    controller.abort();
    await checked;
    expect(getApplyProgress()).toBeNull();
  });
});
