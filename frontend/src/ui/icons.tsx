import type { ReactNode, SVGProps } from "react";

function icon(children: ReactNode) {
  return function Icon(props: SVGProps<SVGSVGElement>) {
    return (
      <svg
        viewBox="0 0 24 24"
        width="1.25em"
        height="1.25em"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="square"
        aria-hidden="true"
        {...props}
      >
        {children}
      </svg>
    );
  };
}

export const Close = icon(<path d="M5 5l14 14M19 5L5 19" />);
export const Previous = icon(<path d="M15 4l-8 8 8 8" />);
export const Next = icon(<path d="M9 4l8 8-8 8" />);
export const PictureIn = icon(<path d="M3 5h18v14H3zM3 16l5-5 4 4 3-3 6 5M16 9h.01" />);
export const Search = icon(<path d="M4 12h15M13 6l6 6-6 6" />);
