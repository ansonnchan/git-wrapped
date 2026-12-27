type Flake = {
  x: number;
  y: number;
  phase: number;
  turn: number;
  spin: number;
  sway: number;
  sprite: HTMLCanvasElement;
  radius: number;
  speed: number;
  alpha: number;
  tumbles: boolean;
};

const between = (a: number, b: number) => a + Math.random() * (b - a);
const pick = <T>(list: T[]) => list[Math.floor(Math.random() * list.length)];

function sprite(size: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  return [canvas, canvas.getContext('2d')!];
}

// near flakes are six-armed crystals
function crystal(blur: number) {
  const [canvas, c] = sprite(128);
  const twigs: [number, number][] = [];
  for (let d = 12; d < 50; d += between(6, 11)) twigs.push([d, (1 - d / 62) * between(13, 26)]);

  c.translate(64, 64);
  c.strokeStyle = '#fff';
  c.lineCap = 'round';
  if (blur) c.filter = `blur(${blur}px)`;
  for (let arm = 0; arm < 6; arm++) {
    c.lineWidth = 3.4;
    c.beginPath();
    c.moveTo(0, 0);
    c.lineTo(0, -54);
    c.stroke();
    c.lineWidth = 2.3;
    for (const [d, length] of twigs) {
      for (const side of [-1, 1]) {
        c.beginPath();
        c.moveTo(0, -d);
        c.lineTo(side * length * 0.87, -d - length * 0.5);
        c.stroke();
      }
    }
    c.rotate(Math.PI / 3);
  }
  return canvas;
}

// far flakes are uneven little clumps
function clump() {
  const [canvas, c] = sprite(32);
  for (let i = 0; i < 7; i++) {
    const angle = between(0, 6.3);
    const d = between(0, 6);
    const r = between(4, 9);
    const x = 16 + Math.cos(angle) * d;
    const y = 16 + Math.sin(angle) * d;
    const glow = c.createRadialGradient(x, y, 0, x, y, r);
    glow.addColorStop(0, '#ffffffb8');
    glow.addColorStop(1, '#fff0');
    c.fillStyle = glow;
    c.fillRect(0, 0, 32, 32);
  }
  return canvas;
}

/** Snow on the canvas, and the scene's layers shifting with the mouse. Returns a function that stops it. */
export function startSnow(canvas: HTMLCanvasElement, layers: [HTMLElement, number][]) {
  const c = canvas.getContext('2d')!;
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const clumps = Array.from({ length: 6 }, clump);
  const sharp = Array.from({ length: 5 }, () => crystal(0));
  const soft = Array.from({ length: 3 }, () => crystal(3.5));
  let width = 0;
  let height = 0;
  let ratio = 1;
  let flakes: Flake[] = [];
  let last = 0;
  let aim = 0;
  let shift = 0;
  let frame = 0;

  function makeFlake(i: number): Flake {
    const flake = {
      x: Math.random() * width,
      y: Math.random() * height,
      phase: between(0, 6.3),
      turn: between(0, 6.3),
      spin: between(-0.5, 0.5),
      sway: between(0.6, 1.5),
    };
    if (i % 40 === 0) {
      return { ...flake, sprite: pick(soft), radius: between(13, 21), speed: between(62, 84), alpha: between(0.2, 0.34), tumbles: true };
    }
    if (i % 7 === 0) {
      return { ...flake, sprite: pick(sharp), radius: between(5.5, 11), speed: between(34, 56), alpha: between(0.6, 0.9), tumbles: true };
    }
    const near = Math.random() ** 1.8;
    return { ...flake, sprite: pick(clumps), radius: 1.3 + 2.6 * near, speed: 15 + 25 * near, alpha: 0.45 + 0.45 * near, tumbles: false };
  }

  function fit() {
    ratio = Math.min(devicePixelRatio, 2);
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    canvas.width = width * ratio;
    canvas.height = height * ratio;
    flakes = Array.from({ length: Math.min(240, (width * height) / 4800) }, (_, i) => makeFlake(i));
  }

  function draw(time: number) {
    if (canvas.clientWidth !== width || canvas.clientHeight !== height) fit();
    const passed = Math.min(0.05, (time - last) / 1000);
    const s = time / 1000;
    const wind = 8 + 7 * Math.sin(s / 7) + 4 * Math.sin(s / 2.3);
    last = time;
    c.setTransform(ratio, 0, 0, ratio, 0, 0);
    c.clearRect(0, 0, width, height);

    for (const f of flakes) {
      const sway = s * f.sway + f.phase;
      f.y += f.speed * (1 + 0.18 * Math.sin(sway)) * passed;
      f.x += ((wind * f.speed) / 38 + Math.cos(sway) * f.speed * 0.3) * passed;
      f.turn += f.spin * passed;
      if (f.y > height + 24) {
        f.y = -24;
        f.x = Math.random() * width;
      }
      if (f.x > width + 24) f.x = -24;

      const cos = Math.cos(f.turn) * ratio;
      const sin = Math.sin(f.turn) * ratio;
      const flat = f.tumbles ? 0.55 + 0.45 * Math.cos(s * f.sway * 0.8 + f.phase) : 1;
      c.globalAlpha = f.alpha;
      c.setTransform(cos * flat, sin * flat, -sin, cos, f.x * ratio, f.y * ratio);
      c.drawImage(f.sprite, -f.radius, -f.radius, f.radius * 2, f.radius * 2);
    }

    if (calm.matches) return;
    shift += (aim - shift) * 0.04;
    for (const [layer, depth] of layers) layer.style.transform = `translateX(${-shift * depth}px)`;
    frame = requestAnimationFrame(draw);
  }

  const restart = () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(draw);
  };
  const follow = (event: PointerEvent) => {
    if (event.pointerType === 'mouse') aim = event.clientX / innerWidth - 0.5;
  };

  restart();
  // reduced motion draws a single frame, so it needs a new one when the window changes
  addEventListener('resize', restart);
  addEventListener('pointermove', follow);
  calm.addEventListener('change', restart);
  return () => {
    cancelAnimationFrame(frame);
    removeEventListener('resize', restart);
    removeEventListener('pointermove', follow);
    calm.removeEventListener('change', restart);
  };
}
