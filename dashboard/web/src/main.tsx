import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
// Fonts are served locally, including the extended Latin characters used in Turkish.
import "@fontsource-variable/newsreader/standard.css";
import "@fontsource-variable/newsreader/standard-italic.css";
import "@fontsource-variable/public-sans";
import "@fontsource/geist-mono/latin-400.css";
import "@fontsource/geist-mono/latin-ext-400.css";
import "@fontsource/geist-mono/latin-500.css";
import "@fontsource/geist-mono/latin-ext-500.css";
import "./index.css";
import App from "./App";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
