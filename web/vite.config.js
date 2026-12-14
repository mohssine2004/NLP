import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      injectRegister: "script-defer",
      includeAssets: ["icon.svg"],
      manifest: {
        name: "NLP",
        short_name: "NLP",
        description: "Assistant conversationnel de premiers secours",
        lang: "fr",
        start_url: "/",
        display: "standalone",
        background_color: "#ffffff",
        theme_color: "#12366f",
        // TODO (sprint 3) : ajouter des icônes PNG 192 et 512 px.
        icons: [{ src: "icon.svg", sizes: "any", type: "image/svg+xml" }],
      },
      workbox: {
        // Les appels à l'API ne doivent jamais recevoir la page en cache.
        navigateFallbackDenylist: [/^\/api\//],
      },
    }),
  ],
});
