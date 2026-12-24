// The whole journey on a running app that holds the test pictures and at least three names.
// Usage: node e2e/journey.mjs [address]     CHROME=/path/to/chrome to use another browser
import { chromium } from "playwright-core";

const base = process.argv[2] ?? "http://127.0.0.1:8000/";
const browser = await chromium.launch({
  executablePath: process.env.CHROME ?? "/usr/bin/google-chrome",
  args: ["--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=gl-egl"],
});
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
page.setDefaultTimeout(10_000);
const problems = [];
page.on("console", (m) => m.type() === "error" && problems.push(m.text()));
page.on("pageerror", (e) => problems.push(e.message));
const done = [];

/** Any one spot on the stage may be a gap between pictures, so a few are tried. */
async function clickPicture() {
  for (const [x, y] of [[720, 400], [500, 300], [900, 300], [400, 550], [1000, 550]]) {
    await page.mouse.click(x, y);
    await page.waitForTimeout(700);
    if (await page.locator("dialog[open]").count()) {
      await page.keyboard.press("Escape");
      return true;
    }
  }
  return false;
}

const check = (name, ok, detail = "") => done.push(`${ok ? "ok  " : "FAIL"} ${name} ${ok ? "" : detail}`);
const title = () => page.locator("h1").first().innerText();
const focus = () => page.evaluate(() => document.activeElement?.getAttribute("aria-label") ?? document.activeElement?.innerText ?? document.activeElement?.tagName);

try {
  // the flat grid first: everything must work without the 3D space
  await page.goto(base);
  await page.getByRole("button", { name: "Show grid" }).click();
  await page.locator(".rows button").first().waitFor();

  // keyboard only: search, walk the results, open, move on, close
  await page.keyboard.press("/");
  await page.keyboard.type("a cat on a sofa");
  await page.keyboard.press("Enter");
  await page.getByRole("heading", { name: /match/ }).waitFor();
  check("search by keyboard", /pictures match/.test(await title()), await title());
  await page.locator(".rows button").first().focus();
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowDown");
  const picture = await page.evaluate(() => [...document.querySelectorAll(".rows button")].indexOf(document.activeElement));
  check("arrow keys walk the pictures", picture > 1, picture);
  await page.keyboard.press("Enter");
  await page.locator("dialog[open] h2").first().waitFor();
  const first = page.url();
  await page.keyboard.press("ArrowRight");
  await page.waitForTimeout(400);
  check("arrow key opens the next picture", page.url() !== first, page.url());
  await page.keyboard.press("Escape");
  await page.waitForTimeout(450);
  check("Escape closes the picture", (await page.locator("dialog[open]").count()) === 0);
  check("focus returns to the pictures", await page.evaluate(() => Boolean(document.activeElement?.closest(".rows"))), await focus());
  await page.goBack();
  await page.waitForTimeout(400);
  check("Back leaves the search", (await page.getByRole("textbox").inputValue()) === "", page.url());
  await page.goForward();
  await page.getByRole("heading", { name: /match/ }).waitFor();
  check("the words stay out of the address", !page.url().includes("cat"), page.url());
  await page.reload();
  await page.getByRole("heading", { name: /match/ }).waitFor();
  check("a reload keeps the search", (await page.getByRole("textbox").inputValue()) !== "");

  // names in the sentence, then correcting the reading
  await page.getByRole("textbox").fill("Reid Wiseman and Victor Glover in blue suits");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(1200);
  const pressed = page.locator(".gel[aria-pressed=true]");
  check("names switch on their gels", (await pressed.count()) === 2, await pressed.count());
  check("the rest stays as words", (await page.getByRole("textbox").inputValue()) === "in blue suits", await page.getByRole("textbox").inputValue());
  await page.locator(".gel", { hasText: "Reid" }).click();
  await page.waitForTimeout(500);
  check("a gel can be switched off", (await pressed.count()) === 1);
  await page.getByLabel("Show pictures with").selectOption("only");
  await page.waitForTimeout(500);
  check("only them", page.url().includes("mode=only"), page.url());
  const chosen = await page.locator('[data-gel][aria-pressed="true"]').count();
  await page.getByRole("textbox").fill("in space");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(700);
  const kept = await page.locator('[data-gel][aria-pressed="true"]').count();
  check("new words keep the chosen names", chosen > 0 && chosen === kept, `${chosen} then ${kept}`);

  // search by a picture, then nothing found
  const cat = await page.evaluate(async () => {
    const list = await (await fetch("/api/photos")).json();
    const found = await (await fetch("/api/search", { method: "POST", headers: { "Content-Type": "application/json" }, body: '{"text":"a cat"}' })).json();
    const id = found.results[0].id;
    const bytes = new Uint8Array(await (await fetch(`/api/photos/${id}/image`)).arrayBuffer());
    return { id, bytes: [...bytes], count: list.length };
  });
  await Promise.all([
    page.waitForResponse("**/api/search/image", { timeout: 15000 }),
    page.locator("input[type=file]").setInputFiles({ name: "example.webp", mimeType: "image/webp", buffer: Buffer.from(cat.bytes) }),
  ]);
  await page.waitForTimeout(300);
  check("search by picture finds that picture first", (await page.locator(".rows img").first().getAttribute("src")) === `/api/photos/${cat.id}/image`, await title());
  await page.goBack();
  await page.waitForTimeout(700);
  check("Back from a picture search shows the words again", (await page.getByRole("textbox").inputValue()) === "in space" && (await page.locator("form img[src^=blob]").count()) === 0);
  await page.goForward();
  await page.waitForTimeout(900);
  await page.locator("input[type=file]").setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hello") });
  await page.waitForTimeout(300);
  check("a file that is no picture is refused", (await page.getByRole("alert").count()) === 1);
  await page.goto(base + "?q=a+submarine+made+of+cheese");
  await page.getByRole("heading", { name: "No good match" }).waitFor();
  check("nothing found is said plainly", true);

  // name a group, then forget the name again
  await page.goto(base + "?view=people");
  const group = page.locator("li", { has: page.getByLabel(/Who is it\?/) }).first();
  await group.waitFor();
  const before = await page.locator("details").count();
  await group.getByRole("button", { name: /included/ }).last().click();
  await group.getByLabel(/Who is it\?/).fill("Test name");
  await group.getByRole("button", { name: "Save name" }).click();
  await page.locator("summary", { hasText: "Test name" }).waitFor();
  check("a group gets a name", (await page.locator("details").count()) === before + 1);
  await page.locator("summary", { hasText: "Test name" }).click();
  await page.getByRole("button", { name: "Forget Test name…" }).click();
  await page.getByRole("button", { name: "Forget Test name", exact: true }).click();
  await page.waitForTimeout(900);
  check("a name can be forgotten", (await page.locator("details").count()) === before);

  // the 3D space
  await page.goto(base);
  await page.getByRole("button", { name: "Show space" }).click();
  await page.locator("canvas").waitFor();
  await page.waitForTimeout(2500);
  check("a picture on stage can be clicked", await clickPicture());
  await page.waitForTimeout(400);
  const walker = page.getByRole("button", { name: /arrow keys/ });
  await walker.focus();
  const visited = new Set();
  for (const key of ["ArrowRight", "ArrowRight", "ArrowDown", "ArrowLeft"]) {
    visited.add(await page.evaluate(() => document.activeElement.getAttribute("aria-label")));
    await page.keyboard.press(key);
  }
  check("arrow keys walk the stage", visited.size === 4, [...visited].join());
  await page.waitForTimeout(700);
  await page.keyboard.press("Enter");
  await page.waitForTimeout(700);
  check("Enter opens the picture on stage", (await page.locator("dialog[open]").count()) === 1);
  await page.keyboard.press("Escape");
  await page.waitForTimeout(450);
  await page.getByRole("textbox").fill("a cat on a sofa");
  await page.keyboard.press("Enter");
  await page.getByRole("heading", { name: /match/ }).waitFor();
  await page.waitForTimeout(1300);
  const matches = page.getByRole("list", { name: "Matches" }).getByRole("button");
  check("matches on stage are real buttons", (await matches.count()) > 3, await matches.count());
  const inside = await matches.evaluateAll((all) => {
    const title = document.getElementById("result-title").getBoundingClientRect().bottom;
    const dock = document.getElementById("dock").getBoundingClientRect().top;
    return all.every((b) => {
      const r = b.getBoundingClientRect();
      return r.top >= title && r.bottom <= dock + 1 && r.left >= 0 && r.right <= innerWidth + 1;
    });
  });
  check("matches fit between title and search field", inside);
  await matches.nth(1).focus();
  await page.keyboard.press("Enter");
  await page.waitForTimeout(700);
  check("a match on stage opens by keyboard", (await page.locator("dialog[open]").count()) === 1);
  await page.keyboard.press("Escape");
  await page.waitForTimeout(450);
  await page.getByRole("button", { name: "Clear the search" }).click();
  await page.locator("canvas").waitFor();
  await page.waitForTimeout(1500);
  const from = await page.locator("[data-gel]").nth(0).boundingBox();
  const onto = await page.locator("[data-gel]").nth(2).boundingBox();
  await page.mouse.move(from.x + 60, from.y + 20);
  await page.mouse.down();
  await page.mouse.move(from.x + 90, from.y + 14, { steps: 5 });
  await page.mouse.move(onto.x + 70, onto.y + 20, { steps: 10 });
  await page.mouse.up();
  await page.waitForTimeout(900);
  check("dragging one gel onto another asks for both", (await pressed.count()) === 2, page.url());
  await page.locator('[data-gel][aria-pressed="true"]').first().click(); // one name has more pictures
  await page.getByRole("button", { name: /^See all/ }).click();
  check("one search can be seen in the grid", (await page.locator("canvas").count()) === 0);
  await page.getByRole("button", { name: "Clear the search" }).click();
  await page.waitForTimeout(500);
  check("and the stage comes back afterwards", (await page.locator("canvas").count()) === 1);

  // reduced motion and phones start with the grid
  for (const [name, options] of [
    ["reduced motion", { reducedMotion: "reduce" }],
    ["a phone", { viewport: { width: 390, height: 844 } }],
  ]) {
    const other = await browser.newPage(options);
    await other.goto(base);
    await other.locator(".rows button").first().waitFor();
    const wide = await other.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    check(`${name} starts with the grid`, (await other.locator("canvas").count()) === 0 && wide <= 0, wide);
    await other.close();
  }
  check("no console errors", !problems.length, problems.join(" | "));
} catch (error) {
  done.push(`FAIL stopped early: ${error.message.split("\n")[0]}`);
} finally {
  await browser.close();
}
console.log(done.join("\n"));
process.exitCode = done.some((line) => line.startsWith("FAIL")) ? 1 : 0;
