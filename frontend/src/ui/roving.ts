import type { KeyboardEvent } from "react";

/** Arrow keys, Home and End for a set of buttons laid out in rows. The new position, or -1. */
export function rove(event: KeyboardEvent<HTMLElement>): number {
  const buttons = [...event.currentTarget.querySelectorAll("button")];
  const at = buttons.indexOf(event.target as HTMLButtonElement);
  if (at < 0) return -1;
  let to = -1;
  if (event.key === "ArrowRight") to = at + 1;
  else if (event.key === "ArrowLeft") to = at - 1;
  else if (event.key === "Home") to = 0;
  else if (event.key === "End") to = buttons.length - 1;
  else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    const step = event.key === "ArrowDown" ? 1 : -1;
    const from = buttons[at].getBoundingClientRect();
    const middle = from.left + from.width / 2;
    let row: number | null = null;
    let best = Infinity;
    for (let i = at + step; i >= 0 && i < buttons.length; i += step) {
      const box = buttons[i].getBoundingClientRect();
      if (Math.abs(box.top - from.top) < 2) continue;
      row ??= box.top;
      if (Math.abs(box.top - row) > 2) break;
      const away = Math.abs(box.left + box.width / 2 - middle);
      if (away < best) [best, to] = [away, i];
    }
  } else return -1;
  event.preventDefault();
  if (!buttons[to]) return -1;
  buttons[to].focus();
  return to;
}
