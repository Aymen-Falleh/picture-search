import { useMemo, useSyncExternalStore } from "react";
import type { Mode } from "./api";

/** Everything worth going back to lives in the address, so Back, Forward and reload work. */
export type Route = {
  view: "pictures" | "people" | "library";
  q: string;
  who: number[] | null; // null: let the app read names from the sentence
  mode: Mode;
  like: number | null;
  photo: number | null;
};

const EMPTY: Route = { view: "pictures", q: "", who: null, mode: "together", like: null, photo: null };
const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  window.addEventListener("popstate", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("popstate", listener);
  };
}

const id = (value: string | null) => (value && /^\d+$/.test(value) ? Number(value) : null);

function parse(address: string): Route {
  const p = new URLSearchParams(address);
  const view = p.get("view");
  const mode = p.get("mode");
  return {
    view: view === "people" || view === "library" ? view : "pictures",
    q: (p.get("q") ?? "").slice(0, 300),
    who: p.has("who")
      ? p.get("who")!.split(",").map(id).filter((n): n is number => n !== null)
      : null,
    mode: mode === "any" || mode === "only" ? mode : "together",
    like: id(p.get("like")),
    photo: id(p.get("photo")),
  };
}

export function href(change: Partial<Route>, from: Route = EMPTY) {
  const r = { ...from, ...change };
  const p = new URLSearchParams();
  if (r.view !== "pictures") p.set("view", r.view);
  if (r.q) p.set("q", r.q);
  if (r.who) p.set("who", r.who.join(","));
  if (r.mode !== "together") p.set("mode", r.mode);
  if (r.like !== null) p.set("like", String(r.like));
  if (r.photo !== null) p.set("photo", String(r.photo));
  const text = p.toString();
  return text ? `?${text}` : "/";
}

export function go(change: Partial<Route>, options: { keep?: boolean; replace?: boolean } = {}) {
  const from = options.keep ? parse(window.location.search) : EMPTY;
  followed(href(change, from), options.replace);
}

export function followed(to: string, replace = false) {
  window.history[replace ? "replaceState" : "pushState"](null, "", to);
  for (const listener of listeners) listener();
}

/** Opening a picture adds one step to the history; moving on from it does not. */
export function openPhoto(photo: number) {
  const already = parse(window.location.search).photo !== null;
  const to = href({ photo }, parse(window.location.search));
  if (already) window.history.replaceState(window.history.state, "", to);
  else window.history.pushState({ opened: true }, "", to);
  for (const listener of listeners) listener();
}

/** Closing takes that step back, so Back never has to be pressed twice. */
export function closePhoto() {
  if (window.history.state?.opened) window.history.back();
  else go({ photo: null }, { keep: true, replace: true });
}

export function useRoute(): Route {
  const address = useSyncExternalStore(subscribe, () => window.location.search);
  return useMemo(() => parse(address), [address]);
}
