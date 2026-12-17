"use client";
export default function Erro({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="grid min-h-dvh place-items-center bg-[#0d0a18] p-6 text-center text-white">
      <div className="max-w-sm">
        <h1 className="text-2xl font-extrabold">Algo saiu do lugar aqui</h1>
        <p className="mt-2 text-sm text-white/70">Seu progresso está guardado. Toque para tentar de novo.</p>
        <button onClick={reset} className="mt-5 rounded-full bg-violet-600 px-6 py-3 font-bold text-white">Tentar de novo</button>
      </div>
    </main>
  );
}
