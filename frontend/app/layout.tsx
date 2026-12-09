import "./globals.css";
export const metadata = { title: "DPE-PB Questões", description: "Plataforma pessoal de preparação para DPE-PB" };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="pt-BR"><body>{children}</body></html>;
}
