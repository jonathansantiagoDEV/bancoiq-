/** @type {import('next').NextConfig} */
const nextConfig = {
  async headers() {
    return [
      {
        // S-052: cabeçalhos de segurança em todas as rotas. O site não usa
        // câmera, microfone, geolocalização nem dispositivos; tela cheia e
        // copiar texto seguem liberados só para a própria origem. CSP fica
        // para pacote próprio (risco de quebrar script/tema inline).
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-Frame-Options", value: "DENY" },
          {
            key: "Permissions-Policy",
            value:
              "camera=(), microphone=(), geolocation=(), payment=(), usb=(), bluetooth=(), serial=(), hid=(), display-capture=(), magnetometer=(), gyroscope=(), accelerometer=(), ambient-light-sensor=(), fullscreen=(self), clipboard-write=(self)",
          },
        ],
      },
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
