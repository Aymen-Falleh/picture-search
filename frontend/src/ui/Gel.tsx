import { face, type Subject } from "../lib/api";

export const gelColor = (subject: number) => `var(--gel-${(subject - 1) % 8})`;

type Props = { subject: Subject; lit: boolean; onToggle: () => void };

export function Gel({ subject, lit, onToggle }: Props) {
  return (
    <button
      type="button"
      className="gel shrink-0"
      aria-pressed={lit}
      style={{ "--gel": gelColor(subject.id) }}
      onClick={onToggle}
    >
      {subject.cover ? <img src={face(subject.cover)} alt="" /> : <span className="w-1" />}
      {subject.name}
    </button>
  );
}
