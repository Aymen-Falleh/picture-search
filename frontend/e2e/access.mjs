// Accessibility scan of every screen: node e2e/access.mjs http://127.0.0.1:8000/
import { readFileSync } from "node:fs";
import { chromium } from "playwright-core";

const base = process.argv[2] ?? "http://127.0.0.1:8000/";
const axe = readFileSync(new URL("../node_modules/axe-core/axe.min.js", import.meta.url), "utf8");
const browser = await chromium.launch({
  executablePath: process.env.CHROME ?? "/usr/bin/google-chrome",
  args: ["--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=gl-egl"],
});
let problems = 0;
const SIZES = { laptop: [1440, 900], phone: [390, 844], "zoomed to 200%": [720, 450] };
const VIEWS = {
  home: "",
  results: "?q=a+cat+on+a+sofa",
  "no match": "?q=a+submarine+made+of+cheese",
  "two people": "?who=1,2",
  "opened picture": "?q=a+cat+on+a+sofa&photo=FIRST",
  people: "?view=people",
  library: "?view=library",
};
const first = await (await fetch(new URL("api/search", base), {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify({ text: "a cat on a sofa" }),
})).json();

for (const [size, [width, height]] of Object.entries(SIZES)) {
  const page = await browser.newPage({ viewport: { width, height } });
  for (const [view, query] of Object.entries(VIEWS)) {
    await page.goto(base + query.replace("FIRST", first.results[0].id));
    await page.waitForTimeout(size === "phone" ? 1200 : 2200);
    await page.evaluate(axe);
    const { violations, incomplete } = await page.evaluate(() =>
      window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"] }),
    );
    const small = await page.evaluate(() =>
      [...document.querySelectorAll("button, a, select, input")]
        .map((e) => ({ e, b: e.getBoundingClientRect() }))
        .filter(({ e, b }) => b.width > 1 && (b.width < 24 || b.height < 24) && !e.disabled)
        .map(({ e, b }) => `${e.textContent.trim().slice(0, 20)} ${Math.round(b.width)}×${Math.round(b.height)}`),
    );
    const wide = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    problems += violations.length + small.length + wide;
    const list = violations.map((v) => `${v.id} ×${v.nodes.length}: ${v.nodes[0].target} ${v.nodes[0].failureSummary.split("\n")[1]}`);
    console.log(size, "|", view, "|", violations.length ? list.join("\n    ") : "ok", small.length ? `| small targets: ${small}` : "", wide ? "| scrolls sideways" : "", process.env.ALL ? incomplete.map((i) => `${i.id} ×${i.nodes.length}`).join() : "");
  }
  await page.close();
}
await browser.close();
process.exitCode = problems ? 1 : 0;
