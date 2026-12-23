/** @type {import('next').NextConfig} */
// S-054: CSP em Report-Only primeiro (mede violacoes sem quebrar nada).
// Origens externas vem das mesmas env que o front usa (API e Supabase);
// sem env, cai no padrao de desenvolvimento ja usado no codigo.
function origemEnv(valor, padrao) {
  try {
    const url = new URL(valor || padrao);
    // S-056: esquema nao-http(s) tem origem opaca ("null" literal no
    // connect-src, visto ao vivo); so origem http/https valida entra.
    if (url.protocol !== "http:" && url.protocol !== "https:") return padrao;
    return url.origin;
  } catch {
    return padrao;
  }
}
const apiOrigem = origemEnv(process.env.NEXT_PUBLIC_API_URL, "http://localhost:8000");
const supabaseOrigem = process.env.NEXT_PUBLIC_SUPABASE_URL
  ? origemEnv(process.env.NEXT_PUBLIC_SUPABASE_URL, "")
  : "";
const connectSrc = ["'self'", apiOrigem, supabaseOrigem].filter(Boolean).join(" ");
// script/style 'unsafe-inline': o Next injeta scripts inline (flight) e o
// layout tem o script inline do tema; tirar isso exige nonce/hash em
// pacote proprio. Report-Only agora mede o resto sem risco.
const cspReportOnly = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' blob: data: https:",
  "font-src 'self' data:",
  "media-src 'self' blob: data:",
  `connect-src ${connectSrc}`,
  "frame-src blob:",
  "worker-src 'self' blob:",
  "manifest-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");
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
          { key: "Content-Security-Policy-Report-Only", value: cspReportOnly },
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
