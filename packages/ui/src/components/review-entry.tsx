import type { ReactNode } from 'react';

export function ReviewEntry({
  avatar,
  byline,
  date,
  locale,
  title,
  body,
  children,
}: {
  avatar: ReactNode;
  byline: ReactNode;
  date?: string | null;
  locale: string;
  title?: string | null;
  body?: string | null;
  children?: ReactNode;
}) {
  return (
    <div className="flex items-start gap-3">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-full border border-border bg-muted text-xs font-semibold">
        {avatar}
      </div>
      <div className="min-w-0 flex-1 break-words">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          {byline}
          {date ? (
            <time dateTime={date} className="font-mono text-xs text-muted-foreground">
              {new Date(date).toLocaleDateString(locale)}
            </time>
          ) : null}
        </div>
        {title ? <p className="mt-1 text-sm font-semibold">{title}</p> : null}
        {body ? (
          <p className="mt-1 whitespace-pre-wrap text-sm text-muted-foreground">{body}</p>
        ) : null}
        {children}
      </div>
    </div>
  );
}
