import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "./index.css";

const racine = document.documentElement;
racine.dir = ["ar", "ary"].includes(racine.lang) ? "rtl" : "ltr";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
