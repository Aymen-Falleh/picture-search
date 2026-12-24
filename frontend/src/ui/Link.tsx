import type { AnchorHTMLAttributes, MouseEvent } from "react";
import { followed } from "../lib/route";

type Props = AnchorHTMLAttributes<HTMLAnchorElement> & { to: string };

export function Link({ to, onClick, ...rest }: Props) {
  function click(event: MouseEvent<HTMLAnchorElement>) {
    onClick?.(event);
    if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    followed(to);
  }
  return <a href={to} onClick={click} {...rest} />;
}
