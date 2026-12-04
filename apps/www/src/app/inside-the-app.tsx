'use client';

import { ChevronDown, CirclePlay } from 'lucide-react';
import { useState } from 'react';
import './inside-the-app.css';

const slides = [
  {
    title: 'Install mods',
    src: '/screens/showcase-install.jpg',
    alt: 'Install buttons on mod cards in the desktop registry',
  },
  {
    title: 'Enable',
    src: '/screens/showcase-enable.jpg',
    alt: 'Enabled and disabled mods in the Library',
  },
  {
    title: 'Launch and play',
    src: '/media/ravenswatch-hero.webp',
    alt: 'Ravenswatch gameplay with the desktop Launch Modded control in the lower left',
    showLaunchControl: true,
  },
  {
    title: 'Create profiles',
    src: '/screens/showcase-profiles.jpg',
    alt: 'The New profile dialog with Co-op run entered as the profile name',
  },
];

export function InsideTheApp() {
  const [active, setActive] = useState(0);
  const slide = slides[active];

  return (
    <section id="inside-the-app" className="app-showcase" aria-label="Inside the app">
      <div className="container mx-auto px-6">
        <fieldset className="grid grid-cols-2 border-b border-parchment/20 sm:grid-cols-4">
          <legend className="sr-only">Choose an app preview</legend>
          {slides.map(({ title }, index) => (
            <label
              key={title}
              className="app-showcase-choice"
              onPointerMove={(event) => {
                if (event.pointerType === 'touch') return;
                const choice = event.currentTarget;
                const offset =
                  event.clientX - choice.getBoundingClientRect().left - choice.clientWidth / 2;
                choice.style.setProperty('--glow-offset', `${offset}px`);
              }}
              onPointerLeave={(event) => event.currentTarget.style.removeProperty('--glow-offset')}
            >
              <input
                className="peer sr-only"
                type="radio"
                name="app-preview"
                checked={active === index}
                onChange={() => setActive(index)}
                aria-controls="app-showcase-image"
              />
              <span className="flex h-full items-center justify-center px-2 py-5 text-center font-display text-xl text-parchment/60 hover:text-parchment peer-checked:text-parchment peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:-outline-offset-4 peer-focus-visible:outline-gilt sm:py-8 sm:text-3xl">
                {title}
              </span>
            </label>
          ))}
        </fieldset>
        <div id="app-showcase-image" className="app-showcase-stage">
          <div className="relative">
            <img
              key={slide.src}
              src={slide.src}
              alt={slide.alt}
              loading="lazy"
              className="app-showcase-image"
            />
            {slide.showLaunchControl && (
              <span
                aria-hidden="true"
                className="pointer-events-none absolute bottom-[12%] left-[6%] inline-flex items-center overflow-hidden rounded-xl bg-crimson font-semibold text-parchment shadow-xl"
              >
                <span className="flex items-center gap-2 px-4 py-3 text-lg sm:gap-4 sm:px-7 sm:py-4 sm:text-3xl">
                  <CirclePlay className="h-[1em] w-[1em]" /> Launch Modded
                </span>
                <span className="grid self-stretch place-items-center border-l border-parchment/20 px-3 sm:px-5">
                  <ChevronDown className="h-4 w-4 sm:h-6 sm:w-6" />
                </span>
              </span>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
