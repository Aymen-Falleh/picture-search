import { LazyMotion } from "motion/react";
import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { api, thumb, type Found, type Mode } from "./lib/api";
import { useLibrary, useStatus } from "./lib/data";
import { closePhoto, go, href, openPhoto, useRoute, type Route } from "./lib/route";
import { useSpace } from "./lib/view";
import { Library, stageLabel } from "./library/Library";
import { People } from "./people/People";
import { PhotoView } from "./photo/PhotoView";
import { names, Pictures } from "./search/Pictures";
import { SearchDock } from "./search/SearchDock";
import { Link } from "./ui/Link";

const JOIN: Record<Mode, [string, string]> = {
  together: ["and", ""],
  any: ["or", ""],
  only: ["and", "only "],
};

const Stage = lazy(() => import("./space/Stage"));
const loadDrag = () => import("./ui/drag").then((d) => d.default);
const NOBODY: number[] = [];

export function App() {
  const { deep, able, reduced, choose, giveUp } = useSpace();
  const route = useRoute();
  const { status, lost } = useStatus();
  // While pictures come in, look again every ten of them rather than for each one.
  const refresh = `${status?.state}-${status?.stage}-${Math.floor((status?.done ?? 0) / 10)}`;
  const { photos, subjects, reloadSubjects, error: libraryError } = useLibrary(refresh);
  const [example, setExample] = useState<{ file: File; preview: string } | null>(null);
  const [found, setFound] = useState<Found | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [again, setAgain] = useState(0);
  const [dragging, setDragging] = useState(false);

  const { q, who, mode, like, view } = route;
  const whoKey = who?.join(",");
  useEffect(() => {
    const stop = new AbortController();
    const search = example
      ? api.searchLike(example.file, q, stop.signal)
      : like !== null
        ? api.similar(like, stop.signal)
        : q || who?.length
          ? api.search(q, who, mode, stop.signal)
          : null;
    setError("");
    if (!search) {
      setFound(null);
      setBusy(false);
      return;
    }
    setBusy(true);
    search
      .then((result) => {
        setFound(result);
        setBusy(false);
        window.scrollTo({ top: 0 });
      })
      .catch((e: Error) => {
        if (e.name === "AbortError") return;
        setError(e.message);
        setBusy(false);
      });
    return () => stop.abort();
    // `whoKey` stands for `who`, whose identity changes with every address change.
  }, [q, whoKey, mode, like, example, again]);

  useEffect(() => () => void (example && URL.revokeObjectURL(example.preview)), [example]);

  function useExample(file: File) {
    if (!file.type.startsWith("image/") && !/\.hei[cf]$/i.test(file.name)) {
      setError("That file is not a picture.");
      return;
    }
    setExample({ file, preview: URL.createObjectURL(file) });
    go({});
  }

  // Names the app read in the sentence are shown as switched-on gels, so they can be corrected.
  const lit = who ?? found?.subjects ?? NOBODY;
  const usedMode = who ? mode : (found?.mode ?? mode);
  const rest = who || !found?.subjects?.length ? q : found.query;
  const ask = (change: Partial<Route>) => {
    setExample(null);
    go(change);
  };

  const order = useMemo(
    () =>
      found
        ? [...found.results.map((r) => r.id), ...found.closest]
        : (photos ?? []).map((p) => p.id),
    [found, photos],
  );
  const at = route.photo === null ? -1 : order.indexOf(route.photo);

  const [joiner, before] = JOIN[usedMode];
  const asked = [
    lit.length ? before + names(lit, subjects, joiner) : "",
    rest && `“${rest}”`,
    example && "your example picture",
    like !== null && "pictures like this one",
  ]
    .filter(Boolean)
    .join(", ");

  const working = status?.state === "running";
  const problem = error || libraryError;
  const stage = deep && Boolean(photos?.length) && !problem;
  return (
    <LazyMotion features={loadDrag} strict>
    <div
      onDragOver={(e) => {
        if (!e.dataTransfer.types.includes("Files")) return;
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={(e) => {
        if (!e.relatedTarget) setDragging(false);
      }}
      onDrop={(e) => {
        const file = e.dataTransfer.files[0];
        if (!file) return;
        e.preventDefault();
        setDragging(false);
        useExample(file);
      }}
    >
      <nav aria-label="Main" className="sticky top-0 z-10 flex items-center gap-x-6 bg-house px-4 sm:px-8">
        {(
          [
            ["pictures", "Pictures"],
            ["people", "People & pets"],
            ["library", "Library"],
          ] as const
        ).map(([id, label]) => (
          <Link
            key={id}
            to={href({ view: id })}
            aria-current={view === id ? "page" : undefined}
            onClick={() => setExample(null)}
            className="border-b-2 border-transparent py-3 font-semibold text-dim hover:text-tungsten aria-[current]:border-tungsten aria-[current]:text-tungsten"
          >
            {label}
          </Link>
        ))}
        <p role="status" className="ml-auto truncate text-dim max-sm:hidden">
          {lost ? (
            <span className="text-alarm">The app stopped answering. Trying again…</span>
          ) : working ? (
            <span className="tabular-nums">
              {stageLabel(status.stage)}, {status.done} of {status.total}
            </span>
          ) : null}
        </p>
        {view === "pictures" && able && (
          <button
            type="button"
            className="link min-h-11 whitespace-nowrap max-sm:ml-auto"
            onClick={() => choose(deep ? "grid" : "space")}
          >
            {deep ? "Show grid" : "Show space"}
          </button>
        )}
      </nav>

      {view === "people" && <People subjects={subjects} refresh={refresh} onChanged={reloadSubjects} />}
      {view === "library" && <Library status={status} />}
      {view === "pictures" && (
        <>
          {stage && (
            <Suspense fallback={null}>
              <Stage
                photos={photos!}
                found={found}
                people={lit}
                still={reduced}
                onOpen={openPhoto}
                onFail={giveUp}
              />
            </Suspense>
          )}
          <main className={stage ? "" : "pb-72"}>
            <Pictures
              photos={photos}
              status={status}
              found={found}
              asked={asked}
              error={problem}
              stage={stage}
              onGrid={() => choose("grid")}
              onOpen={openPhoto}
            />
          </main>
          {photos !== null && photos.length > 0 && (
            <SearchDock
              text={rest}
              who={lit}
              mode={usedMode}
              subjects={subjects}
              example={example?.preview ?? (like !== null ? thumb(like) : null)}
              busy={busy}
              onAsk={(text) => {
                setAgain((n) => n + 1);
                if (example) go({ q: text });
                else ask({ q: text, who: lit.length && text === rest ? lit : null, mode: usedMode });
              }}
              onWho={(next, text) => ask({ q: text, who: next, mode: usedMode })}
              onMode={(next) => ask({ q: rest, who: lit, mode: next })}
              onExample={useExample}
              onClear={() => ask({})}
            />
          )}
        </>
      )}

      {route.photo !== null && (
        <PhotoView
          id={route.photo}
          hit={found?.results.find((r) => r.id === route.photo)}
          asked={lit}
          subjects={subjects}
          previous={at > 0 ? order[at - 1] : null}
          next={at >= 0 && at < order.length - 1 ? order[at + 1] : null}
          onMove={openPhoto}
          onClose={closePhoto}
          onSimilar={() => ask({ like: route.photo })}
          onChanged={reloadSubjects}
        />
      )}
      {dragging && (
        <div className="pointer-events-none fixed inset-0 z-20 grid place-items-center bg-house/85">
          <p className="font-bill text-5xl font-bold sm:text-7xl">Drop it to find pictures like it</p>
        </div>
      )}
    </div>
    </LazyMotion>
  );
}
