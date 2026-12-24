export type Kind = "person" | "cat" | "dog";
export type Mode = "together" | "any" | "only";
export type Photo = { id: number; path: string; width: number; height: number };
export type Hit = { id: number; score: number; strong: boolean; text: string | null };
export type Found = {
  query: string;
  searched: number;
  ms: number;
  results: Hit[];
  closest: number[];
  subjects?: number[];
  mode?: Mode;
};
export type Sighting = {
  id: number;
  kind: Kind;
  x: number;
  y: number;
  w: number;
  h: number;
  subject_id: number | null;
  confirmed: number;
  similarity: number | null;
};
export type PhotoDetail = Photo & { taken_at: string | null; text: string; sightings: Sighting[] };
export type Subject = {
  id: number;
  name: string;
  kind: Kind;
  aliases: string[];
  photos: number;
  cover: number | null;
  color: number | null;
};
export type Group = { kind: Kind; sightings: number[]; photos: number };
export type Status = {
  state: "idle" | "running" | "paused" | "failed";
  stage: string;
  done: number;
  total: number;
  failed: number;
  error: string;
  photos: number;
  missing: number; // known pictures that are no longer in the folder
  ready: number;
  finished: Record<string, number>; // pictures done, per stage
};
export type SpaceData = {
  columns: number;
  places: [id: number, column: number, row: number][];
  cell: number;
  size: number;
  sheets: { key: string; photos: number[] }[];
};
export type Failure = { id: number; path: string; stage: string; error: string };

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new Error("The app is not answering. Check that its container is running.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    throw new Error(
      typeof detail === "string"
        ? detail
        : response.status === 422
          ? "That can't be used as it is. Shorten it or change it and try again."
          : `The app could not do that (error ${response.status}).`,
    );
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

function send<T>(method: string, path: string, body?: unknown, signal?: AbortSignal) {
  return call<T>(path, {
    method,
    signal,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

function upload<T>(path: string, file: File, text = "", signal?: AbortSignal) {
  const form = new FormData();
  form.set("file", file);
  if (text) form.set("text", text);
  return call<T>(path, { method: "POST", body: form, signal });
}

export const api = {
  photos: () => call<Photo[]>("/photos"),
  space: () => call<SpaceData>("/space"),
  photo: (id: number, signal?: AbortSignal) => call<PhotoDetail>(`/photos/${id}`, { signal }),
  search: (text: string, subjects: number[] | null, mode: Mode, signal?: AbortSignal) =>
    send<Found>("POST", "/search", { text, subjects, mode }, signal),
  searchLike: (file: File, text: string, signal?: AbortSignal) =>
    upload<Found>("/search/image", file, text, signal),
  similar: (id: number, signal?: AbortSignal) => call<Found>(`/photos/${id}/similar`, { signal }),
  subjects: () => call<Subject[]>("/subjects"),
  groups: () => call<Group[]>("/groups"),
  addSubject: (name: string, kind: Kind, sightings: number[] = []) =>
    send<{ id: number }>("POST", "/subjects", { name, kind, sightings }),
  changeSubject: (id: number, change: { name?: string; aliases?: string[] }) =>
    send("PATCH", `/subjects/${id}`, change),
  deleteSubject: (id: number) => send<void>("DELETE", `/subjects/${id}`),
  mergeSubjects: (id: number, other: number) => send("POST", `/subjects/${id}/merge/${other}`),
  addExample: (id: number, file: File) =>
    upload<{ photos: number }>(`/subjects/${id}/examples`, file),
  confirm: (id: number, sightings: number[]) =>
    send("POST", `/subjects/${id}/sightings`, { sightings }),
  assign: (sighting: number, subject_id: number | null) =>
    send("POST", `/sightings/${sighting}/assign`, { subject_id }),
  dismiss: (sighting: number) => send<void>("DELETE", `/sightings/${sighting}`),
  startIndex: () => send("POST", "/index/start"),
  pauseIndex: () => send("POST", "/index/pause"),
  forgetMissing: () => send("DELETE", "/index/missing"),
  failures: () => call<Failure[]>("/index/errors"),
};

export const thumb = (id: number) => `/api/photos/${id}/image`;
export const large = (id: number) => `/api/photos/${id}/image?size=large`;
export const face = (sighting: number) => `/api/sightings/${sighting}/image`;
export const fileName = (path: string) => path.split("/").pop() ?? path;
export const seconds = (ms: number) => (ms < 950 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`);
export const plural = (n: number, one: string, many = `${one}s`) =>
  `${n.toLocaleString("en")} ${n === 1 ? one : many}`;
