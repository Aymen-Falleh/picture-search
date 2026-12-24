// ndemo hook (NDEMO_ROUTES). Nothing is mocked: every picture and result comes from the running app.
//
// Capturing 1920-pixel frames is slower than the app draws them, so the page's clock runs SLOW times
// slower while recording, and compose.mjs plays the recording SLOW times faster. Answers from the
// server are held back by the same factor, so the app does not look faster than it is.
import path from "node:path";

export const SLOW = Number(process.env.DEMO_SLOW ?? 6);
const EXAMPLE = path.resolve(import.meta.dirname, "../../testset", process.env.DEMO_EXAMPLE ?? "images/364eb0f293.jpg");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const pointer = encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="M4 2l15 11.5-6.8.9L8.6 21z" fill="#f9efd9" stroke="#0e082a" stroke-width="1.6" stroke-linejoin="round"/></svg>`,
);

export default async function (context) {
  await context.route(/\/api\/(search|subjects|photos\/\d+(\/similar)?$)/, async (route) => {
    const start = Date.now();
    const response = await route.fetch();
    await wait((Date.now() - start) * (SLOW - 1));
    await route.fulfill({ response });
  });

  // Uploads cannot be fetched by hand, so this one waits for the time it takes without slowing (measured: 0.6 s).
  await context.route("**/api/search/image", async (route) => {
    await wait(600 * (SLOW - 1));
    await route.continue();
  });

  await context.addInitScript(
    ({ svg, SLOW }) => {
      const now = performance.now.bind(performance), date = Date.now, day = date();
      const frame = window.requestAnimationFrame.bind(window), later = window.setTimeout.bind(window), every = window.setInterval.bind(window);
      performance.now = () => now() / SLOW;
      Date.now = () => Math.round(day + (date() - day) / SLOW);
      window.requestAnimationFrame = (f) => frame((t) => f(t / SLOW));
      window.setTimeout = (f, ms = 0, ...a) => later(f, ms * SLOW, ...a);
      window.setInterval = (f, ms = 0, ...a) => every(f, ms * SLOW, ...a);

      // The recording browser reports no mouse, and without one the app offers no dragging.
      const match = window.matchMedia.bind(window);
      window.matchMedia = (q) => match(q === "(pointer: fine)" ? "all" : q);
      localStorage.setItem("picture-search-view", "grid"); // the video starts there

      const css = `#ndemo-cursor{width:34px!important;height:34px!important;border:0!important;border-radius:0!important;box-shadow:none!important;
        background:url("data:image/svg+xml,${svg}") 0 0/contain no-repeat!important;transform:translate(-5px,-3px)!important;filter:drop-shadow(0 3px 4px rgb(0 0 0/.5))}
        #ndemo-cursor.clicking{transform:translate(-5px,-3px) scale(.8)!important}#ndemo-highlight{display:none!important}
        #ndemo-cursor.free{transition:none!important}::-webkit-scrollbar{display:none}`;
      document.addEventListener("DOMContentLoaded", () => {
        document.head.append(Object.assign(document.createElement("style"), { textContent: css }));
      });

      // Two things the playbook has no action for: F8 scrolls through the grid, F9 drags a name onto another.
      window.addEventListener("keydown", (e) => {
        if (e.key === "F9") window.demoDrag().catch((error) => console.error("drag", error.message));
        if (e.key !== "F8") return;
        const start = performance.now(), from = scrollY, far = document.documentElement.scrollHeight - innerHeight - from;
        const step = () => {
          const t = Math.min(1, (performance.now() - start) / 4200);
          scrollTo(0, from + far * (t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2));
          if (t < 1) requestAnimationFrame(step);
        };
        step();
      });
    },
    { svg: pointer, SLOW },
  );

  for (const page of context.pages()) {
    page.on("filechooser", (f) => f.setFiles(EXAMPLE));

    // CSS transitions and animations follow the slow clock too.
    const cdp = await context.newCDPSession(page);
    await cdp.send("Animation.enable");
    const slow = () => cdp.send("Animation.setPlaybackRate", { playbackRate: 1 / SLOW }).catch(() => {});
    await slow();
    page.on("domcontentloaded", slow);

    // The playbook keeps natural durations; pauses and key strokes are stretched here.
    const pause = page.waitForTimeout.bind(page);
    page.waitForTimeout = (ms) => pause(ms * SLOW);
    const locator = Object.getPrototypeOf(page.locator("body"));
    if (!locator.stretched) {
      const type = locator.pressSequentially;
      locator.pressSequentially = function (text, o = {}) {
        return type.call(this, text, { ...o, delay: (o.delay ?? 0) * SLOW, timeout: 0 });
      };
      locator.stretched = true;
    }

    await page.exposeBinding("demoDrag", async () => {
      const gels = page.locator('[aria-label="People and pets"] [data-gel]');
      const center = async (name) => {
        const b = await gels.filter({ hasText: name }).boundingBox();
        return [b.x + b.width / 2, b.y + b.height / 2];
      };
      const [a, b] = [await center(process.env.DEMO_DRAG ?? "Christina"), await center(process.env.DEMO_ONTO ?? "Victor")];
      const show = ([x, y], cls) => page.evaluate(([x, y, cls]) => {
        const c = document.getElementById("ndemo-cursor");
        c.style.left = x + "px"; c.style.top = y + "px"; c.className = cls;
      }, [x, y, cls]);
      await show(a, "visible");
      await page.waitForTimeout(450);
      await page.mouse.move(...a);
      await page.mouse.down();
      await show(a, "visible free clicking");
      await page.waitForTimeout(150);
      const start = Date.now(), long = 1300 * SLOW;
      for (let t = 0; t < 1; ) {
        t = Math.min(1, (Date.now() - start) / long);
        const k = t < 0.5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2, lift = Math.sin(Math.PI * k) * -46;
        const at = [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k + lift];
        await page.mouse.move(...at);
        await show(at, "visible free clicking");
      }
      await page.waitForTimeout(550);
      await page.mouse.up();
      await show(b, "visible free");
      await page.waitForTimeout(250);
      await show(b, "");
    });
  }
}
