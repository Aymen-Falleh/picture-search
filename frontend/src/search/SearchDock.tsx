import { useEffect, useRef, useState, type FormEvent } from "react";
import type { Mode, Subject } from "../lib/api";
import { Gel } from "../ui/Gel";
import { Close, PictureIn, Search } from "../ui/icons";

const MODES: { value: Mode; label: string }[] = [
  { value: "together", label: "All of them" },
  { value: "any", label: "Any of them" },
  { value: "only", label: "Only them" },
];

type Props = {
  text: string;
  who: number[];
  mode: Mode;
  subjects: Subject[];
  example: string | null; // address of the example picture's preview
  busy: boolean;
  stage: boolean; // pictures continue behind it
  problem: { text: string; retry: (() => void) | null } | null;
  aimed: number[] | null; // two names being brought together
  onAsk: (text: string) => void;
  onWho: (who: number[], text: string) => void;
  onMode: (mode: Mode) => void;
  onAim: (pair: number[] | null) => void;
  onExample: (file: File) => void;
  onClear: () => void;
};

export function SearchDock(props: Props) {
  const { text, who, mode, subjects, example, busy } = props;
  const [draft, setDraft] = useState(text);
  const field = useRef<HTMLInputElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  useEffect(() => setDraft(text), [text]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const typing = (event.target as HTMLElement).closest("input, textarea, select, dialog");
      if (event.key !== "/" || typing) return;
      event.preventDefault();
      field.current?.select();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (draft.trim() || who.length || example) props.onAsk(draft.trim());
    else field.current?.focus();
  }

  const asked = Boolean(text || who.length || example);
  return (
    <section
      id="dock"
      aria-label="Search"
      className={`fixed! short:static! inset-x-0 bottom-0 z-10 px-4 pt-4 pb-5 sm:px-8 sm:pb-7 ${
        props.stage ? "shade-up pointer-events-none *:pointer-events-auto" : "bg-house"
      }`}
    >
      {props.problem && (
        <p role="alert" className="mb-3 flex w-fit flex-wrap items-center gap-x-4 bg-house text-lg text-alarm">
          {props.problem.text}
          {props.problem.retry && (
            <button type="button" className="link text-tungsten" onClick={props.problem.retry}>
              Try again
            </button>
          )}
        </p>
      )}
      {props.aimed && (
        <p className="absolute bottom-full font-bill text-4xl font-bold">
          {props.aimed.map((id) => subjects.find((s) => s.id === id)?.name).join(" and ")}
        </p>
      )}
      {subjects.length > 0 && (
        <div className="mb-3 flex w-fit max-w-full items-center gap-2 pb-1 max-sm:overflow-x-auto sm:flex-wrap">
          <div role="group" aria-label="People and pets" className="flex gap-2 max-sm:shrink-0 sm:flex-wrap">
            {subjects.map((s) => (
              <Gel
                key={s.id}
                subject={s}
                lit={who.includes(s.id)}
                onAim={(other) => props.onAim(other === null ? null : [s.id, other])}
                onPair={(other) => props.onWho([...new Set([...who, s.id, other])], draft.trim())}
                onToggle={() =>
                  props.onWho(
                    who.includes(s.id) ? who.filter((id) => id !== s.id) : [...who, s.id],
                    draft.trim(),
                  )
                }
              />
            ))}
          </div>
          {who.length > 0 && (
            <label className="ml-2 flex shrink-0 items-center gap-2 text-dim">
              Show pictures with
              <select
                className="field text-tungsten"
                value={mode}
                onChange={(e) => props.onMode(e.target.value as Mode)}
              >
                {MODES.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
      )}
      <form role="search" onSubmit={submit} className="flex flex-wrap items-end gap-x-3 gap-y-3">
        {example && (
          <img src={example} alt="Your example picture" className="size-14 object-cover" />
        )}
        <input
          ref={field}
          type="text"
          enterKeyHint="search"
          autoComplete="off"
          maxLength={300}
          aria-label="Describe a picture or name someone"
          placeholder={example ? "Add words, or leave empty" : "Describe it, or name someone"}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          className="min-w-0 basis-full border-b-2 border-tungsten bg-transparent pb-1 font-bill text-[2.1rem] leading-tight font-bold outline-none focus:shadow-[0_3px_0_var(--color-tungsten)] sm:flex-1 sm:basis-0 sm:text-[3.4rem]"
        />
        <button type="submit" className="btn btn-lit sm:min-h-14 sm:px-6" disabled={busy}>
          {busy ? "Looking" : "Find"} <Search />
        </button>
        <button
          type="button"
          className="btn sm:min-h-14"
          onClick={() => picker.current?.click()}
        >
          <PictureIn /> <span className="max-sm:hidden">Search by picture</span><span className="sm:hidden">By picture</span>
        </button>
        {asked && (
          <button
            type="button"
            className="btn max-sm:ml-auto max-sm:px-2.5 sm:min-h-14"
            aria-label="Clear the search"
            onClick={props.onClear}
          >
            <Close /> <span className="max-sm:hidden">Clear</span>
          </button>
        )}
        <input
          ref={picker}
          type="file"
          accept="image/*,.heic,.heif"
          hidden
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) props.onExample(file);
            e.target.value = "";
          }}
        />
      </form>
    </section>
  );
}
