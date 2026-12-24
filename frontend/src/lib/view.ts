import { useCallback, useState, useSyncExternalStore } from "react";

const still = window.matchMedia("(prefers-reduced-motion: reduce)");
const small = window.matchMedia("(max-width: 40rem)");
const short = window.matchMedia("(max-height: 37.5rem)"); // zoomed in, or a phone on its side
const KEY = "picture-search-view";

function hasGraphics() {
  try {
    const context = document.createElement("canvas").getContext("webgl2");
    context?.getExtension("WEBGL_lose_context")?.loseContext();
    return context !== null;
  } catch {
    return false;
  }
}

function remembered() {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

/** Follows a media query. */
function useMedia(query: MediaQueryList) {
  return useSyncExternalStore(
    (changed) => {
      query.addEventListener("change", changed);
      return () => query.removeEventListener("change", changed);
    },
    () => query.matches,
  );
}

/** The 3D space or the flat grid. Grid first with reduced motion, on phones, or without WebGL. */
export function useSpace() {
  const reduced = useMedia(still);
  const low = useMedia(short); // no room for matches between title and search field
  const [graphics, setAble] = useState(hasGraphics);
  const able = graphics && !low;
  const [choice, setChoice] = useState(remembered);
  const deep = able && (choice ? choice === "space" : !reduced && !small.matches);
  const choose = useCallback((view: "space" | "grid") => {
    setChoice(view);
    try {
      localStorage.setItem(KEY, view);
    } catch {
      // Private windows may refuse; the choice then lasts until the page closes.
    }
  }, []);
  const giveUp = useCallback(() => setAble(false), []);
  return { deep, able, reduced, choose, giveUp };
}
