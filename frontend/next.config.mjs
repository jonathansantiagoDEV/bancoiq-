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
    ];
  },
};
export default nextConfig;
