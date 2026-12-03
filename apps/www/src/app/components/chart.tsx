// Adapted from shadcn/ui's chart primitives for the registry's Tailwind theme.
import type { CSSProperties, ComponentProps } from 'react';
import { ResponsiveContainer, Tooltip } from 'recharts';

export type ChartConfig = Record<string, { label: string; color: string }>;

export function ChartContainer({
  config,
  height,
  children,
}: {
  config: ChartConfig;
  height: number;
  children: ComponentProps<typeof ResponsiveContainer>['children'];
}) {
  const colors = Object.fromEntries(
    Object.entries(config).map(([key, item]) => [`--color-${key}`, item.color]),
  );
  return (
    <div
      data-slot="chart"
      className="w-full text-xs"
      style={{ ...colors, height } as CSSProperties}
    >
      <ResponsiveContainer width="100%" height="100%">
        {children}
      </ResponsiveContainer>
    </div>
  );
}

export const ChartTooltip = Tooltip;
export function ChartTooltipContent({
  active,
  label,
  payload,
}: {
  active?: boolean;
  label?: string | number;
  payload?: ReadonlyArray<{ name?: string | number; color?: string; value?: unknown }>;
}) {
  if (!active || !payload?.length) return null;
  return (
    <output className="grid min-w-36 gap-1.5 rounded-lg border bg-popover px-3 py-2 text-xs shadow-xl">
      <strong>Version {label}</strong>
      {payload.map((item) => (
        <div key={item.name} className="flex items-center gap-2">
          <span className="size-2 rounded-sm" style={{ backgroundColor: item.color }} />
          <span className="text-muted-foreground">{item.name}</span>
          <span className="ml-auto font-medium tabular-nums">
            {Number(item.value).toLocaleString()}
          </span>
        </div>
      ))}
    </output>
  );
}
