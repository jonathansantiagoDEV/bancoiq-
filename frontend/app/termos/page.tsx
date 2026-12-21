import { TextoLegal } from "../components/Lgpd";

export const metadata = {
  title: "Termos de uso — Editalize",
  description: "Termos de uso do Editalize, acessíveis sem cadastro.",
};

export default function TermosPage() {
  return (
    <main className="mx-auto w-full max-w-2xl px-4 py-10 sm:px-6">
      <a href="/" className="inline-flex min-h-[44px] items-center text-sm font-semibold text-violet-700 underline-offset-4 hover:underline">
        ← Voltar ao Editalize
      </a>
      <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900">
        Termos de uso
      </h1>
      <div className="mt-4">
        <TextoLegal tipo="termos" />
      </div>
      <p className="mt-6 text-sm text-slate-600">
        Veja também a{" "}
        <a href="/privacidade" className="font-semibold underline-offset-4 hover:underline">
          Privacidade
        </a>.
      </p>
    </main>
  );
}
