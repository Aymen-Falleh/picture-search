import * as m from "motion/react-m";
import { useRef } from "react";
import { face, type Subject } from "../lib/api";

export const gelColor = (subject: Subject) => `var(--gel-${subject.color ?? 0})`;

type Props = {
  subject: Subject;
  lit: boolean;
  onToggle: () => void;
  onPair: (other: number) => void; // dropped on someone else
  onAim: (other: number | null) => void; // held over someone else
};

const canDrag = window.matchMedia("(pointer: fine)").matches;
const still = window.matchMedia("(prefers-reduced-motion: reduce)");
const AT_ONCE = { bounceStiffness: 10_000, bounceDamping: 200 }; // critically damped, about 30 ms

/** The other gel under the pointer, looking through the one being dragged. */
function under(x: number, y: number, self: Element | null) {
  for (const element of document.elementsFromPoint(x, y)) {
    const gel = element.closest<HTMLElement>("[data-gel]");
    if (gel && gel !== self) return gel;
  }
  return null;
}

export function Gel({ subject, lit, onToggle, onPair, onAim }: Props) {
  const self = useRef<HTMLButtonElement>(null);
  const target = useRef<HTMLElement | null>(null);
  const dragged = useRef(false);

  function aim(next: HTMLElement | null) {
    if (target.current === next) return;
    target.current?.removeAttribute("data-over");
    next?.setAttribute("data-over", "");
    target.current = next;
    onAim(next ? Number(next.dataset.gel) : null);
    self.current?.toggleAttribute("data-aimed", next !== null);
  }

  return (
    <m.button
      ref={self}
      type="button"
      className="gel shrink-0"
      data-gel={subject.id}
      aria-pressed={lit}
      style={{ "--gel": gelColor(subject) }}
      drag={canDrag}
      dragSnapToOrigin
      dragMomentum={false}
      dragTransition={still.matches ? AT_ONCE : { bounceStiffness: 700, bounceDamping: 50 }}
      whileDrag={{ zIndex: 30, rotate: still.matches ? 0 : -2 }}
      onDragStart={() => {
        dragged.current = true;
        self.current?.setAttribute("data-dragged", "");
      }}
      onDrag={(event) => {
        const { clientX, clientY } = event as PointerEvent;
        aim(under(clientX, clientY, self.current));
      }}
      onDragEnd={() => {
        self.current?.removeAttribute("data-dragged");
        const other = target.current?.dataset.gel;
        aim(null);
        if (other) onPair(Number(other));
        // The click that ends a drag is not a click on the gel.
        setTimeout(() => (dragged.current = false));
      }}
      onClick={() => {
        if (!dragged.current) onToggle();
      }}
    >
      {subject.cover ? <img src={face(subject.cover)} alt="" draggable={false} /> : <span className="w-1" />}
      {subject.name}
    </m.button>
  );
}
