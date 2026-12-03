'use client';

import { Spinner } from '@rsmm/ui';
import { useQuery } from '@tanstack/react-query';
import { BarChart3 } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, LabelList, XAxis, YAxis } from 'recharts';
import { api } from '../../lib/api';

import { type ChartConfig, ChartContainer, ChartTooltip, ChartTooltipContent } from './chart';
import './mod-stats.css';

const ink = 'hsl(var(--text-secondary))';

export function ModStats({ slug }: { slug: string }) {
  const stats = useQuery({
    queryKey: ['mods', 'stats', slug],
    queryFn: () => api.mods.stats(slug, 30),
    retry: false,
  });
  const data = stats.data;
  const chartConfig = {
    recent: {
      label: `Last ${data?.days ?? 30} days`,
      color: 'color-mix(in srgb, hsl(var(--crimson)) 72%, hsl(var(--parchment)))',
    },
    earlier: { label: 'Earlier', color: 'hsl(var(--ash))' },
  } satisfies ChartConfig;
  const hasSplit = data?.perVersion.every((row) => row.recent !== undefined);
  const rows = data?.perVersion.map((row) => ({
    ...row,
    earlier: hasSplit ? row.count - (row.recent ?? 0) : row.count,
    recentOnlyTotal: row.recent === row.count ? row.count : undefined,
  }));

  return (
    <section className="min-w-0 space-y-4">
      <div className="flex items-center gap-2">
        <BarChart3 className="h-4 w-4 text-muted-foreground" aria-hidden />
        <h2 className="text-lg font-semibold">Analytics</h2>
      </div>
      {stats.isLoading ? (
        <Spinner />
      ) : stats.isError ? (
        <p className="text-sm text-muted-foreground">Stats unavailable.</p>
      ) : (
        data && (
          <div className="mod-stats-card rounded-lg border bg-card p-4 sm:p-6">
            <div className="mod-stats-overview">
              <dl className="mod-stats-totals">
                <div>
                  <dt className="text-sm text-muted-foreground">Total downloads</dt>
                  <dd className="text-3xl font-semibold leading-tight tabular-nums">
                    {data.totalDownloads.toLocaleString()}
                  </dd>
                </div>
                <div>
                  <dt className="text-sm text-muted-foreground">Last {data.days} days</dt>
                  <dd className="text-3xl font-semibold leading-tight tabular-nums">
                    {data.series.reduce((sum, row) => sum + row.count, 0).toLocaleString()}
                  </dd>
                </div>
              </dl>
              {rows && rows.length > 0 && (
                <div className="mod-stats-versions min-w-0 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-semibold">Downloads by version</h3>
                    {hasSplit && (
                      <div className="flex gap-4 text-xs text-muted-foreground">
                        {[
                          [chartConfig.recent.label, chartConfig.recent.color],
                          [chartConfig.earlier.label, chartConfig.earlier.color],
                        ].map(([label, color]) => (
                          <span key={label} className="flex items-center gap-1.5">
                            <span
                              className="size-2 rounded-sm"
                              style={{ backgroundColor: color }}
                            />
                            {label}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="w-full overflow-y-auto" style={{ maxHeight: 440 }}>
                    <ChartContainer config={chartConfig} height={rows.length * 32 + 28}>
                      <BarChart
                        accessibilityLayer
                        title="Downloads by version"
                        data={rows}
                        layout="vertical"
                        barSize={14}
                        margin={{ top: 2, right: 48, bottom: 0, left: 0 }}
                      >
                        <CartesianGrid
                          horizontal={false}
                          stroke="hsl(var(--border))"
                          strokeDasharray="3 4"
                        />
                        <XAxis
                          type="number"
                          allowDecimals={false}
                          axisLine={false}
                          tickLine={false}
                          tick={{ fill: ink, fontSize: 12 }}
                          height={24}
                        />
                        <YAxis
                          type="category"
                          dataKey="version"
                          interval={0}
                          width={68}
                          axisLine={false}
                          tickLine={false}
                          tick={{ fill: ink, fontSize: 13 }}
                          tickFormatter={(version: string) =>
                            version.length > 10 ? `${version.slice(0, 9)}…` : version
                          }
                        />
                        <ChartTooltip
                          cursor={{ fill: 'hsl(var(--muted) / 0.2)' }}
                          content={<ChartTooltipContent />}
                        />
                        {hasSplit && (
                          <Bar
                            dataKey="recent"
                            name={chartConfig.recent.label}
                            stackId="downloads"
                            fill="var(--color-recent)"
                            isAnimationActive={false}
                          >
                            <LabelList
                              dataKey="recentOnlyTotal"
                              position="right"
                              fill="hsl(var(--foreground))"
                              fontSize={13}
                            />
                          </Bar>
                        )}
                        <Bar
                          dataKey="earlier"
                          name={hasSplit ? chartConfig.earlier.label : 'All time'}
                          stackId="downloads"
                          fill="var(--color-earlier)"
                          isAnimationActive={false}
                        >
                          <LabelList
                            dataKey="count"
                            position="right"
                            fill="hsl(var(--foreground))"
                            fontSize={13}
                          />
                        </Bar>
                      </BarChart>
                    </ChartContainer>
                  </div>
                </div>
              )}
            </div>
            {data.series.length > 0 ? (
              <details className="mt-4 border-t pt-3 text-sm">
                <summary className="cursor-pointer text-muted-foreground">
                  Daily downloads · last {data.days} days
                </summary>
                <dl className="mod-stats-daily mt-3 text-muted-foreground">
                  {data.series.map((row) => (
                    <div key={row.day} className="flex items-baseline justify-between gap-4 py-1">
                      <dt>{row.day}</dt>
                      <dd className="text-right tabular-nums">{row.count.toLocaleString()}</dd>
                    </div>
                  ))}
                </dl>
              </details>
            ) : (
              <p className="mt-4 text-sm text-muted-foreground">
                No downloads in the last {data.days} days yet.
              </p>
            )}
          </div>
        )
      )}
    </section>
  );
}
