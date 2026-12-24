import { useCallback, useState, useSyncExternalStore } from "react";

const still = window.matchMedia("(prefers-reduced-motion: reduce)");
const small = window.matchMedia("(max-width: 40rem)");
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

/** The 3D space or the flat grid. Grid first with reduced motion, on phones, or without WebGL. */
export function useSpace() {
  const reduced = useSyncExternalStore(
    (changed) => {
      still.addEventListener("change", changed);
      return () => still.removeEventListener("change", changed);
    },
    () => still.matches,
  );
  const [able, setAble] = useState(hasGraphics);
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
