import { StrictMode, Suspense, lazy } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/unbounded/latin-700.css";
import "@fontsource/noto-sans-tamil/tamil-700.css";
import "./index.css";
import App from "./App";

const isDesignRoute =
  import.meta.env.DEV &&
  typeof window !== "undefined" &&
  window.location.pathname === "/design";

const DesignShowcase = isDesignRoute
  ? lazy(() =>
      import("./components/DesignShowcase").then((m) => ({
        default: m.DesignShowcase,
      })),
    )
  : null;

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {DesignShowcase ? (
      <Suspense fallback={null}>
        <DesignShowcase />
      </Suspense>
    ) : (
      <App />
    )}
  </StrictMode>,
);
