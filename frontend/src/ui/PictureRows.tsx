import { useState } from "react";
import { fileName, thumb, type Photo } from "../lib/api";
import { setOrigin } from "../lib/origin";
import { rove } from "./roving";

type Props = { photos: Photo[]; label: string; unlit?: boolean; onOpen: (id: number) => void };

/** One tab stop for the whole set; arrow keys move between pictures. */
export function PictureRows({ photos, label, unlit = false, onOpen }: Props) {
  const [current, setCurrent] = useState(0);
  const active = Math.min(current, photos.length - 1);

  return (
    <ul className={unlit ? "rows unlit" : "rows"} aria-label={label} onKeyDown={rove}>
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
