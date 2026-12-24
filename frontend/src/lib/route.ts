import { useMemo, useSyncExternalStore } from "react";
import type { Mode } from "./api";

/**
 * Everything worth going back to lives in the browser's history, so Back, Forward and reload work.
 * The words searched for are kept beside the address, not in it: browsers can send their history
 * to an online account, and searches here name people. An address with `?q=` still works.
 */
export type Route = {
  view: "pictures" | "people" | "library";
  q: string;
  who: number[] | null; // null: let the app read names from the sentence
  mode: Mode;
  like: number | null;
  photo: number | null;
  example: number | null; // a dropped picture, known until the page is closed
};
type Beside = { q?: string; example?: number | null; opened?: boolean } | null;

const EMPTY: Route = {
  view: "pictures", q: "", who: null, mode: "together", like: null, photo: null, example: null,
};
const listeners = new Set<() => void>();
const beside = () => window.history.state as Beside;

const given = new URLSearchParams(window.location.search);
if (given.has("q")) {
  const q = given.get("q")!.slice(0, 300);
  given.delete("q");
  window.history.replaceState({ q }, "", given.size ? `?${given}` : "/");
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  window.addEventListener("popstate", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("popstate", listener);
  };
}

const id = (value: string | null) => (value && /^\d+$/.test(value) ? Number(value) : null);

/** A text that is the same as long as nothing changed. */
const here = () => JSON.stringify([window.location.search, beside()?.q ?? "", beside()?.example ?? null]);

function parse(snapshot: string): Route {
  const [address, q, example] = JSON.parse(snapshot) as [string, string, number | null];
  const p = new URLSearchParams(address);
  const view = p.get("view");
  const mode = p.get("mode");
  return {
    view: view === "people" || view === "library" ? view : "pictures",
    q,
    who: p.has("who")
      ? p.get("who")!.split(",").map(id).filter((n): n is number => n !== null)
      : null,
    mode: mode === "any" || mode === "only" ? mode : "together",
    like: id(p.get("like")),
    photo: id(p.get("photo")),
    example,
  };
}

/** The address of a page, without the words searched for. */
export function href(change: Partial<Omit<Route, "q" | "example">>) {
  const r = { ...EMPTY, ...change };
  const p = new URLSearchParams();
  if (r.view !== "pictures") p.set("view", r.view);
  if (r.who) p.set("who", r.who.join(","));
  if (r.mode !== "together") p.set("mode", r.mode);
  if (r.like !== null) p.set("like", String(r.like));
  if (r.photo !== null) p.set("photo", String(r.photo));
  const text = p.toString();
  return text ? `?${text}` : "/";
}

function write(to: string, state: Beside, replace: boolean) {
  window.history[replace ? "replaceState" : "pushState"](state, "", to);
  for (const listener of listeners) listener();
}

export function go(change: Partial<Route>, options: { keep?: boolean; replace?: boolean } = {}) {
  const r = { ...(options.keep ? parse(here()) : EMPTY), ...change };
  write(href(r), { q: r.q, example: r.example }, options.replace ?? false);
}

export const followed = (to: string) => write(to, null, false);

/** Opening a picture adds one step to the history; moving on from it does not. */
export function openPhoto(photo: number) {
  const now = parse(here());
  const already = now.photo !== null;
  write(href({ ...now, photo }), already ? beside() : { ...beside(), opened: true }, already);
}

/** Closing takes that step back, so Back never has to be pressed twice. */
export function closePhoto() {
  if (beside()?.opened) window.history.back();
  else go({ photo: null }, { keep: true, replace: true });
}

export function useRoute(): Route {
  const now = useSyncExternalStore(subscribe, here);
  return useMemo(() => parse(now), [now]);
}
