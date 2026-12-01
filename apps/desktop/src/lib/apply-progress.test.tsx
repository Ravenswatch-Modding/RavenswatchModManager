import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { ApplyProgressToast } from '../components/apply-progress';
import {
  beginApplyProgress,
  describeApplyOutcome,
  dismissApplyOutcome,
  getApplyOutcome,
  getApplyProgress,
  parseApplyProgress,
  reportApplyOutcome,
} from './apply-progress';

const line = (completed = 2, total: number | null = 5, phase = 'installing') =>
  JSON.stringify({ applyProgress: { phase, completed, total } });

describe('apply progress protocol', () => {
  it('accepts counts, zero work, unknown totals and CRLF', () => {
    expect(parseApplyProgress(`${line()}\r\n`)).toEqual({
      phase: 'installing',
      completed: 2,
      total: 5,
    });
    expect(parseApplyProgress(line(0, 0))?.total).toBe(0);
    expect(parseApplyProgress(line(0, null, 'building'))?.total).toBeNull();
  });

  it.each([
    'warning',
    '{}',
    'null',
    '{',
    line(-1),
    line(6),
    line(0, -1),
    line(1.5),
    line(0, 1, 'bogus'),
    '{"applyProgress":{"phase":"installing","completed":0,"total":1e400}}',
    JSON.stringify({ applyProgress: { phase: 'installing', completed: 1 } }),
  ])('ignores invalid or unrelated output: %s', (value) => {
    expect(parseApplyProgress(value)).toBeNull();
  });

  it('keeps another active apply visible and ignores late events', () => {
    const first = beginApplyProgress();
    const second = beginApplyProgress();
    second.onStderr(line());
    first.finish();
    expect(getApplyProgress()?.completed).toBe(2);
    first.onStderr(line(5));
    expect(getApplyProgress()?.completed).toBe(2);
    second.finish();
    expect(getApplyProgress()).toBeNull();
  });

  it('returns to an older active apply if a newer one finishes first', () => {
    const first = beginApplyProgress();
    first.onStderr(line(3));
    const second = beginApplyProgress();
    second.finish();
    expect(getApplyProgress()?.completed).toBe(3);
    first.finish();
  });

  it('exposes phase counts to assistive technology without inventing unknown percentages', () => {
    const run = beginApplyProgress();
    try {
      let markup = renderToStaticMarkup(<ApplyProgressToast />);
      expect(markup).toContain('role="progressbar"');
      expect(markup).not.toContain('aria-valuenow');
      run.onStderr(line());
      markup = renderToStaticMarkup(<ApplyProgressToast />);
      expect(markup).toContain('aria-valuenow="40"');
      expect(markup).toContain('aria-valuetext="2 of 5 files"');
      run.onStderr(line(999, 1000));
      expect(renderToStaticMarkup(<ApplyProgressToast />)).toContain('aria-valuenow="99"');
      run.onStderr(line(0, null, 'finalizing'));
      expect(renderToStaticMarkup(<ApplyProgressToast />)).not.toContain('aria-valuenow');
    } finally {
      run.finish();
    }
    expect(renderToStaticMarkup(<ApplyProgressToast />)).toBe('');
  });
});

describe('apply outcome', () => {
  it('summarises the CLI error lines and keeps the rest as details', () => {
    const stderr = [
      line(0, null, 'preparing'),
      '  [warn] something minor',
      '\u001b[31m[FAIL]\u001b[0m apply-fail-test: cannot read x (Permission denied).',
    ].join('\n');
    const f = describeApplyOutcome(false, 'Plan: 0 apply', stderr, 1);
    expect(f.summary).toBe('[FAIL] apply-fail-test: cannot read x (Permission denied).');
    expect(f.details).toContain('[warn] something minor');
    expect(f.details).toContain('Plan: 0 apply');
    expect(f.details).not.toContain('applyProgress');
  });

  it('falls back to the last line, then to the exit code', () => {
    expect(describeApplyOutcome(false, '', 'Traceback\nKeyError: x', 1).summary).toBe(
      'KeyError: x',
    );
    expect(describeApplyOutcome(false, '', '', 2).summary).toBe('rsmm apply exited with code 2');
  });

  it('summarises a success by its plan line', () => {
    const ok = describeApplyOutcome(true, 'Plan: 3 apply, 146 restore\nState written: x', '', 0);
    expect(ok).toMatchObject({ ok: true, summary: 'Plan: 3 apply, 146 restore' });
    expect(ok.details).toContain('State written: x');
    expect(describeApplyOutcome(true, 'Mods already in sync.', '', 0).summary).toBe(
      'Mods already in sync.',
    );
  });

  it('renders either outcome with collapsed details, and the next apply clears it', () => {
    reportApplyOutcome({ ok: false, summary: '[FAIL] boom', details: 'full log' });
    let markup = renderToStaticMarkup(<ApplyProgressToast />);
    expect(markup).toContain('Apply failed');
    expect(markup).toContain('role="alert"');
    expect(markup).toContain('[FAIL] boom');
    expect(markup).toContain('aria-expanded="false"');
    expect(markup).not.toContain('full log');

    reportApplyOutcome({ ok: true, summary: 'Plan: 3 apply', details: 'full log' });
    markup = renderToStaticMarkup(<ApplyProgressToast />);
    expect(markup).toContain('Mods applied');
    expect(markup).toContain('role="status"');
    expect(markup).toContain('aria-expanded="false"');

    dismissApplyOutcome();
    expect(getApplyOutcome()).toBeNull();

    reportApplyOutcome({ ok: false, summary: 'x', details: '' });
    const run = beginApplyProgress();
    expect(getApplyOutcome()).toBeNull();
    run.finish();
  });
});
