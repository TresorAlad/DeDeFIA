import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import ErrorBoundary from "./components/ErrorBoundary";
import { ThemeProvider } from "./hooks/useTheme";
// Polices auto-hebergees : l'application reste fidele hors ligne et les icones
// n'affichent jamais le nom de leur ligature pendant le chargement.
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "@fontsource/jetbrains-mono/500.css";
import "@fontsource/jetbrains-mono/700.css";
import "./styles/material-symbols.css";
import "./index.css";

const rootEl = document.getElementById("root");
if (!rootEl) {
  window.__dedeShowBootError?.("Conteneur React introuvable.");
} else {
  try {
    ReactDOM.createRoot(rootEl).render(
      <React.StrictMode>
        <ErrorBoundary>
          <ThemeProvider>
            <BrowserRouter>
              <App />
            </BrowserRouter>
          </ThemeProvider>
        </ErrorBoundary>
      </React.StrictMode>
    );
    window.__dedeDismissBoot?.();
  } catch (error) {
    console.error("[DeDeFIA] bootstrap", error);
    window.__dedeShowBootError?.(
      "Impossible de démarrer l'interface. Videz le cache (Ctrl+Shift+R) puis rechargez."
    );
  }
}
