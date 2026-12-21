'use client';

import type { ModListItem } from '@rsmm/schemas';
import { CachedImage, UserAvatar } from '@rsmm/ui';
import { Package } from 'lucide-react';
import Link from 'next/link';
import { type KeyboardEvent, type PointerEvent, useRef, useState } from 'react';
import './featured-mod-stack.css';

export type FeaturedHeroMod = Pick<
  ModListItem,
  'id' | 'imageUrl' | 'slug' | 'author' | 'ownerId'
> & {
  title: string;
  description: string;
  avatar?: string | null;
};

function lightCard(event: PointerEvent<HTMLDivElement>) {
  if (
    event.pointerType === 'touch' ||
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
    return;
  const card = event.currentTarget;
  const bounds = card.getBoundingClientRect();
  card.style.setProperty('--x', String((event.clientX - bounds.left) / bounds.width));
  card.style.setProperty('--y', String((event.clientY - bounds.top) / bounds.height));
}

export function FeaturedModStack({ mods }: { mods: FeaturedHeroMod[] }) {
  const [cursor, setCursor] = useState(0);
  const start = useRef<number | null>(null);
  const swiped = useRef(false);
  const wheel = useRef({ time: 0, distance: 0 });
  const focusFront = useRef(false);
  const active = mods.length ? ((cursor % mods.length) + mods.length) % mods.length : 0;
  const current = mods[active];
  if (!current) {
    return (
      <Link href="/registry" className="home-mod-stack-empty">
        <Package size={48} aria-hidden />
        <span>Find your next mod</span>
        <span>Explore the community registry</span>
      </Link>
    );
  }

  function step(direction: number) {
    if (mods.length > 1) setCursor((value) => value + direction);
  }

  function navigate(event: KeyboardEvent) {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
    event.preventDefault();
    focusFront.current = true;
    step(event.key === 'ArrowRight' ? 1 : -1);
  }

  // Keep one card beyond each edge so it can fade in or out without jumping
  // across the stage. The unbounded position stays stable through wraparound.
  const offsets = mods.length > 2 ? [-2, -1, 0, 1, 2] : mods.length === 2 ? [0, 1] : [0];
  return (
    <section className="mod-deck" aria-label="Featured mods" aria-roledescription="carousel">
      <span aria-live="polite" className="sr-only">
        {current.title}, {current.description}
        {current.author && `, by ${current.author}`}, {active + 1} of {mods.length}
      </span>
      <div
        className="mod-deck-stage"
        onWheel={(event) => {
          if (event.ctrlKey) return;
          const delta = event.shiftKey ? event.deltaY || event.deltaX : event.deltaX;
          if (!delta || (!event.shiftKey && Math.abs(delta) < Math.abs(event.deltaY))) return;
          const gesture = wheel.current;
          if (event.timeStamp - gesture.time > 160) gesture.distance = 0;
          gesture.time = event.timeStamp;
          const previous = gesture.distance;
          gesture.distance += delta * (event.deltaMode === 0 ? 1 : 32);
          if (Math.abs(previous) < 36 && Math.abs(gesture.distance) >= 36)
            step(Math.sign(gesture.distance));
        }}
        onPointerDown={(event) => {
          if (!event.isPrimary || event.button !== 0) return;
          start.current = event.clientX;
          swiped.current = false;
          if (event.target instanceof HTMLElement) event.target.setPointerCapture(event.pointerId);
        }}
        onPointerCancel={() => {
          start.current = null;
        }}
        onPointerUp={(event) => {
          if (start.current === null || !event.isPrimary) return;
          const distance = start.current - event.clientX;
          start.current = null;
          if (Math.abs(distance) > 32) {
            swiped.current = true;
            step(Math.sign(distance));
          }
        }}
        onClickCapture={(event) => {
          if (!swiped.current || !event.detail) return;
          event.preventDefault();
          event.stopPropagation();
          swiped.current = false;
        }}
      >
        {offsets.map((offset) => {
          const mod = mods[(active + offset + mods.length) % mods.length];
          if (!mod) return null;
          const position = offset === 0 ? 'front' : offset > 0 ? 'right' : 'left';
          const outside = Math.abs(offset) > 1;
          return (
            <div
              key={cursor + offset}
              className="mod-deck-card"
              data-position={position}
              aria-hidden={outside}
              onPointerMove={lightCard}
              onPointerLeave={({ currentTarget }) => {
                currentTarget.style.removeProperty('--x');
                currentTarget.style.removeProperty('--y');
              }}
            >
              <div className="mod-deck-case" aria-hidden="true">
                <span className="mod-deck-back" />
                <span className="mod-deck-rim" />
                <div className="mod-deck-face">
                  <div className="mod-deck-art" data-mod={mod.slug}>
                    <Package size={40} />
                    {mod.imageUrl && (
                      <CachedImage src={mod.imageUrl} alt="" thumb={828} width={828} height={466} />
                    )}
                  </div>
                  <div className="mod-deck-label">
                    <span className="font-display">{mod.title}</span>
                    <span className="mod-deck-category">{mod.description}</span>
                    {mod.author && (
                      <span className="mod-deck-author">
                        <UserAvatar
                          name={mod.author}
                          image={mod.avatar}
                          className="mod-deck-avatar"
                        />
                        <span>by {mod.author}</span>
                      </span>
                    )}
                  </div>
                </div>
              </div>
              {offset === 0 ? (
                <Link
                  className="mod-deck-hit"
                  href={`/registry/${mod.slug}`}
                  draggable={false}
                  aria-label={`View ${mod.title} in the registry`}
                  onKeyDown={navigate}
                  ref={(link) => {
                    if (link && focusFront.current) {
                      link.focus({ preventScroll: true });
                      focusFront.current = false;
                    }
                  }}
                />
              ) : (
                !outside && (
                  <button
                    type="button"
                    className="mod-deck-hit"
                    aria-label={`Show ${mod.title}`}
                    onKeyDown={navigate}
                    onClick={(event) => {
                      focusFront.current = event.detail === 0;
                      step(offset);
                    }}
                  />
                )
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
