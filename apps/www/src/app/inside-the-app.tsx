'use client';

import { ChevronDown, CirclePlay, Download, Layers, ToggleRight } from 'lucide-react';
import { type CSSProperties, useState } from 'react';
import './inside-the-app.css';

const slides = [
  {
    icon: Download,
    title: 'Install mods',
    src: '/screens/showcase-install.jpg?v=2',
    alt: 'Install buttons on mod cards in the desktop registry',
  },
  {
    icon: ToggleRight,
    title: 'Enable',
    src: '/screens/showcase-enable.jpg',
    alt: 'Enabled and disabled mods in the Library',
  },
  {
    icon: CirclePlay,
    title: 'Launch and play',
    src: '/media/ravenswatch-hero.webp',
    alt: 'Ravenswatch gameplay with the desktop Launch Modded control in the lower left',
    showLaunchControl: true,
  },
  {
    icon: Layers,
    title: 'Create profiles',
    src: '/screens/showcase-profiles.jpg',
    alt: 'The New profile dialog with Co-op run entered as the profile name',
  },
];

export function InsideTheApp() {
  const [active, setActive] = useState(0);

  return (
    <section id="inside-the-app" className="app-showcase" aria-label="Inside the app">
      <div className="app-showcase-layout container mx-auto px-6">
        <fieldset className="app-showcase-chips">
          <legend className="sr-only">Choose an app preview</legend>
          {slides.map(({ title, icon: Icon }, index) => (
            <label key={title} className="app-showcase-choice">
              <input
                className="sr-only"
                type="radio"
                name="app-preview"
                checked={active === index}
                onChange={() => setActive(index)}
                aria-controls={`app-preview-${index}`}
              />
              <span>
                <Icon size={19} aria-hidden />
                {title}
              </span>
            </label>
          ))}
        </fieldset>
        <div className="app-showcase-stage">
          {slides.map((slide, index) => {
            const depth = (index - active + slides.length) % slides.length;
            return (
              <div
                key={slide.src}
                id={`app-preview-${index}`}
                aria-hidden={depth !== 0}
                className="app-showcase-screen"
                style={{ '--depth': depth, zIndex: slides.length - depth } as CSSProperties}
              >
                <img src={slide.src} alt={slide.alt} loading="lazy" width={1600} height={900} />
                {slide.showLaunchControl && (
                  <span aria-hidden="true" className="app-showcase-launch">
                    <CirclePlay /> Launch Modded <ChevronDown />
                  </span>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
