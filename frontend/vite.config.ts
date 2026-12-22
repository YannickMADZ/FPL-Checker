import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En développement, /api est redirigé vers l'API FastAPI (port 8000).
// En production, nginx fait la même chose (voir nginx.conf).
// Sur Render (RENDER=true pendant le build), le frontend et l'API sont deux services distincts :
// sans VITE_API_URL, le site appellerait « /api » et le contrôle en direct serait impossible.
// Le build échoue alors volontairement : Render garde la version précédente en ligne.
if (process.env.RENDER && !process.env.VITE_API_URL?.trim()) {
  throw new Error("VITE_API_URL manquante : renseigner l'adresse publique de l'API (ex. https://fpl-api-xxxx.onrender.com)");
}
if (process.env.VITE_API_URL && !/^https?:\/\//.test(process.env.VITE_API_URL.trim())) {
  throw new Error(`VITE_API_URL invalide (« ${process.env.VITE_API_URL} ») : elle doit commencer par https://`);
}

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.VITE_API_TARGET ?? "http://localhost:8000",
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, ""),
      },
    },
  },
});
