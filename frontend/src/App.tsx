import { LazyMotion } from "motion/react";
import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { api, thumb, type Found, type Mode } from "./lib/api";
import { useLibrary, useStatus } from "./lib/data";
import { closePhoto, go, href, openPhoto, useRoute } from "./lib/route";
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
// Pictures dropped in to search with. The history refers to them by number.
const examples = new Map<number, { file: File; preview: string }>();
const ORDINAL = new Intl.PluralRules("en", { type: "ordinal" });
const ENDING: Record<string, string> = { one: "st", two: "nd", few: "rd", other: "th" };
const inQuotes = (text: string) => (/["“”]/.test(text) ? text : `“${text}”`);
const ordinal = (n: number) => `${n}${ENDING[ORDINAL.select(n)]}`;

export function App() {
  const { deep, able, reduced, choose, giveUp } = useSpace();
  const route = useRoute();
  const { status, lost } = useStatus();
  // While pictures come in, look again every ten of them rather than for each one.
  const refresh = `${status?.state}-${status?.stage}-${Math.floor((status?.done ?? 0) / 10)}`;
  const { photos, subjects, reloadSubjects, error: libraryError } = useLibrary(refresh);
  const [found, setFound] = useState<Found | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ text: string; again: boolean } | null>(null);
  const [aimed, setAimed] = useState<number[] | null>(null);
  // "See all in the grid" applies to that one search and is not remembered.
  const [gridFor, setGridFor] = useState<object | null>(null);
  const [again, setAgain] = useState(0);
  const [dragging, setDragging] = useState(false);

  const { q, who, mode, like, view } = route;
  const example = route.example === null ? null : (examples.get(route.example) ?? null);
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
    setError(null);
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
        // Names typed next to chosen ones join them, so they too can be switched off.
        if (who?.length && result.subjects && result.subjects.length > who.length)
          go({ q: result.query, who: result.subjects }, { keep: true, replace: true });
        window.scrollTo({ top: 0 });
      })
      .catch((e: Error) => {
        if (e.name === "AbortError") return;
        setFound(null);
        setError({ text: e.message, again: true });
        setBusy(false);
      });
    return () => stop.abort();
    // `whoKey` stands for `who`, whose identity changes with every address change.
  }, [q, whoKey, mode, like, example, again]);

  function useExample(file: File) {
    if (!file.type.startsWith("image/") && !/\.hei[cf]$/i.test(file.name)) {
      setError({ text: "That file is not a picture. Choose a photo or an image file.", again: false });
      return;
    }
    const id = Date.now(); // also different from those of earlier visits
    examples.set(id, { file, preview: URL.createObjectURL(file) });
    go({ example: id });
  }

  // Names the app read in the sentence are shown as switched-on gels, so they can be corrected.
  const lit = who ?? found?.subjects ?? NOBODY;
  const usedMode = who ? mode : (found?.mode ?? mode);
  const rest = who || !found?.subjects?.length ? q : found.query;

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
    rest && inQuotes(rest),
    example && "your example picture",
    like !== null && "pictures like this one",
  ]
    .filter(Boolean)
    .join(", ");

  const working = status?.state === "running";
  const flat = !deep || (found !== null && gridFor === found);
  // The space needs some pictures it can arrange; until then the grid shows them all.
  const stage = view === "pictures" && !flat && Boolean(photos?.length) && (!status || status.ready >= Math.min(25, status.photos));
  const lights = useMemo(
    () => (aimed ?? lit).flatMap((id) => subjects.find((s) => s.id === id) ?? []),
    [aimed, lit, subjects],
  );
  const rank = found?.results.findIndex((r) => r.id === route.photo) ?? -1;
  const printedOnly = /^["“][^"“”]+["”]$/.test(rest); // then the printed words are the reason
  const goal = printedOnly ? "" : rest ? inQuotes(rest) : example ? "your example picture" : like !== null ? "the picture you started from" : "";
  const reason =
    rank < 0 || !goal
      ? ""
      : `${rank ? `The ${ordinal(rank + 1)} closest` : "The closest"} to ${goal}${lit.length ? "" : `, of ${found!.searched.toLocaleString("en")} pictures`}`;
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
      <nav aria-label="Main" className={`sticky top-0 z-10 flex flex-wrap items-center gap-x-6 px-4 max-sm:gap-x-4 sm:px-8 ${stage ? "shade-down" : "bg-house"}`}>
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
            className="border-b-2 border-transparent py-3 whitespace-nowrap font-semibold text-dim hover:text-tungsten aria-[current]:border-tungsten aria-[current]:text-tungsten"
          >
            {label}
          </Link>
        ))}
        <p role="status" className={`ml-auto truncate text-dim ${lost ? "max-sm:order-last max-sm:basis-full max-sm:pb-2" : "max-sm:hidden"}`}>
          {lost ? (
            <span className="text-alarm">The app stopped answering. Trying again…</span>
          ) : working ? (
            <span className="tabular-nums">
              {stageLabel(status.stage)}, {status.done} of {status.total}
            </span>
          ) : null}
        </p>
        {view === "pictures" && able && Boolean(photos?.length) && (
          <button
            type="button"
            className="link min-h-11 whitespace-nowrap max-sm:ml-auto"
            onClick={() => {
              setGridFor(null);
              choose(flat ? "space" : "grid");
            }}
          >
            {flat ? "Show space" : "Show grid"}
          </button>
        )}
      </nav>

      <main className={view === "pictures" && !stage ? "pb-72 short:pb-8" : ""}>
      {view === "people" && <People subjects={subjects} refresh={refresh} onChanged={reloadSubjects} />}
      {view === "library" && <Library status={status} />}
      {view === "pictures" && (
        <>
          {/* First in reading order: ask, then look. On screen it stays at the bottom. */}
          {photos !== null && photos.length > 0 && (
            <SearchDock
              text={rest}
              who={lit}
              mode={usedMode}
              subjects={subjects}
              example={example?.preview ?? (like !== null ? thumb(like) : null)}
              busy={busy}
              stage={stage}
              aimed={aimed}
              onAim={setAimed}
              problem={
                error
                  ? { text: error.text, retry: error.again ? () => setAgain((n) => n + 1) : null }
                  : libraryError
                    ? { text: libraryError, retry: () => window.location.reload() }
                    : null
              }
              onAsk={(text) => {
                setAgain((n) => n + 1);
                if (example) go({ q: text, example: route.example });
                else if (lit.length) go({ q: text, who: lit, mode: usedMode }); // what is lit stays lit
                else go({ q: text, who: text === rest ? who : null });
              }}
              onWho={(next, text) => {
                // Switching off a name the app read by mistake gives its word back: "a red rose".
                const misread = !next.length && who === null && text === rest;
                go({ q: misread ? q : text, who: next, mode: next.length ? usedMode : "together" });
              }}
              onMode={(next) => go({ q: rest, who: lit, mode: next })}
              onExample={useExample}
              onClear={() => go({})}
            />
          )}
          {stage && (
            <Suspense fallback={null}>
              <Stage
                photos={photos!}
                version={`${Math.ceil((status?.ready ?? 0) / 25)}-${Math.ceil(photos!.length / 25)}-${status?.state === "running"}`}
                found={found}
                people={lights}
                still={reduced}
                onOpen={openPhoto}
                onFail={giveUp}
              />
            </Suspense>
          )}
            <Pictures
              photos={photos}
              status={status}
              found={found}
              asked={asked}
              error={photos ? "" : libraryError}
              stage={stage}
              onGrid={() => setGridFor(found)}
              onRetry={() => window.location.reload()}
              onOpen={openPhoto}
            />
        </>
      )}
      </main>

      {route.photo !== null && (
        <PhotoView
          id={route.photo}
          hit={found?.results.find((r) => r.id === route.photo)}
          asked={lit}
          reason={reason}
          subjects={subjects}
          previous={at > 0 ? order[at - 1] : null}
          next={at >= 0 && at < order.length - 1 ? order[at + 1] : null}
          onMove={openPhoto}
          onClose={closePhoto}
          onSimilar={() => go({ like: route.photo })}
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
