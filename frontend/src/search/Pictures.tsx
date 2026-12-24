import type { Found, Photo, Status, Subject } from "../lib/api";
import { plural, seconds } from "../lib/api";
import { FEATURED, MAYBE } from "../space/scene";
import { href } from "../lib/route";
import { Link } from "../ui/Link";
import { PictureRows } from "../ui/PictureRows";

type Props = {
  photos: Photo[] | null;
  status: Status | null;
  found: Found | null;
  asked: string; // what was searched for, in words
  error: string; // the library itself could not be loaded
  stage: boolean; // the pictures themselves are shown in the 3D space
  onOpen: (id: number) => void;
  onGrid: () => void;
  onRetry: () => void;
};

export function names(ids: number[], subjects: Subject[], joiner = "and") {
  const found = ids.map((id) => subjects.find((s) => s.id === id)?.name ?? "someone deleted");
  return found.length < 2 ? found.join("") : `${found.slice(0, -1).join(", ")} ${joiner} ${found.at(-1)}`;
}

export function Pictures({ photos, status, found, asked, error, stage, onOpen, onGrid, onRetry }: Props) {
  if (error) {
    return (
      <div role="alert" className="max-w-[60ch] px-4 pt-16 sm:px-8">
        <h1 className="text-5xl">Your library did not open</h1>
        <p className="mt-4 text-lg">{error}</p>
        <button type="button" className="btn btn-lit mt-6" onClick={onRetry}>
          Try again
        </button>
      </div>
    );
  }
  if (!photos) return <p className="px-4 pt-16 text-dim sm:px-8">Opening your library…</p>;
  if (!photos.length) return <FirstRun status={status} />;

  if (!found) {
    if (stage) return <h1 className="sr-only">Your pictures</h1>;
    return (
      <>
        <h1 className="sr-only">Your pictures</h1>
        <PictureRows photos={photos} label="Your pictures" unlit onOpen={onOpen} />
      </>
    );
  }

  if (stage) {
    const strong = found.results.filter((r) => r.strong).length;
    const mixed = strong > 0 && strong < found.results.length;
    const hidden = found.results.length - (mixed ? Math.min(FEATURED, strong + MAYBE) : FEATURED);
    return (
      <div className="stage-title pointer-events-none relative isolate px-4 pt-6 sm:px-8">
        <ResultTitle found={found} asked={asked} stage />
        {!found.results.length && found.closest.length > 0 && (
          <p id="result-note" className="mt-1 text-lg">
            Try fewer words, or describe what can be seen. These come closest.
          </p>
        )}
        {hidden > 0 && (
          <button type="button" className="link pointer-events-auto absolute top-8 right-8" onClick={onGrid}>
            See all {found.results.length} in the grid
          </button>
        )}
      </div>
    );
  }

  const byId = new Map(photos.map((p) => [p.id, p]));
  const pick = (ids: number[]) => ids.map((id) => byId.get(id)).filter((p) => p !== undefined);
  const strong = pick(found.results.filter((r) => r.strong).map((r) => r.id));
  const weak = pick(found.results.filter((r) => !r.strong).map((r) => r.id));
  const closest = pick(found.closest);

  return (
    <div className="px-4 pt-6 sm:px-8">
      <ResultTitle found={found} asked={asked} />
      {strong.length > 0 && <PictureRows photos={strong} label="Matches" onOpen={onOpen} />}
      {weak.length > 0 && (
        <section className="mt-10">
          <h2 className="mb-3 text-3xl">{strong.length ? "These might also fit" : "These might fit"}</h2>
          <PictureRows photos={weak} label="Possible matches" onOpen={onOpen} />
        </section>
      )}
      {!found.results.length && (
        <section>
          <p className="mb-6 max-w-[60ch]">
            Try fewer words, or describe what can be seen in the picture.
          </p>
          {closest.length > 0 && (
            <>
              <h2 className="mb-3 text-3xl">The closest pictures in your library</h2>
              <PictureRows photos={closest} label="Closest pictures" unlit onOpen={onOpen} />
            </>
          )}
        </section>
      )}
    </div>
  );
}

type TitleProps = { found: Found; asked: string; stage?: boolean };

function ResultTitle({ found, asked, stage = false }: TitleProps) {
  const strong = found.results.filter((r) => r.strong).length;
  return (
    <header id="result-title" className={`w-fit ${stage ? "" : "mb-6"}`} aria-live="polite">
      <h1 className="text-5xl sm:text-7xl">
        {strong
          ? `${plural(strong, "picture")} ${strong === 1 ? "matches" : "match"}`
          : found.results.length
            ? "Nothing certain"
            : "No good match"}
      </h1>
      <p className={`mt-2 text-lg ${stage ? "" : "text-dim"}`}>
        {asked} · looked at {plural(found.searched, "picture")} in {seconds(found.ms)}
      </p>
    </header>
  );
}

function FirstRun({ status }: { status: Status | null }) {
  const running = status?.state === "running";
  return (
    <div className="max-w-[62ch] px-4 pt-16 sm:px-8">
      <h1 className="text-5xl sm:text-7xl">
        {running ? "Your pictures are coming in" : "No pictures yet"}
      </h1>
      <p className="mt-5 text-lg">
        {running
          ? "They appear here as soon as they are ready. You can search before the work is finished."
          : "Let the app look through your folder once. Your pictures are only read, never changed, and nothing leaves this computer."}
      </p>
      <Link to={href({ view: "library" })} className="btn btn-lit mt-6">
        Open the library
      </Link>
    </div>
  );
}
