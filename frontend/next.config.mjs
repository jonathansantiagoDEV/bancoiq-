/** @type {import('next').NextConfig} */
const nextConfig = {
  async headers() {
    return [
      {
        // Página inicial sempre fresca: sem isso o Chrome do celular pode
        // servir HTML antigo apontando para o JS antigo (voz que não lê).
        // Assets com hash continuam cacheáveis normalmente.
        source: "/",
        headers: [{ key: "Cache-Control", value: "no-store, must-revalidate" }],
      },
      {
        // O próprio service worker nunca pode ficar preso em cache HTTP/
        // CDN: sem isso o navegador demora a perceber deploy novo.
        source: "/sw.js",
        headers: [{ key: "Cache-Control", value: "no-cache, no-store, must-revalidate" }],
      },
    ];
  },
};
export default nextConfig;
