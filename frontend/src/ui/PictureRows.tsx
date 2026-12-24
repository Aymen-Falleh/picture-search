import { useRef, useState, type KeyboardEvent } from "react";
import { fileName, thumb, type Photo } from "../lib/api";
import { setOrigin } from "../lib/origin";

type Props = { photos: Photo[]; label: string; unlit?: boolean; onOpen: (id: number) => void };

/** One tab stop for the whole set; arrow keys move between pictures. */
export function PictureRows({ photos, label, unlit = false, onOpen }: Props) {
  const list = useRef<HTMLUListElement>(null);
  const [current, setCurrent] = useState(0);
  const active = Math.min(current, photos.length - 1);

  function move(event: KeyboardEvent) {
    const buttons = [...(list.current?.querySelectorAll("button") ?? [])];
    const at = buttons.indexOf(event.target as HTMLButtonElement);
    if (at < 0) return;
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
    } else return;
    event.preventDefault();
    if (buttons[to]) {
      setCurrent(to);
      buttons[to].focus();
    }
  }

  return (
    <ul ref={list} className={unlit ? "rows unlit" : "rows"} aria-label={label} onKeyDown={move}>
      {photos.map((photo, i) => (
        <li
          key={photo.id}
          style={{ "--ratio": Math.min(2.6, Math.max(0.5, photo.width / photo.height)) }}
        >
          <button
            type="button"
            tabIndex={i === active ? 0 : -1}
            onFocus={() => setCurrent(i)}
            onClick={(e) => {
              setOrigin(e.currentTarget.getBoundingClientRect());
              onOpen(photo.id);
            }}
          >
            <img src={thumb(photo.id)} alt={fileName(photo.path)} loading="lazy" decoding="async" />
          </button>
        </li>
      ))}
    </ul>
  );
}
