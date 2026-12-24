import { useId, useState, type FormEvent } from "react";
import { api, type Kind, type Subject } from "../lib/api";

export const KIND: Record<Kind, string> = { person: "person", cat: "cat", dog: "dog" };

type Props = {
  kind: Kind;
  sightings: number[];
  subjects: Subject[];
  label: string;
  onDone: () => Promise<unknown> | void;
};

/** Gives faces or animals a name: an existing one, or a new one. */
export function NameForm({ kind, sightings, subjects, label, onDone }: Props) {
  const id = useId();
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const same = subjects.filter((s) => s.kind === kind);

  async function save(event: FormEvent) {
    event.preventDefault();
    const wanted = name.trim().toLowerCase();
    if (!wanted || !sightings.length) return;
    setBusy(true);
    setError("");
    try {
      const known = same.find((s) => [s.name, ...s.aliases].some((n) => n.toLowerCase() === wanted));
      if (known) await api.confirm(known.id, sightings);
      else await api.addSubject(name.trim(), kind, sightings);
      setName("");
      await onDone();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={save}>
      <label htmlFor={id} className="mb-1 block text-dim">
        {label}
      </label>
      <div className="flex gap-2">
        <input
          id={id}
          className="field flex-1"
          list={`${id}-names`}
          maxLength={60}
          autoComplete="off"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <datalist id={`${id}-names`}>
          {same.map((s) => (
            <option key={s.id} value={s.name} />
          ))}
        </datalist>
        <button className="btn" disabled={busy || !name.trim() || !sightings.length}>
          {busy ? "Saving" : "Save name"}
        </button>
      </div>
      {error && (
        <p role="alert" className="mt-2 text-alarm">
          {error}
        </p>
      )}
    </form>
  );
}
