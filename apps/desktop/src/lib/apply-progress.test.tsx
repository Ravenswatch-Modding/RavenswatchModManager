import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { ApplyProgressBanner } from '../components/apply-progress';
import { beginApplyProgress, getApplyProgress, parseApplyProgress } from './apply-progress';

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
      let markup = renderToStaticMarkup(<ApplyProgressBanner />);
      expect(markup).toContain('role="progressbar"');
      expect(markup).not.toContain('aria-valuenow');
      run.onStderr(line());
      markup = renderToStaticMarkup(<ApplyProgressBanner />);
      expect(markup).toContain('aria-valuenow="40"');
      expect(markup).toContain('aria-valuetext="2 of 5 files"');
      run.onStderr(line(999, 1000));
      expect(renderToStaticMarkup(<ApplyProgressBanner />)).toContain('aria-valuenow="99"');
      run.onStderr(line(0, null, 'finalizing'));
      expect(renderToStaticMarkup(<ApplyProgressBanner />)).not.toContain('aria-valuenow');
    } finally {
      run.finish();
    }
    expect(renderToStaticMarkup(<ApplyProgressBanner />)).toBe('');
  });
});
