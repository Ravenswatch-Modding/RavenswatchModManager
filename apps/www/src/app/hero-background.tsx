'use client';

import { Pause, Play } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

export function HeroBackground() {
  const video = useRef<HTMLVideoElement>(null);
  const [requested, setRequested] = useState(false);
  const [hasSource, setHasSource] = useState(false);
  const [visible, setVisible] = useState(true);
  const [playing, setPlaying] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const connection = (navigator as Navigator & { connection?: { saveData?: boolean } })
      .connection;
    const updatePreference = () => setRequested(!motion.matches && !connection?.saveData);
    updatePreference();
    motion.addEventListener('change', updatePreference);
    return () => motion.removeEventListener('change', updatePreference);
  }, []);

  useEffect(() => {
    // The sources are only mounted when playback is requested. Ask the native
    // player to select a supported format after React adds them.
    if (hasSource) video.current?.load();
  }, [hasSource]);

  useEffect(() => {
    const node = video.current;
    if (!node) return;
    let inView = true;
    const updateVisibility = () => setVisible(inView && !document.hidden);
    const observer = new IntersectionObserver(([entry]) => {
      inView = entry?.isIntersecting ?? false;
      updateVisibility();
    });
    observer.observe(node);
    document.addEventListener('visibilitychange', updateVisibility);
    updateVisibility();
    return () => {
      observer.disconnect();
      document.removeEventListener('visibilitychange', updateVisibility);
    };
  }, []);

  useEffect(() => {
    const node = video.current;
    if (!node) return;
    if (requested && visible && !failed) {
      if (!hasSource) setHasSource(true);
      else void node.play().catch(() => setPlaying(false));
    } else node.pause();
  }, [requested, visible, hasSource, failed]);

  return (
    <>
      <div className="home-intro-media" aria-hidden="true">
        <img
          src="/media/ravenswatch-hero.webp"
          alt=""
          width={1280}
          height={720}
          fetchPriority="high"
        />
        <video
          ref={video}
          poster="/media/ravenswatch-hero.webp"
          muted
          loop
          playsInline
          preload="none"
          tabIndex={-1}
          hidden={failed}
          onPlaying={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onError={(event) => {
            // React bubbles source errors here; allow the player to try the
            // next format before treating the whole video as unavailable.
            if (event.target !== event.currentTarget) return;
            setFailed(true);
            setPlaying(false);
          }}
        >
          {hasSource ? (
            <>
              <source
                src="/media/ravenswatch-hero.webm"
                type='video/webm; codecs="av01.0.05M.08"'
              />
              <source
                src="/media/ravenswatch-hero.mp4"
                type="video/mp4"
                onError={() => {
                  setFailed(true);
                  setPlaying(false);
                }}
              />
            </>
          ) : null}
        </video>
      </div>
      {!failed ? (
        <button
          type="button"
          className="home-intro-playback"
          aria-label={playing ? 'Pause background video' : 'Play background video'}
          title={playing ? 'Pause background video' : 'Play background video'}
          onClick={() => {
            setRequested(!playing);
            if (!playing && hasSource) void video.current?.play().catch(() => setPlaying(false));
          }}
        >
          {playing ? <Pause size={16} aria-hidden /> : <Play size={16} aria-hidden />}
        </button>
      ) : null}
    </>
  );
}
