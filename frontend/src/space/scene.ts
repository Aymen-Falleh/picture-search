import type { Found, Photo, SpaceData } from "../lib/api";

/** Where every picture is and how brightly it is lit. Plain numbers; drawing happens elsewhere. */

export const CAMERA = 9; // distance from which the front plane (z = 0) is seen
export const FOV = 42;
export const FEATURED = 24; // matches that travel to the front
const GAP_X = 1.62;
const GAP_Y = 1.3;
const TRAVEL = 700; // ms
const DIM = 260;

export type Box = { left: number; top: number; width: number; height: number };
export type Placed = { id: number; box: Box };
/** `maybe` is where the row of possible matches starts, when there are certain ones above it. */
export type Shown = { placed: Placed[]; maybe: number | null };
export const MAYBE = 16; // possible matches in those rows
const LABEL = 40;
const CLOSEST = 170; // largest height of pictures that are no match

export const viewHeight = (distance: number) => 2 * distance * Math.tan((FOV * Math.PI) / 360);

/** Gentle start, long settle. */
const ease = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : 1 - 2 ** (-10 * t) * (1 - t * 0.0977));
const scatter = (id: number) => (Math.imul(id ^ 0x5bd1e995, 0x27d4eb2d) >>> 0) / 2 ** 32;

export class Scene {
  readonly ids: number[];
  readonly at = new Map<number, number>();
  readonly ratio: Float32Array;
  /** x, y, z, height, light: five numbers per picture. */
  readonly now: Float32Array;
  private readonly home: Float32Array;
  private readonly from: Float32Array;
  private readonly to: Float32Array;
  private readonly wait: Float32Array;
  private start = -Infinity;
  private moving = false;
  private readonly lift = new Map<number, number>();
  private hovered = -1;
  readonly width: number;
  readonly height: number;

  constructor(space: SpaceData, photos: Photo[], before: Scene | null) {
    const shapes = new Map(photos.map((p) => [p.id, p.width / p.height]));
    const places = space.places.filter(([id]) => shapes.has(id));
    const rows = Math.max(0, ...places.map((p) => p[2])) + 1;
    this.width = space.columns * GAP_X;
    this.height = rows * GAP_Y;
    this.ids = places.map((p) => p[0]);
    const n = places.length;
    this.ratio = new Float32Array(n);
    this.home = new Float32Array(n * 5);
    this.wait = new Float32Array(n);
    places.forEach(([id, column, row], i) => {
      this.at.set(id, i);
      const ratio = Math.min(2.6, Math.max(0.5, shapes.get(id)!));
      this.ratio[i] = ratio;
      const depth = scatter(id);
      const z = 1.4 - depth * 6.5;
      const o = i * 5;
      this.home[o] = (column - (space.columns - 1) / 2 + (scatter(id + 7919) - 0.5) * 0.4) * GAP_X;
      this.home[o + 1] = ((rows - 1) / 2 - row + (scatter(id + 104729) - 0.5) * 0.4) * GAP_Y;
      this.home[o + 2] = z;
      this.home[o + 3] = Math.sqrt(2.3 / ratio);
      this.home[o + 4] = 1 - depth * 0.68;
    });
    this.now = this.home.slice();
    this.from = this.home.slice();
    this.to = this.home.slice();
    if (before) {
      // Pictures already on stage keep their place and then move to the new one.
      this.ids.forEach((id, i) => {
        const old = before.at.get(id);
        if (old !== undefined) this.now.set(before.now.subarray(old * 5, old * 5 + 5), i * 5);
        else this.now[i * 5 + 4] = 0;
      });
    }
  }

  goHome(time: number) {
    this.cue(this.home, time, new Map());
  }

  /** Lights the matches, brings the best forward into the free area, and dims the rest. */
  show(found: Found, area: Box, screen: { width: number; height: number }, time: number, beams: boolean): Shown {
    const exact = found.results.length > 0;
    const chosen = (exact ? found.results : found.closest.map((id) => ({ id, strong: false })))
      .filter((r) => this.at.has(r.id));
    const strong = new Set(chosen.filter((r) => r.strong).map((r) => r.id));
    const ordered = [...chosen.filter((r) => r.strong), ...chosen.filter((r) => !r.strong)];
    const shapes = (ids: number[]) => ids.map((id) => this.ratio[this.at.get(id)!]);
    let front = ordered.slice(0, FEATURED).map((r) => r.id);
    let boxes: Box[];
    let maybe: number | null = null;
    if (strong.size && strong.size < front.length) {
      const sure = front.slice(0, strong.size);
      const rest = front.slice(strong.size, strong.size + MAYBE);
      const above = fit(shapes(sure), { ...area, height: (area.height - LABEL) * 0.7 });
      const end = Math.max(...above.map((b) => b.top + b.height));
      const smallest = Math.min(...above.map((b) => b.height));
      maybe = end + 14;
      const room = { ...area, top: maybe + LABEL, height: area.top + area.height - maybe - LABEL };
      boxes = [...above, ...fit(shapes(rest), room, smallest * 0.8)];
      front = [...sure, ...rest];
    } else boxes = fit(shapes(front), area, exact ? undefined : CLOSEST);
    const unit = viewHeight(CAMERA) / screen.height;

    const next = this.home.slice();
    for (let i = 0; i < this.ids.length; i++) {
      next[i * 5 + 2] = this.home[i * 5 + 2] - 6;
      next[i * 5 + 4] = beams ? 0.012 : 0.05; // beams need a dark room
    }
    // Matches without a place in front stay visible, unless a beam would color them.
    if (!beams) for (const r of ordered) next[this.at.get(r.id)! * 5 + 4] = 0.4;

    const order = new Map<number, number>();
    front.forEach((id, place) => {
      const i = this.at.get(id)!;
      const box = boxes[place];
      // Better matches stand nearer; the size is corrected so the row stays tidy on screen.
      const z = strong.has(id) ? 0.7 - place * 0.02 : 0.1;
      const scale = (CAMERA - z) / CAMERA;
      next[i * 5] = (box.left + box.width / 2 - screen.width / 2) * unit * scale;
      next[i * 5 + 1] = (screen.height / 2 - box.top - box.height / 2) * unit * scale;
      next[i * 5 + 2] = z;
      next[i * 5 + 3] = box.height * unit * scale;
      next[i * 5 + 4] = strong.has(id) ? 1 : 0.4;
      order.set(i, place);
    });
    this.cue(next, time, order);
    return { placed: front.map((id, i) => ({ id, box: boxes[i] })), maybe };
  }

  private cue(target: Float32Array, time: number, order: Map<number, number>) {
    this.from.set(this.now);
    this.to.set(target);
    for (let i = 0; i < this.wait.length; i++) {
      const place = order.get(i);
      this.wait[i] = place === undefined ? 0 : 90 + Math.min(180, place * 14);
    }
    this.start = time;
    this.moving = true;
    this.hovered = -1;
  }

  finish() {
    this.start = -Infinity;
  }

  hover(id: number | null) {
    const i = id === null ? -1 : (this.at.get(id) ?? -1);
    if (i === this.hovered) return false;
    this.hovered = i;
    if (i >= 0 && !this.lift.has(i)) this.lift.set(i, 0);
    return true;
  }

  /** Moves everything to where it belongs at `time`. False once nothing moves any more. */
  step(time: number, delta: number, still: boolean): boolean {
    const { now, from, to, wait } = this;
    let busy = false;
    if (this.moving) {
      const past = time - this.start;
      for (let i = 0; i < wait.length; i++) {
        const o = i * 5;
        const travel = ease((past - wait[i]) / TRAVEL);
        if (travel < 1) busy = true;
        for (let k = 0; k < 4; k++) now[o + k] = from[o + k] + (to[o + k] - from[o + k]) * travel;
        // Lights go down at once and come up with the movement.
        const falling = to[o + 4] < from[o + 4];
        const glow = falling ? Math.min(1, past / DIM) : travel;
        now[o + 4] = from[o + 4] + (to[o + 4] - from[o + 4]) * glow;
      }
      this.moving = busy;
    }
    for (const [i, value] of this.lift) {
      const goal = i === this.hovered ? 1 : 0;
      const next = value + (goal - value) * (still ? 1 : 1 - Math.exp(-delta / 70));
      const settled = Math.abs(goal - next) < 0.01;
      const lift = settled ? goal : next;
      const o = i * 5;
      if (!this.moving) {
        now[o + 2] = to[o + 2] + lift * 0.35;
        now[o + 4] = to[o + 4] + (1 - to[o + 4]) * lift;
      }
      if (settled && !goal) this.lift.delete(i);
      else this.lift.set(i, lift);
      if (!settled) busy = true;
    }
    return busy;
  }

  private spot(i: number) {
    const [x, y, z, height] = this.home.subarray(i * 5, i * 5 + 4);
    return { id: this.ids[i], x, y, z, height, width: height * this.ratio[i] };
  }

  /** The next picture for the arrow keys: nearest in that direction, or nearest to the middle. */
  walk(from: number | null, to: { x: number; y: number }, middle: { x: number; y: number }) {
    const start = from === null ? undefined : this.at.get(from);
    const o = start === undefined ? null : start * 5;
    const [cx, cy] = o === null ? [middle.x, middle.y] : [this.home[o], this.home[o + 1]];
    let best = -1;
    let least = Infinity;
    for (let i = 0; i < this.ids.length; i++) {
      if (i === start) continue;
      const dx = this.home[i * 5] - cx;
      const dy = this.home[i * 5 + 1] - cy;
      const ahead = o === null ? 0 : dx * to.x + dy * to.y;
      const aside = o === null ? Math.hypot(dx, dy) : Math.abs(dx * to.y) + Math.abs(dy * to.x);
      if (o !== null && (ahead < 0.2 || aside > ahead * 1.5)) continue;
      const cost = ahead + aside * 2;
      if (cost < least) [best, least] = [i, cost];
    }
    const found = best < 0 ? start : best;
    return found === undefined ? null : this.spot(found);
  }

  /** The picture under a point given in front-plane units, as seen from the camera. */
  pick(x: number, y: number, camera: { x: number; y: number; z: number }): number | null {
    let best = -1;
    let nearest = -Infinity;
    for (let i = 0; i < this.ids.length; i++) {
      const o = i * 5;
      const z = this.now[o + 2];
      const distance = camera.z - z;
      if (z <= nearest || distance < 0.5 || this.now[o + 4] < 0.1) continue;
      const wx = camera.x + x * distance;
      const wy = camera.y + y * distance;
      const h = this.now[o + 3];
      if (Math.abs(wy - this.now[o + 1]) > h / 2) continue;
      if (Math.abs(wx - this.now[o]) > (h * this.ratio[i]) / 2) continue;
      best = i;
      nearest = z;
    }
    return best < 0 ? null : this.ids[best];
  }
}

/** Rows that fill the width, as large as the area allows, without cropping. */
export function fit(ratios: number[], area: Box, tallest = 440, gap = 8): Box[] {
  if (!ratios.length || area.width < 50 || area.height < 50) return ratios.map(() => area);
  const build = (goal: number) => {
    const rows: { items: number[]; height: number }[] = [];
    let items: number[] = [];
    let sum = 0;
    const close = (last: boolean) => {
      const full = (area.width - gap * (items.length - 1)) / sum;
      rows.push({ items, height: Math.min(tallest, last ? Math.min(goal, full) : full) });
      items = [];
      sum = 0;
    };
    ratios.forEach((ratio, i) => {
      items.push(i);
      sum += ratio;
      if (sum * goal + gap * (items.length - 1) >= area.width) close(false);
    });
    if (items.length) close(true);
    const height = rows.reduce((total, row) => total + row.height, gap * (rows.length - 1));
    return { rows, height };
  };
  // Rows that would be too tall are shrunk; the arrangement with the largest pictures wins.
  let best = build(24);
  let shrink = 1;
  let most = 0;
  for (let goal = 24; goal <= Math.min(area.height, tallest); goal += 4) {
    const next = build(goal);
    const scale = Math.min(1, area.height / next.height);
    const shown = next.rows.reduce(
      (total, row) => total + row.items.reduce((sum, i) => sum + ratios[i], 0) * (row.height * scale) ** 2,
      0,
    );
    if (shown > most) [best, shrink, most] = [next, scale, shown];
  }
  const boxes: Box[] = [];
  let top = area.top;
  for (const row of best.rows) {
    const height = row.height * shrink;
    let left = area.left;
    for (const i of row.items) {
      boxes[i] = { left, top, width: ratios[i] * height, height };
      left += ratios[i] * height + gap * shrink;
    }
    top += height + gap * shrink;
  }
  return boxes;
}
