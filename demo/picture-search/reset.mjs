// Puts the demo library back to its start: one person not named yet, no spare names.
const api = `${process.env.DEMO_URL ?? "http://127.0.0.1:8020"}/api`;
const people = await (await fetch(`${api}/subjects`)).json();
for (const s of people.filter((s) => !["Victor Glover", "Reid Wiseman"].includes(s.name)))
  await fetch(`${api}/subjects/${s.id}`, { method: "DELETE" });
const names = (await (await fetch(`${api}/subjects`)).json()).map((s) => s.name);
if (names.length !== 2) throw new Error(`Expected two named people, found: ${names.join(", ")}`);
