/** Where on screen the picture being opened came from, so that it can continue from there. */
let origin: DOMRect | null = null;

export const setOrigin = (rect: DOMRect) => {
  origin = rect;
};

export function takeOrigin() {
  const rect = origin;
  origin = null;
  return rect;
}
