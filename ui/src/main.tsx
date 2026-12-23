import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { preferredLanguage } from "./i18n";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App initialLang={preferredLanguage(navigator.languages)} />
  </StrictMode>,
);
