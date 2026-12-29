'use client';

import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { clock } from '../lib/words';

const COVER = '/music/cover.webp';
const ROOMY = '(min-width: 1000px) and (min-height: 600px)'; // the panel fits next to the card

// the arrow keys move the sliders here, not the story
const keepKeys = (event: KeyboardEvent) => event.stopPropagation();

/** The spinning record and its panel. The song goes on when the panel is closed. */
export function Music() {
  const audio = useRef<HTMLAudioElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [failed, setFailed] = useState(false);
  const [repeat, setRepeat] = useState(true);
  const [muted, setMuted] = useState(false);
  const [volume, setVolume] = useState(0.25);
  const [time, setTime] = useState(0);
  const [length, setLength] = useState(0);

  useEffect(() => {
    audio.current!.volume = volume;
  }, [volume]);

  // the file can load, or fail, before the page is listening
  useEffect(() => {
    const { duration, error } = audio.current!;
    if (duration) setLength(duration);
    if (error) setFailed(true);
  }, []);

  // browsers often block sound until the first click or key, so try again then
  useEffect(() => {
    if (matchMedia(ROOMY).matches) setOpen(true);
    const song = audio.current!;
    const stop = () => {
      removeEventListener('click', start);
      removeEventListener('keydown', start);
      song.removeEventListener('play', stop);
    };
    const start = (event: Event) => {
      if (!box.current!.contains(event.target as Node)) song.play().catch(() => {});
    };
    addEventListener('click', start);
    addEventListener('keydown', start);
    song.addEventListener('play', stop);
    song.play().catch(() => {});
    return stop;
  }, []);

  // a press anywhere else closes the panel. a click would also fire after dragging a slider out of it
  useEffect(() => {
    if (!open) return;
    let outside = false;
    const press = (event: PointerEvent) => {
      outside = !box.current!.contains(event.target as Node);
    };
    // the summary slides over when the panel closes, so let the click land on its button first
    const release = () => {
      if (outside) setTimeout(() => setOpen(false));
    };
    addEventListener('pointerdown', press);
    addEventListener('pointerup', release);
    addEventListener('pointercancel', release);
    return () => {
      removeEventListener('pointerdown', press);
      removeEventListener('pointerup', release);
      removeEventListener('pointercancel', release);
    };
  }, [open]);

  function togglePlay() {
    if (playing) audio.current!.pause();
    else audio.current!.play().catch(() => {});
  }

  function seek(seconds: number) {
    audio.current!.currentTime = seconds;
    setTime(seconds);
  }

  function changeVolume(value: number) {
    setVolume(value);
    setMuted(false);
  }

  const silent = muted || volume === 0;
  return (
    <div className="tunes" ref={box} onKeyDown={keepKeys}>
      <audio
        ref={audio}
        src="/music/snowman.mp3"
        preload="metadata"
        loop={repeat}
        muted={muted}
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onLoadedMetadata={(event) => setLength(event.currentTarget.duration)}
        onTimeUpdate={(event) => setTime(event.currentTarget.currentTime)}
        onError={() => setFailed(true)}
      />
      <button className="icon disk" aria-label="Music" title="Music" aria-expanded={open} aria-controls="music" onClick={() => setOpen(!open)}>
        <span className={playing ? 'record spin' : 'record'} />
      </button>
      <section id="music" className="music" aria-label="Music" hidden={!open}>
        <div className="song">
          <img src={COVER} alt="" />
          <p>
            <a href="https://www.youtube.com/watch?v=xd7IV8TcDZM" target="_blank" rel="noreferrer">Snowman (Cover)</a>
            <small>{failed ? 'The song didn’t load.' : 'Harryan Yoonsoan'}</small>
            <small>Written by Sia and Greg Kurstin</small>
          </p>
        </div>
        <div className="line">
          <small>{clock(time)}</small>
          <input type="range" aria-label="Position" aria-valuetext={clock(time)} min={0} max={Math.floor(length) || 1} value={Math.floor(time)} disabled={!length} onChange={(event) => seek(Number(event.target.value))} />
          <small>{clock(length)}</small>
        </div>
        <div className="line">
          <button className="icon" aria-label={playing ? 'Pause music' : 'Play music'} title={playing ? 'Pause' : 'Play'} disabled={failed} onClick={togglePlay}>
            <svg viewBox="0 0 20 20" aria-hidden="true"><path d={playing ? 'M4 2h4v16H4zM12 2h4v16h-4z' : 'M4 2l13 8-13 8z'} /></svg>
          </button>
          <button className={repeat ? 'icon gold' : 'icon'} aria-label="Repeat" title={repeat ? 'Repeat is on' : 'Repeat is off'} aria-pressed={repeat} onClick={() => setRepeat(!repeat)}>
            <svg className="line-icon" viewBox="1 1 18 18" aria-hidden="true"><path d="M14 2l3 3-3 3M3 9.5V8a3 3 0 0 1 3-3h11M6 18l-3-3 3-3M17 10.5V12a3 3 0 0 1-3 3H3" /></svg>
          </button>
          <button className="icon" aria-label="Mute" title={muted ? 'Unmute' : 'Mute'} aria-pressed={muted} onClick={() => setMuted(!muted)}>
            <svg className="line-icon" viewBox="1 1 18 18" aria-hidden="true"><path d={`M3 7.5v5h3l4.5 3.5V4L6 7.5z${silent ? 'M13.5 8l4 4M17.5 8l-4 4' : 'M13.5 7.5a3.5 3.5 0 0 1 0 5M15.5 5a7 7 0 0 1 0 10'}`} /></svg>
          </button>
          <input type="range" aria-label="Volume" min={0} max={1} step={0.05} value={muted ? 0 : volume} onChange={(event) => changeVolume(Number(event.target.value))} />
        </div>
      </section>
    </div>
  );
}
