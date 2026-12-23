import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <main className="p-8">
      <h1>Picture search</h1>
      <p>The search screen arrives in a later milestone.</p>
    </main>
  </StrictMode>,
);
