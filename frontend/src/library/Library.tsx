import { useEffect, useState } from "react";
import { api, plural, type Failure, type Status } from "../lib/api";

const STAGES = [
  { id: "copies", label: "Making small copies", gives: "Shows pictures" },
  { id: "embed", label: "Learning what they show", gives: "For search by description" },
  { id: "faces", label: "Finding faces", gives: "For naming people" },
  { id: "pets", label: "Finding cats and dogs", gives: "For naming pets" },
  { id: "text", label: "Reading printed text", gives: "For finding words in pictures" },
];

export const stageLabel = (id: string) => STAGES.find((s) => s.id === id)?.label ?? "Looking through the folder";

export function Library({ status }: { status: Status | null }) {
  const [failures, setFailures] = useState<Failure[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [forget, setForget] = useState(false);
  const failed = status?.failed ?? 0;
  const state = status?.state;

  useEffect(() => {
    api.failures().then(setFailures, (e: Error) => setError(e.message));
  }, [failed, state]);

  async function run(work: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (!status) return <p className="px-4 pt-16 text-dim sm:px-8">Asking how the library is doing…</p>;
  const running = state === "running";
  const at = STAGES.findIndex((s) => s.id === status.stage);
  const complete = state === "idle" && status.photos > 0 && status.ready === status.photos;

  return (
    <div className="mx-auto max-w-6xl px-4 pt-8 pb-20 sm:px-8">
      <h1 className="text-5xl sm:text-7xl">
        {running
          ? "Looking through your pictures"
          : state === "paused"
            ? "Paused"
            : complete
              ? `${plural(status.photos, "picture")} ready`
              : status.photos
                ? `${plural(status.ready, "picture")} of ${status.photos.toLocaleString("en")} ready`
                : "Your library is empty"}
      </h1>
      <p className="mt-3 max-w-[62ch] text-lg text-dim">
        {status.photos || running
          ? "Your folder is only read, never changed. You can close this page or stop the app; the work continues where it left off."
          : "Set PHOTOS_DIR in the .env file to your pictures folder, restart the app, then start here."}
      </p>
      <div className="mt-6">
        {running ? (
          <button type="button" className="btn" disabled={busy} onClick={() => void run(api.pauseIndex)}>
            {busy ? "Pausing" : "Pause"}
          </button>
        ) : (
          <button type="button" className="btn btn-lit" disabled={busy} onClick={() => void run(api.startIndex)}>
            {state === "paused" ? "Continue" : status.photos ? "Look for new pictures" : "Start"}
          </button>
        )}
      </div>
      {(error || status.error) && (
        <p role="alert" className="mt-4 max-w-[62ch] text-alarm">
          {error || status.error}
        </p>
      )}

      {status.photos > 0 && (
        <ol className="mt-10 max-w-3xl">
          {STAGES.map((s, i) => {
            const now = running && i === at;
            const count = status.finished[s.id] ?? 0;
            return (
              <li
                key={s.id}
                className={`border-t border-rail py-3 ${now || count >= status.photos ? "" : "text-dim"}`}
              >
                <div className="flex flex-wrap justify-between gap-x-6">
                  <span className={now ? "font-semibold" : ""}>{s.label}</span>
                  <span className="tabular-nums">
                    {count.toLocaleString("en")} of {status.photos.toLocaleString("en")}
                  </span>
                </div>
                <p className="text-dim">{s.gives}</p>
                {now && (
                  <progress
                    className="stage mt-2 block h-1.5 w-full"
                    aria-label={s.label}
                    max={Math.max(1, status.total)}
                    value={status.done}
                  />
                )}
              </li>
            );
          })}
        </ol>
      )}

      {status.missing > 0 && !running && (
        <section className="mt-12 max-w-3xl">
          <h2 className="text-3xl">{plural(status.missing, "picture")} no longer in your folder</h2>
          <p className="mt-1 max-w-[62ch] text-dim">
            Their small copies, faces and printed words are kept, in case the drive is only unplugged.
          </p>
          {forget ? (
            <p className="mt-3 flex flex-wrap items-center gap-3">
              Delete what is kept about them?
              <button
                type="button"
                className="btn"
                disabled={busy}
                onClick={() => void run(api.forgetMissing).then(() => setForget(false))}
              >
                Delete
              </button>
              <button type="button" className="btn" onClick={() => setForget(false)}>
                Keep
              </button>
            </p>
          ) : (
            <button type="button" className="btn mt-3" onClick={() => setForget(true)}>
              Forget them
            </button>
          )}
        </section>
      )}

      {failures.length > 0 && (
        <section className="mt-12 max-w-3xl">
          <h2 className="text-3xl">{plural(failures.length, "problem")}</h2>
          <p className="mt-1 text-dim">The rest of your library is not affected.</p>
          <ul className="mt-4">
            {failures.map((f) => (
              <li key={`${f.id}-${f.stage}`} className="border-t border-rail py-3">
                <p className="font-semibold break-words">{f.path}</p>
                <p className="text-dim">
                  {stageLabel(f.stage)}: {f.error}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
