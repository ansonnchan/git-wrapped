// seconds into the loop: when the snowman is finished, and when it starts again
const BUILT = 10.25;
const LOOP = 13.9;

type Look = { turn?: number; flip?: number; squash?: number; opacity?: number };

/** How far t is from a to b, from 0 to 1. */
const span = (a: number, b: number, t: number) => Math.min(1, Math.max(0, (t - a) / (b - a)));
const ease = (k: number) => k * k * (3 - 2 * k);
const mix = (a: number, b: number, k: number) => a + (b - a) * k;
const arc = (k: number) => Math.sin(Math.PI * k);

/** x and y are the middle of the thing. */
function put(el: HTMLElement, x: number, y: number, w: number, h: number, look: Look = {}) {
  const { turn = 0, flip = 1, squash = 1, opacity = 1 } = look;
  el.style.width = `${w}px`;
  el.style.height = `${h}px`;
  el.style.opacity = `${opacity}`;
  el.style.transformOrigin = '50% 50%';
  el.style.transform = `translate(${x - w / 2}px, ${y - h / 2}px) scale(${flip}, ${squash}) rotate(${turn}rad)`;
}

/**
 * The mascot and his snowman. It stands still on the home page. While a recap loads,
 * a tractor flattens it and he builds another. Returns a function that stops it.
 */
export function startSnowman(him: HTMLElement, show: HTMLElement, playing: boolean) {
  const all = (selector: string) => [...show.querySelectorAll<HTMLElement>(selector)];
  const [pile] = all('.pile');
  const [smile] = all('.face');
  const [hat] = all('.hat');
  const [tractor] = all('.tractor');
  const wheels = all('.wheel');
  const balls = all('.ball');
  const arms = all('.arm');
  const shadows = all('.under');
  const puffs = all('.puff').map((el) => ({
    el,
    vx: -1.7 + Math.random() * 2.3,
    vy: 0.5 + Math.random() * 1.5,
    size: 0.05 + Math.random() * 0.13,
  }));

  const face = him.querySelector('img')!;
  const usualFace = face.src;
  const moods = ['deadpan', 'happy', 'angry'].map((mood) => {
    const image = new Image();
    if (playing) image.src = `/mascot/mascot-${mood}.webp`; // load them before they are needed
    return image.src;
  });

  function draw(t: number) {
    const width = show.clientWidth;
    const m = face.offsetHeight; // everything is sized from the mascot
    const home = width / 2;
    const ground = him.offsetTop + him.offsetHeight - m * 0.055;
    const reach = m * 0.34;
    const spot = Math.max(home - m * 1.95, width * 0.17); // where the snowman stands
    const radii = [0.25 * m, 0.19 * m, 0.14 * m];
    const heights = [
      radii[0] * 0.94,
      radii[0] * 1.8 + radii[1] * 0.72,
      radii[0] * 1.8 + radii[1] * 1.48 + radii[2] * 0.74,
    ];

    // where he starts rolling each ball, and where he stops
    const stop = [spot + radii[0] + reach, spot + radii[0] + radii[1] * 2 + reach, spot + radii[0] + radii[2] * 2 + reach];
    const from = [home, Math.min(home, stop[1] + m * 0.8), stop[2] + m * 0.6];
    const rolls = [[0.4, 2.7], [3.6, 4.9], [6.3, 7.2]];
    const lifts = [[0, 0], [4.95, 5.5], [7.25, 7.8]];
    const walks = [
      [0.4, 2.7, from[0], stop[0]],
      [2.8, 3.5, stop[0], from[1]],
      [3.6, 4.9, from[1], stop[1]],
      [5.6, 6.2, stop[1], from[2]],
      [6.3, 7.2, from[2], stop[2]],
      [9.25, 10.15, stop[2], home],
    ];

    let x = home;
    let step = 0;
    let lean = 0;
    for (const [a, b, start, end] of walks) {
      if (t < a) continue;
      x = mix(start, end, ease(span(a, b, t)));
      const going = Math.sqrt(Math.max(0, arc(span(a, b, t))));
      step = Math.sin((x - start) / (m * 0.075)) * going;
      lean = end < start ? -5 * going : 0;
    }
    let hop = Math.abs(step) * 0.03 * m;
    for (const [a, b] of [lifts[1], lifts[2], [7.9, 8.25], [8.35, 8.7], [8.8, 9.15]]) {
      const k = span(a - 0.12, b - 0.12, t);
      hop += arc(k) * 0.11 * m;
      if (k > 0 && k < 1) lean -= arc(k) * 7;
    }
    him.style.transform = `translateX(${x - home}px)`;
    face.style.transformOrigin = '50% 95%';
    face.style.translate = `0 ${-hop}px`;
    face.style.rotate = `${step * 3.5 + lean}deg`;

    // the tractor crosses from right to left, and hits the snowman on the way
    const tractorWidth = m * 2.15;
    const enter = width + m * 0.3;
    const leave = -tractorWidth - m * 0.4;
    const front = mix(enter, leave, span(10.3, 12.2, t));
    const hit = mix(10.3, 12.2, span(enter, leave, spot + radii[0] * 0.7));
    const after = t - hit;

    if (playing) {
      const [deadpan, happy, angry] = moods;
      const mood = after > 0.45 && t < LOOP - 0.35 ? angry : t > 9.1 && after < 0.45 ? happy : deadpan;
      if (face.src !== mood) face.src = mood;
    }

    const flat = span(0, 0.16, after);
    balls.forEach((el, i) => {
      const [a, b] = rolls[i];
      const k = ease(span(a, b, t));
      const r = radii[i] * (0.22 + 0.78 * k);
      const rolledTo = mix(from[i], stop[i], k) - reach - r;
      const lift = i ? span(lifts[i][0], lifts[i][1], t) : 0;
      const cx = i ? mix(rolledTo, spot, lift) : rolledTo;
      const cy = mix(ground - r * 0.94, ground - heights[i], ease(lift)) - arc(lift) * m * 0.16;
      const seen = t > a - 0.25 && flat < 1;
      put(el, cx - flat * m * 0.12, mix(cy, ground - radii[0] * 0.2, flat), r * 2, r * 2, {
        turn: ((from[i] - stop[i]) * -k) / radii[i],
        squash: 1 - flat * 0.6,
        opacity: seen ? span(a - 0.25, a, t) : 0,
      });
      put(shadows[i], cx - r * 0.1, ground + m * 0.01, r * 2.3, r * 0.42, { opacity: seen ? 0.55 * (1 - lift) : 0 });
    });

    // the arms, face and hat are thrown on from his hands
    const toss = (el: HTMLElement, a: number, b: number, endX: number, endY: number, w: number, h: number, turn: number, flip = 1) => {
      const k = span(a, b, t);
      put(el, mix(stop[2] - m * 0.2, endX, k), mix(ground - m * 0.5, endY, k) - arc(k) * m * 0.35, w, h, {
        flip,
        turn: turn - (1 - k) * 2,
        opacity: t >= a && after < 0 ? 1 : 0,
      });
    };
    const clearing = 1 - span(LOOP - 0.7, LOOP - 0.1, t);
    const armWidth = m * 0.33;
    const armHeight = armWidth * 0.65;
    arms.forEach((el, i) => {
      const side = i ? -1 : 1;
      const armX = spot + side * (radii[1] * 0.72 + armWidth * 0.46);
      const armY = ground - heights[1] - armHeight * 0.38;
      toss(el, 7.9, 8.25, armX, armY, armWidth, armHeight, 0, side);
      if (after <= 0) return;
      // knocked off, then left sticking out of the pile
      const k = span(0, 0.6 + i * 0.15, after);
      put(el, mix(armX, spot + side * m * 0.27, k), mix(armY, ground - m * 0.19, k * k) - arc(k) * m * 0.3, armWidth, armHeight, {
        flip: side,
        turn: -k * 6.7,
        opacity: clearing,
      });
    });
    toss(smile, 8.35, 8.7, spot + radii[2] * 0.06, ground - heights[2] + radii[2] * 0.1, radii[2] * 1.3, radii[2] * 0.9, 0);

    const hatY = ground - heights[2] - radii[2] * 0.92;
    const hatWidth = radii[2] * 2.5;
    const hatHeight = hatWidth * 0.58;
    toss(hat, 8.8, 9.15, spot - radii[2] * 0.08, hatY, hatWidth, hatHeight, 0.2);
    if (after > 0) {
      const k = span(0, 0.95, after);
      put(hat, mix(spot, spot - m * 0.02, k), mix(hatY, ground - m * 0.21, k * k) - arc(k) * m * 0.55, hatWidth, hatHeight, {
        turn: 0.2 - k * 6.1,
        opacity: clearing,
      });
    }
    put(pile, spot - m * 0.04, ground - m * 0.115, m * 1.02, m * 0.3, {
      squash: mix(0.3, 1, span(0.05, 0.3, after)),
      opacity: after > 0.05 ? clearing : 0,
    });

    // the tractor is drawn 520 wide, so wheel positions are in that scale
    const scale = tractorWidth / 520;
    put(tractor, front + tractorWidth / 2, ground - tractorWidth * 0.253 + Math.sin(t * 38) * m * 0.004, tractorWidth, 340 * scale, {
      opacity: t > 10.3 && t < 12.3 ? 1 : 0,
    });
    [[212, 262, 86], [404, 238, 132]].forEach(([wheelX, wheelY, size], i) => {
      const { style } = wheels[i];
      style.width = `${size * scale}px`;
      style.left = `${(wheelX - size / 2) * scale}px`;
      style.top = `${(wheelY - size / 2) * scale}px`;
      style.rotate = `${front / ((size / 2) * scale)}rad`;
    });
    for (const { el, vx, vy, size } of puffs) {
      const k = span(0, 1.25, after);
      const w = m * size * (1 + k);
      put(el, spot + vx * m * after, ground - m * 0.35 - vy * m * after + m * 1.5 * after * after, w, w, {
        opacity: after > 0 ? (1 - k) * 0.95 : 0,
      });
    }
  }

  let frame = 0;
  const stay = () => draw(BUILT);
  if (playing) {
    const start = performance.now() - BUILT * 1000;
    const next = () => {
      draw(((performance.now() - start) / 1000) % LOOP);
      frame = requestAnimationFrame(next);
    };
    next();
  } else {
    stay();
    addEventListener('resize', stay);
  }

  return () => {
    cancelAnimationFrame(frame);
    removeEventListener('resize', stay);
    him.style.transform = '';
    face.style.translate = '';
    face.style.rotate = '';
    face.src = usualFace;
  };
}
