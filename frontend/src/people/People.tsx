import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, face, plural, type Group, type Kind, type Subject } from "../lib/api";
import { href } from "../lib/route";
import { gelColor } from "../ui/Gel";
import { Link } from "../ui/Link";
import { NameForm } from "../ui/NameForm";

type Props = { subjects: Subject[]; refresh: string; onChanged: () => Promise<unknown> };

const SHOWN = 12;

export function People({ subjects, refresh, onChanged }: Props) {
  const [groups, setGroups] = useState<Group[] | null>(null);
  const [error, setError] = useState("");
  const [more, setMore] = useState(false);

  const loadGroups = useCallback(async () => {
    try {
      setGroups(await api.groups());
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => void loadGroups(), [loadGroups, refresh]);
  const changed = useCallback(
    () => Promise.all([onChanged(), loadGroups()]),
    [onChanged, loadGroups],
  );

  const visible = more ? groups : groups?.slice(0, 6);
  return (
    <div className="mx-auto max-w-6xl px-4 pt-8 pb-20 sm:px-8">
      <h1 className="text-5xl sm:text-7xl">People &amp; pets</h1>
      <p className="mt-3 max-w-[60ch] text-lg text-dim">
        Give someone a name once and you can search for it. Names and faces stay on this computer.
      </p>

      {subjects.length > 0 && (
        <ul className="mt-8 divide-y divide-rail border-y border-rail">
          {subjects.map((s) => (
            <Named key={s.id} subject={s} subjects={subjects} onChanged={changed} />
          ))}
        </ul>
      )}

      <AddSubject onChanged={changed} />

      <section className="mt-14">
        <h2 className="text-4xl">Who are they?</h2>
        {error && (
          <p role="alert" className="mt-3 text-alarm">
            {error}
          </p>
        )}
        {!groups && !error && <p className="mt-3 text-dim">Looking for faces that belong together…</p>}
        {groups && !groups.length && (
          <p className="mt-3 max-w-[60ch] text-dim">
            Nobody unnamed appears in more than one picture. You can still name a single face by opening
            its picture.
          </p>
        )}
        {groups && groups.length > 0 && (
          <>
            <p className="mt-2 max-w-[60ch] text-dim">
              Each row looks like the same one. Click any that do not belong before you save the name.
            </p>
            <ul className="mt-6 space-y-9">
              {visible!.map((g) => (
                <Unnamed key={g.sightings[0]} group={g} subjects={subjects} onChanged={changed} />
              ))}
            </ul>
            {groups.length > visible!.length && (
              <button type="button" className="btn mt-8" onClick={() => setMore(true)}>
                Show {groups.length - visible!.length} more
              </button>
            )}
          </>
        )}
      </section>
    </div>
  );
}

function Unnamed({ group, subjects, onChanged }: { group: Group; subjects: Subject[]; onChanged: () => Promise<unknown> }) {
  const shown = group.sightings.slice(0, SHOWN);
  const [left, setLeft] = useState<number[]>([]);
  const chosen = shown.filter((s) => !left.includes(s));
  const thing = group.kind === "person" ? "face" : group.kind;
  return (
    <li className="grid gap-4 md:grid-cols-[minmax(0,1fr)_21rem] md:items-end">
      <div className="flex flex-wrap gap-1.5">
        {shown.map((s, i) => {
          const out = left.includes(s);
          return (
            <button
              key={s}
              type="button"
              aria-pressed={!out}
              aria-label={`Unnamed ${thing} ${i + 1}, ${out ? "left out" : "included"}`}
              onClick={() => setLeft(out ? left.filter((x) => x !== s) : [...left, s])}
              className="relative size-20 bg-wing"
            >
              <img src={face(s)} alt="" className={`size-full object-cover transition-opacity ${out ? "opacity-25" : ""}`} />
              {out && <span className="absolute inset-x-0 bottom-0 bg-house text-sm">Left out</span>}
            </button>
          );
        })}
      </div>
      <NameForm
        kind={group.kind}
        sightings={chosen}
        subjects={subjects}
        label={`In ${plural(group.photos, "picture")}. Who is it?`}
        onDone={onChanged}
      />
    </li>
  );
}

function Named({ subject, subjects, onChanged }: { subject: Subject; subjects: Subject[]; onChanged: () => Promise<unknown> }) {
  const [name, setName] = useState(subject.name);
  const [also, setAlso] = useState(subject.aliases.join(", "));
  const words = subject.aliases.join(", ");
  useEffect(() => {
    setName(subject.name);
    setAlso(words); // joining two people adds words
  }, [subject.name, words]);
  const [other, setOther] = useState("");
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ text: string; bad: boolean } | null>(null);
  const others = subjects.filter((s) => s.kind === subject.kind && s.id !== subject.id);
  const field = `subject-${subject.id}`;

  async function run(work: () => Promise<string>) {
    setBusy(true);
    setNote(null);
    try {
      const text = await work();
      await onChanged();
      setNote({ text, bad: false });
    } catch (e) {
      setNote({ text: (e as Error).message, bad: true });
    } finally {
      setBusy(false);
    }
  }

  function save(event: FormEvent) {
    event.preventDefault();
    const aliases = also.split(",").map((a) => a.trim()).filter(Boolean);
    void run(async () => {
      await api.changeSubject(subject.id, { name: name.trim(), aliases });
      return "Saved";
    });
  }

  return (
    <li className="py-3">
      <details className="peer">
        <summary className="flex items-center gap-4">
          <span className="size-16 shrink-0 border-b-4 bg-wing" style={{ borderColor: gelColor(subject) }}>
            {subject.cover && <img src={face(subject.cover)} alt="" className="size-full object-cover" />}
          </span>
          <span className="flex min-w-0 flex-wrap items-baseline gap-x-4">
          <span className="font-bill text-3xl font-bold">{subject.name}</span>
          <span className="text-dim">
            {subject.aliases.length > 0 && `also “${subject.aliases.join("”, “")}”, `}
            {plural(subject.photos, "picture")}
          </span>
          </span>
          <span className="link ml-auto">Edit</span>
        </summary>
        <div className="mt-5 grid gap-6 pb-5 md:grid-cols-2">
          <form onSubmit={save} className="space-y-3">
            <div>
              <label htmlFor={`${field}-name`} className="mb-1 block text-dim">
                Name
              </label>
              <input
                id={`${field}-name`}
                className="field w-full"
                value={name}
                maxLength={60}
                required
                onChange={(e) => setName(e.target.value)}
              />
            </div>
            <div>
              <label htmlFor={`${field}-also`} className="mb-1 block text-dim">
                Other words for them, separated by commas (such as “me”)
              </label>
              <input id={`${field}-also`} className="field w-full" value={also} onChange={(e) => setAlso(e.target.value)} />
            </div>
            <button className="btn" disabled={busy || !name.trim()}>
              Save changes
            </button>
          </form>
          <div className="space-y-4">
            <FilePick
              label="Add an example picture"
              disabled={busy}
              onFile={(file) =>
                void run(async () => {
                  const { photos } = await api.addExample(subject.id, file);
                  return `Learned. ${subject.name} is now in ${plural(photos, "picture")}`;
                })
              }
            />
            {others.length > 0 && (
              <div className="flex flex-wrap items-end gap-2">
                <label className="flex-1 text-dim">
                  Same as
                  <select className="field mt-1 block w-full text-tungsten" value={other} onChange={(e) => setOther(e.target.value)}>
                    <option value="">Choose a name</option>
                    {others.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </label>
                <button
                  type="button"
                  className="btn"
                  disabled={busy || !other}
                  onClick={() =>
                    void run(async () => {
                      await api.mergeSubjects(subject.id, Number(other));
                      setOther("");
                      return "Joined into one";
                    })
                  }
                >
                  Join them
                </button>
              </div>
            )}
            {sure ? (
              <div className="flex flex-wrap items-center gap-2">
                <p className="basis-full">The app forgets this name and face. Your pictures stay.</p>
                <button
                  type="button"
                  className="btn border-alarm text-alarm"
                  disabled={busy}
                  onClick={() =>
                    void run(async () => {
                      await api.deleteSubject(subject.id);
                      return "Forgotten";
                    })
                  }
                >
                  Forget {subject.name}
                </button>
                <button type="button" className="btn" onClick={() => setSure(false)}>
                  Keep
                </button>
              </div>
            ) : (
              <button type="button" className="link min-h-8" onClick={() => setSure(true)}>
                Forget {subject.name}…
              </button>
            )}
          </div>
          <p role="status" className={note?.bad ? "text-alarm" : ""}>
            {note?.text}
          </p>
        </div>
      </details>
      <Link to={href({ who: [subject.id] })} className="link ml-20 inline-block min-h-8 peer-open:hidden">
        See pictures of {subject.name}
      </Link>
    </li>
  );
}

function FilePick({ label, disabled, onFile }: { label: string; disabled?: boolean; onFile: (file: File) => void }) {
  return (
    <label className={`btn relative focus-within:outline-3 focus-within:outline-offset-3 ${disabled ? "opacity-50" : "cursor-pointer"}`}>
      {label}
      <input
        type="file"
        accept="image/*,.heic,.heif"
        className="sr-only"
        disabled={disabled}
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onFile(file);
          e.target.value = "";
        }}
      />
    </label>
  );
}

function AddSubject({ onChanged }: { onChanged: () => Promise<unknown> }) {
  const [name, setName] = useState("");
  const [kind, setKind] = useState<Kind>("person");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ text: string; bad: boolean } | null>(null);

  async function add(file: File) {
    setBusy(true);
    setNote(null);
    let created: number | null = null;
    try {
      created = (await api.addSubject(name.trim(), kind)).id;
      const { photos } = await api.addExample(created, file);
      setNote({ text: `${name.trim()} is in ${plural(photos, "picture")}`, bad: false });
      setName("");
    } catch (e) {
      // Without a usable example the name would match nobody, so it is not kept.
      if (created !== null) await api.deleteSubject(created).catch(() => {});
      setNote({ text: (e as Error).message, bad: true });
    } finally {
      setBusy(false);
      await onChanged().catch(() => {}); // the page already says when the app does not answer
    }
  }

  return (
    <section className="mt-10 max-w-3xl">
      <h2 className="text-3xl">Add someone from a picture</h2>
      <p className="mt-1 text-dim">Pick a clear picture. If it shows several faces, the largest one is used.</p>
      <div className="mt-4 flex flex-wrap items-end gap-3">
        <label className="flex-1 text-dim max-sm:basis-full">
          Name
          <input className="field mt-1 block w-full text-tungsten" value={name} maxLength={60} onChange={(e) => setName(e.target.value)} />
        </label>
        <label className="text-dim">
          This is a
          <select className="field mt-1 block text-tungsten" value={kind} onChange={(e) => setKind(e.target.value as Kind)}>
            <option value="person">person</option>
            <option value="cat">cat</option>
            <option value="dog">dog</option>
          </select>
        </label>
        <FilePick label={busy ? "Learning" : "Choose a picture"} disabled={busy || !name.trim()} onFile={(f) => void add(f)} />
      </div>
      <p role="status" className={`mt-2 ${note?.bad ? "text-alarm" : ""}`}>
        {note?.text}
      </p>
    </section>
  );
}
