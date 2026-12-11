'use client';

import { createContext, useContext, useEffect, useRef, useState } from 'react';
import type { ComponentProps, ReactNode, SyntheticEvent } from 'react';
import {
  IMAGE_MAX_AGE,
  type ThumbnailWidth,
  cacheableImageUrl,
  imageCache,
  thumbnailUrl,
} from '../lib/image-cache';

// Blob URLs already resolved this session. Without it every remount (switching
// screens) rendered an empty <img> until IndexedDB answered, so cards flashed
// their name with no icon. ponytail: entries live for the session, capped by
// count; revoking an evicted URL is safe because a shown <img> keeps its decode.
const MEMORY_MAX = 256;
const memory = new Map<string, { url: string; at: number }>();
function remember(src: string, blob: Blob): string {
  const old = memory.get(src);
  if (old) URL.revokeObjectURL(old.url);
  memory.delete(src);
  const url = URL.createObjectURL(blob);
  memory.set(src, { url, at: Date.now() });
  if (memory.size > MEMORY_MAX) {
    const [oldest, entry] = memory.entries().next().value as [string, { url: string }];
    URL.revokeObjectURL(entry.url);
    memory.delete(oldest);
  }
  return url;
}

const ImageCacheContext = createContext(false);

/** The website caches native image requests in its worker; WebViews use IDB. */
export function ImageCacheProvider({ children }: { children: ReactNode }) {
  return <ImageCacheContext.Provider value>{children}</ImageCacheContext.Provider>;
}

export function CachedImage({
  thumb,
  ...props
}: ComponentProps<'img'> & {
  /** Show a resized copy this wide; falls back to the original if it fails. */
  thumb?: ThumbnailWidth;
}) {
  const original = props.src;
  const thumbnail =
    thumb && typeof original === 'string' ? thumbnailUrl(original, thumb) : original;
  const [failedThumb, setFailedThumb] = useState<string>();
  if (thumbnail === original || failedThumb === thumbnail) return <PlainImage {...props} />;
  return (
    <PlainImage
      {...props}
      key={thumbnail}
      src={thumbnail}
      onError={() => setFailedThumb(thumbnail)}
    />
  );
}

function PlainImage({ src, alt, loading, onError, ...props }: ComponentProps<'img'>) {
  const enabled = useContext(ImageCacheContext);
  const cached = enabled && typeof src === 'string' && cacheableImageUrl(src);
  const element = useRef<HTMLImageElement>(null);
  const [resolved, setResolved] = useState<{ source: string; url: string }>();
  const known = cached && src ? memory.get(src) : undefined;

  // biome-ignore lint/correctness/useExhaustiveDependencies: `known` is read once per source
  useEffect(() => {
    if (!cached || !src) return;
    if (known && Date.now() - known.at < IMAGE_MAX_AGE) return;
    let disposed = false;
    const show = (blob: Blob | undefined) => {
      if (disposed) return;
      setResolved({ source: src, url: blob ? remember(src, blob) : src });
    };
    const load = () => void imageCache.load(src, show).then(show);
    let observer: IntersectionObserver | undefined;
    if (loading === 'lazy' && element.current && typeof IntersectionObserver !== 'undefined') {
      observer = new IntersectionObserver(
        (entries) => {
          if (entries.some((entry) => entry.isIntersecting)) {
            observer?.disconnect();
            load();
          }
        },
        { rootMargin: '300px' },
      );
      observer.observe(element.current);
    } else load();
    return () => {
      disposed = true;
      observer?.disconnect();
    };
  }, [cached, src, loading]);

  const displaySrc = cached
    ? resolved?.source === src
      ? resolved.url
      : memory.get(src as string)?.url
    : src;
  // A server-rendered <img> can fail before React hydrates, and React never
  // replays that error event. Without this, a failed thumbnail on the website
  // never falls back to the original and the card stays blank.
  // biome-ignore lint/correctness/useExhaustiveDependencies: run once per source; onError is a fresh closure each render
  useEffect(() => {
    const img = element.current;
    if (!cached && img?.complete && img.naturalWidth === 0 && img.getAttribute('src'))
      onError?.({ currentTarget: img, target: img } as unknown as SyntheticEvent<HTMLImageElement>);
  }, [displaySrc]);
  return (
    <img
      {...props}
      alt={alt}
      ref={element}
      loading={loading}
      src={displaySrc}
      onError={(event) => {
        // CORS, private mode and a corrupt disk entry must still allow the
        // ordinary <img> path and the caller's existing unavailable state.
        if (cached && src && displaySrc !== src) setResolved({ source: src, url: src });
        else onError?.(event);
      }}
    />
  );
}
