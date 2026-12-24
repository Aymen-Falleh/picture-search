import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { api, face, fileName, large, thumb, type Hit, type PhotoDetail, type Sighting, type Subject } from "../lib/api";
import { takeOrigin } from "../lib/origin";
import { gelColor } from "../ui/Gel";
import { Close, Next, Previous } from "../ui/icons";
import { NameForm } from "../ui/NameForm";

type Props = {
  id: number;
  hit: Hit | undefined; // set when a search led here
  asked: number[]; // the people and pets that were searched for
  reason: string; // how close it came to the words or the example
  subjects: Subject[];
  previous: number | null;
  next: number | null;
  onMove: (id: number) => void;
  onClose: () => void;
  onSimilar: () => void;
  onChanged: () => Promise<unknown>;
};

export function PhotoView(props: Props) {
  const { id, hit, subjects, previous, next, onMove } = props;
  const [leaving, setLeaving] = useState(false);
  function onClose() {
    if (leaving) return;
    setLeaving(true);
    setTimeout(props.onClose, 160);
  }
  const dialog = useRef<HTMLDialogElement>(null);
  const [photo, setPhoto] = useState<PhotoDetail | null>(null);
  const frame = useRef<HTMLDivElement>(null);
  const [error, setError] = useState("");
  const [pointed, setPointed] = useState<number | null>(null);

  const open = useRef(id);
  const load = useCallback(
    async (signal?: AbortSignal) => {
      const answer = await api.photo(id, signal);
      if (open.current === id) setPhoto(answer); // the next picture may be open by now
    },
    [id],
  );
  useLayoutEffect(() => {
    open.current = id;
  }, [id]);
  useLayoutEffect(() => {
    const shown = dialog.current!;
    shown.showModal();
    return () => shown.close(); // gives the keyboard position back to the page
  }, []);
  useEffect(() => {
    const stop = new AbortController();
    setError("");
    setPointed(null);
    load(stop.signal).catch((e: Error) => {
      if (e.name === "AbortError") return;
      setPhoto(null);
      setError(e.message);
    });
    return () => stop.abort();
  }, [load]);

  // The picture continues from where it was on the page instead of appearing out of nowhere.
  const shown = photo !== null;
  useLayoutEffect(() => {
    if (!shown || !frame.current) return;
    const from = takeOrigin();
    if (!from || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const to = frame.current.getBoundingClientRect();
    const x = from.left + from.width / 2 - to.left - to.width / 2;
    const y = from.top + from.height / 2 - to.top - to.height / 2;
    frame.current.animate(
      [{ transform: `translate(${x}px, ${y}px) scale(${from.height / to.height})` }, { transform: "none" }],
      { duration: 480, easing: "cubic-bezier(0.16, 1, 0.3, 1)" },
    );
  }, [shown]);

  async function changed() {
    await Promise.all([load(), props.onChanged()]);
  }

  const owner = (s: Sighting) => subjects.find((x) => x.id === s.subject_id);
  const ratio = photo ? photo.width / photo.height : 1;
  return (
    <dialog
      ref={dialog}
      aria-label={photo ? fileName(photo.path) : "Picture"}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onKeyDown={(e) => {
        if ((e.target as HTMLElement).closest("input, select")) return;
        if (e.key === "ArrowLeft" && previous !== null) onMove(previous);
        if (e.key === "ArrowRight" && next !== null) onMove(next);
      }}
      className={`photo-view ${leaving ? "leaving" : ""} fixed inset-0 m-0 h-dvh max-h-none w-screen max-w-none overflow-y-auto bg-house text-tungsten backdrop:bg-transparent lg:overflow-hidden`}
    >
      <div className="grid min-h-full lg:h-full lg:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="relative grid min-h-[50dvh] place-items-center p-3 sm:p-6">
          {photo && (
            <div
              ref={frame}
              className="relative max-w-full"
              style={{
                aspectRatio: ratio,
                width: `min(100%, ${(ratio * 88).toFixed(2)}dvh, ${photo.width}px)`,
                background: `center / cover url(${thumb(photo.id)})`,
              }}
            >
              <img key={photo.id} src={large(photo.id)} alt={fileName(photo.path)} className="size-full" />
              {photo.sightings.map((s) => (
                <span
                  key={s.id}
                  aria-hidden="true"
                  className="pointer-events-none absolute border-2 transition-opacity"
                  style={{
                    left: `${s.x * 100}%`,
                    top: `${s.y * 100}%`,
                    width: `${s.w * 100}%`,
                    height: `${s.h * 100}%`,
                    borderColor: owner(s) ? gelColor(owner(s)!) : "var(--color-tungsten)",
                    opacity: pointed === s.id ? 1 : 0,
                  }}
                />
              ))}
            </div>
          )}
          {error && (
            <p role="alert" className="text-lg">
              {error}
            </p>
          )}
        </div>

        <div className="side flex min-h-0 flex-col bg-wing">
          <div className="flex justify-between gap-2 p-4">
            <div className="flex gap-2">
              <button
                type="button"
                className="btn"
                aria-label="Previous picture"
                disabled={previous === null}
                onClick={() => previous !== null && onMove(previous)}
              >
                <Previous />
              </button>
              <button
                type="button"
                className="btn"
                aria-label="Next picture"
                disabled={next === null}
                onClick={() => next !== null && onMove(next)}
              >
                <Next />
              </button>
            </div>
            <button type="button" className="btn" onClick={onClose}>
              <Close /> Close
            </button>
          </div>
          {photo && (
            <div className="min-h-0 flex-1 space-y-7 overflow-y-auto px-4 pt-2 pb-8">
              <button type="button" className="btn btn-lit w-full" onClick={props.onSimilar}>
                Find similar pictures
              </button>
              {hit && <Why hit={hit} reason={props.reason} photo={photo} subjects={subjects.filter((s) => props.asked.includes(s.id))} />}
              {photo.sightings.length > 0 && (
                <section>
                  <h2 className="mb-3 text-2xl">In this picture</h2>
                  <ul className="space-y-5">
                    {photo.sightings.map((s) => (
                      <Seen
                        key={s.id}
                        sighting={s}
                        subjects={subjects}
                        onPoint={(on) => setPointed(on ? s.id : null)}
                        onChanged={changed}
                      />
                    ))}
                  </ul>
                </section>
              )}
              {photo.text && (
                <section>
                  <h2 className="mb-2 text-2xl">Text in the picture</h2>
                  <p className="max-h-48 overflow-y-auto break-words" tabIndex={0}>
                    {photo.text.split("\n").join(" · ")}
                  </p>
                </section>
              )}
              <section>
                <h2 className="mb-2 text-2xl">File</h2>
                <p className="break-words">{photo.path}</p>
                <p className="text-dim tabular-nums">
                  {photo.width} × {photo.height}
                  {photo.taken_at && `, taken ${photo.taken_at.slice(0, 10)}`}
                </p>
              </section>
            </div>
          )}
        </div>
      </div>
    </dialog>
  );
}

function Why({ hit, reason, photo, subjects }: { hit: Hit; reason: string; photo: PhotoDetail; subjects: Subject[] }) {
  const present = subjects.filter((s) => photo.sightings.some((x) => x.subject_id === s.id));
  return (
    <section>
      <h2 className="mb-2 text-2xl">{hit.strong ? "Why it matched" : "Why it might fit"}</h2>
      <ul className="space-y-1">
        {present.map((s) => (
          <li key={s.id}>{s.name} is in it</li>
        ))}
        {hit.text && <li>It says “{hit.text}”</li>}
        {reason && <li>{reason}</li>}
      </ul>
    </section>
  );
}

type SeenProps = {
  sighting: Sighting;
  subjects: Subject[];
  onPoint: (on: boolean) => void;
  onChanged: () => Promise<unknown>;
};

function Seen({ sighting, subjects, onPoint, onChanged }: SeenProps) {
  const [busy, setBusy] = useState(false);
  const [sure, setSure] = useState(false);
  const [error, setError] = useState("");
  const subject = subjects.find((s) => s.id === sighting.subject_id);
  const thing = sighting.kind === "person" ? "face" : sighting.kind;

  async function run(work: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await work();
      await onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const answer = (subjectId: number | null) => run(() => api.assign(sighting.id, subjectId));

  return (
    <li
      className="flex gap-3"
      onPointerEnter={() => onPoint(true)}
      onPointerLeave={() => onPoint(false)}
      onFocus={() => onPoint(true)}
      onBlur={() => onPoint(false)}
    >
      <img src={face(sighting.id)} alt={subject?.name ?? `Unnamed ${thing}`} className="size-16 object-cover" />
      <div className="min-w-0 flex-1">
        {subject ? (
          <>
            <p className="font-semibold">
              <span
                aria-hidden="true"
                className="mr-2 inline-block size-3"
                style={{ background: gelColor(subject) }}
              />
              {subject.name}
            </p>
            <p className="text-dim">{sighting.confirmed ? "Named by you" : "Recognized by the app"}</p>
            <div className="mt-1 flex gap-4">
              {!sighting.confirmed && (
                <button type="button" className="link min-h-8" disabled={busy} onClick={() => answer(subject.id)}>
                  Yes, correct
                </button>
              )}
              <button type="button" className="link min-h-8" disabled={busy} onClick={() => answer(null)}>
                Not {subject.name}
              </button>
            </div>
          </>
        ) : (
          <NameForm
            kind={sighting.kind}
            sightings={[sighting.id]}
            subjects={subjects}
            label={`Name this ${thing}`}
            onDone={onChanged}
          />
        )}
        {sure ? (
          <p className="mt-1 flex flex-wrap items-center gap-x-4">
            Remove it from this picture?
            <button type="button" className="link min-h-8" disabled={busy} onClick={() => run(() => api.dismiss(sighting.id))}>
              Remove
            </button>
            <button type="button" className="link min-h-8" onClick={() => setSure(false)}>
              Keep
            </button>
          </p>
        ) : (
          <button type="button" className="link mt-1 min-h-8" onClick={() => setSure(true)}>
            Not a {thing}
          </button>
        )}
        {error && (
          <p role="alert" className="text-alarm">
            {error}
          </p>
        )}
      </div>
    </li>
  );
}
