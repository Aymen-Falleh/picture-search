// Turns the ndemo recording into picture-search.mp4: normal speed again (see session.mjs), captions, opening and end.
// Usage: node compose.mjs [workdir] [--still t,t,...] [--recut]
import { execFileSync as run } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, rmSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { SLOW } from "./session.mjs";

const here = import.meta.dirname, work = path.resolve(process.argv[2]?.startsWith("--") ? ".work" : (process.argv[2] ?? ".work")), FPS = 30;
const ndemo = process.env.HOME + "/tools/ndemo";
process.env.PLAYWRIGHT_BROWSERS_PATH ??= ndemo + "/.browsers";
process.env.PLAYWRIGHT_HOST_PLATFORM_OVERRIDE ??= "ubuntu24.04-x64";
const { chromium } = await import(ndemo + "/node_modules/playwright/index.mjs");

// where each ndemo segment sits in the recording
const file = `${here}/recording.mp4`;
const list = [...readFileSync(`${here}/render.log`, "utf8").matchAll(/^ {2}([a-z][a-z-]*)\.\.\. ([\d.]+)s$/gm)].map((m) => [m[1], +m[2]]);
let from = +run("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", file]) - list.reduce((s, [, d]) => s + d, 0);

// Every segment plays whole and at its real speed; `cut` drops still moments at its start or end (seconds).
const CUT = JSON.parse(readFileSync(here + "/cut.json"));
const outro = 6.5;
let at = 0;
const shots = list.map(([id, d]) => {
  const [head, tail] = CUT[id] ?? [0, 0];
  const len = Math.round((d / SLOW - head - tail) * FPS) / FPS;
  const shot = { id, from: from + head * SLOW, len, at, to: at + len };
  from += d;
  at += len;
  return shot;
});
const T = Object.fromEntries(shots.map((s) => [s.id, s])), end = at, total = end + outro;

const say = [
  ["grid", 0, "You took that photo. *It’s in here somewhere.*"],
  ["space", 0, "Stop scrolling."],
  ["cat-type", 0, "Just say what’s in it."],
  ["cat-found", 0.2, "No tags. No albums. *It looked.*"],
  ["cat-open", 0.6, "And it tells you *why.*"],
  ["people-open", 0.5, "It groups the faces it sees."],
  ["people-name", 0, "You give them a name. *Once.*"],
  ["pair-drag", 0.4, "Drag one person onto another."],
  ["pair-found", 0, "And see *them together.*"],
  ["pair-words", 0, "Remember more? *Add it.*"],
  ["like", 0.4, "No words? *Show it a picture.*"],
  ["print-type", 0, "It reads what’s printed, too."],
  ["none-type", 0, "And if it isn’t there, *it says so.*"],
  ["whole", 0.2, "Your whole library. *On your own laptop.*"],
];
const caps = say.map(([id, after, text]) => ({ at: T[id].at + after, text }));
caps.forEach((c, i) => (c.to = caps[i + 1]?.at ?? end));

const frames = work + "/cut";
if (!existsSync(frames) || process.argv.includes("--recut")) {
  rmSync(frames, { recursive: true, force: true });
  mkdirSync(frames, { recursive: true });
  let n = 0;
  for (const s of shots) {
    const count = Math.round(s.len * FPS);
    run("ffmpeg", ["-v", "error", "-y", "-ss", s.from.toFixed(3), "-i", file, "-vf", `setpts=(PTS-STARTPTS)/${SLOW},fps=${FPS},tpad=stop_mode=clone:stop_duration=2`,
      "-frames:v", String(count), "-q:v", "2", "-start_number", String(n), `${frames}/%05d.jpg`]);
    n += count;
  }
}
const count = Math.round(end * FPS);
const src = (t) => pathToFileURL(`${frames}/${String(Math.min(count - 1, Math.max(0, Math.round(t * FPS)))).padStart(5, "0")}.jpg`).href;

const browser = await chromium.launch({ args: ["--allow-file-access-from-files"] });
const open = async () => {
  const p = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  p.on("pageerror", (e) => console.log("stage:", e.message));
  await p.goto(pathToFileURL(here + "/stage.html").href);
  await p.evaluate((e) => load(e), { end, total, caps });
  return p;
};
const grab = async (p, t, opt = {}) => {
  await p.evaluate(([t, s]) => seek(t, s), [t, src(t)]);
  return p.screenshot({ type: "jpeg", quality: 96, ...opt });
};

console.log(shots.map((s) => `${s.at.toFixed(1)} ${s.id} ${s.len.toFixed(1)}s`).join("\n"), `\nend ${end.toFixed(1)} total ${total.toFixed(1)}`);
const still = process.argv.indexOf("--still");
if (still > 0) {
  const p = await open();
  for (const t of process.argv[still + 1].split(",")) await grab(p, +t, { path: `${work}/still-${t}.jpg` });
} else {
  const N = Math.round(total * FPS), done = work + "/out";
  rmSync(done, { recursive: true, force: true });
  mkdirSync(done, { recursive: true });
  const todo = Array.from({ length: N }, (_, i) => i), pages = await Promise.all([open(), open(), open()]);
  await Promise.all(pages.map(async (p) => {
    for (let i; (i = todo.shift()) !== undefined; ) await grab(p, i / FPS, { path: `${done}/${String(i).padStart(5, "0")}.jpg` });
  }));
  run("ffmpeg", ["-v", "error", "-y", "-framerate", String(FPS), "-i", `${done}/%05d.jpg`, "-c:v", "libx264", "-crf", "22", "-preset", "medium", "-threads", "6",
    "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", here + "/picture-search.mp4"]);
}
await browser.close();
