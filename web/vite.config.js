import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  server: {
    proxy: Object.fromEntries(["/api", "/acces"].map((path) => [
      path, { target: "https://localhost", changeOrigin: true, secure: false },
    ])),
  },
  preview: { proxy: {} },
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
        icons: [
          { src: "icon.svg", sizes: "any", type: "image/svg+xml" },
          { src: "icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "icon-512.png", sizes: "512x512", type: "image/png" },
          { src: "icon-maskable.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
        ],
      },
      workbox: {
        // Les appels à l'API ne doivent jamais recevoir la page en cache.
        navigateFallbackDenylist: [/^\/api\//, /^\/acces$/],
      },
    }),
  ],
});
