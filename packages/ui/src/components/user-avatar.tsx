'use client';

import { type ReactNode, useState } from 'react';
import { cn } from '../lib/cn';
import { CachedImage } from './cached-image';

/** Account photos and their fallback share one treatment across author metadata and reviews. */
export function UserAvatar({
  name,
  image,
  className,
  fallback,
}: {
  name: string;
  image?: string | null;
  className?: string;
  fallback?: ReactNode;
}) {
  const [failedSource, setFailedSource] = useState<string>();
  return (
    <span
      className={cn(
        'flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-full border border-border bg-muted text-xs font-semibold',
        className,
      )}
      aria-hidden="true"
    >
      {image && image !== failedSource ? (
        <CachedImage
          loading="lazy"
          src={image}
          alt=""
          className="h-full w-full object-cover"
          onError={() => setFailedSource(image)}
        />
      ) : (
        (fallback ?? <span>{name.trim().slice(0, 2).toUpperCase() || '?'}</span>)
      )}
    </span>
  );
}
