// The whole journey on a running app with the test pictures. Used through Playwright.
async (page) => {
  const base = "http://127.0.0.1:8020/";
  const problems = [];
  page.on("console", (m) => m.type() === "error" && problems.push(m.text()));
  page.on("pageerror", (e) => problems.push(e.message));
  const done = [];
  const check = (name, ok, detail = "") => done.push(`${ok ? "ok  " : "FAIL"} ${name} ${ok ? "" : detail}`);
  const title = () => page.locator("h1").first().innerText();
  const focus = () => page.evaluate(() => document.activeElement?.getAttribute("aria-label") ?? document.activeElement?.innerText ?? document.activeElement?.tagName);

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(base);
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
  await page.waitForTimeout(200);
  check("Escape closes the picture", (await page.locator("dialog[open]").count()) === 0);
  check("focus returns to the pictures", await page.evaluate(() => Boolean(document.activeElement?.closest(".rows"))), await focus());
  await page.goBack();
  await page.waitForTimeout(400);
  check("Back leaves the search", !page.url().includes("q="), page.url());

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

  // search by a picture, then nothing found
  const cat = await page.evaluate(async () => {
    const list = await (await fetch("/api/photos")).json();
    const found = await (await fetch("/api/search", { method: "POST", headers: { "Content-Type": "application/json" }, body: '{"text":"a cat"}' })).json();
    const id = found.results[0].id;
    const bytes = new Uint8Array(await (await fetch(`/api/photos/${id}/image`)).arrayBuffer());
    return { id, bytes: [...bytes], count: list.length };
  });
  await page.locator("input[type=file]").setInputFiles({ name: "example.webp", mimeType: "image/webp", buffer: Buffer.from(cat.bytes) });
  await page.waitForTimeout(2500);
  check("search by picture finds that picture first", (await page.locator(".rows img").first().getAttribute("src")) === `/api/photos/${cat.id}/image`, await title());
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
  await page.screenshot({ path: "/tmp/shots/s-edit.png", fullPage: true });
  await page.getByRole("button", { name: "Forget Test name…" }).click();
  await page.getByRole("button", { name: "Forget Test name", exact: true }).click();
  await page.waitForTimeout(900);
  check("a name can be forgotten", (await page.locator("details").count()) === before);

  await page.goto(base + "?view=library");
  await page.waitForTimeout(500);
  await page.screenshot({ path: "/tmp/shots/s-lib.png" });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(base + "?q=a+cat+on+a+sofa");
  await page.waitForTimeout(900);
  await page.screenshot({ path: "/tmp/shots/s-phone.png" });
  check("no console errors", !problems.length, problems.join(" | "));
  return done.join("\n");
}
