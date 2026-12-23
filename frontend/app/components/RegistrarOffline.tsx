"use client";
import { useEffect } from "react";

// Registra o service worker (app abre offline após a primeira visita e
// pode ser instalado na tela inicial). Atualização segura: a navegação
// é rede-primeiro no sw.js, então deploy novo aparece online na hora.
// Aba aberta há horas (ex.: PC pausado no cronômetro) também se
// atualiza sozinha: procura versão nova a cada minuto e, quando o
// service worker novo assume, recarrega uma vez — estado local
// (cronômetro pausado, lei, sessão) é restaurado do aparelho/conta.
// Voltar para a aba (foco/visibilidade) também procura versão nova,
// com trava de 30s: quem reabre o app depois de um deploy não fica
// preso na versão antiga até o próximo minuto do intervalo.
export default function RegistrarOffline() {
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    const tinhaControlador = !!navigator.serviceWorker.controller;
    let recarregando = false;
    /* Não recarrega por cima de trabalho não salvo: simulado em
       prova ou campo de texto focado (mural/flashcard/importação).
       Espera ficar ocioso e recarrega então (F-G10). */
    const ocupado = () => {
      if (document.querySelector(".app-shell.em-prova")) return true;
      const a = document.activeElement as HTMLElement | null;
      return !!a && (a.tagName === "INPUT" || a.tagName === "TEXTAREA"
        || a.tagName === "SELECT" || a.isContentEditable);
    };
    const aoTrocar = () => {
      if (!tinhaControlador || recarregando) return;
      if (ocupado()) { window.setTimeout(aoTrocar, 30000); return; }
      recarregando = true;
      window.location.reload();
    };
    navigator.serviceWorker.addEventListener("controllerchange", aoTrocar);
    let intervalo: number | undefined;
    let ultimaChecagem = 0;
    let registro: ServiceWorkerRegistration | undefined;
    const checarVersao = () => {
      const agora = Date.now();
      if (!registro || agora - ultimaChecagem < 30000) return;
      ultimaChecagem = agora;
      registro.update().catch(() => {});
    };
    const aoVoltar = () => { if (document.visibilityState === "visible") checarVersao(); };
    const registrar = () => {
      navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" })
        .then((reg) => {
          registro = reg;
          ultimaChecagem = Date.now();
          reg.update().catch(() => {});
          intervalo = window.setInterval(() => { reg.update().catch(() => {}); }, 60000);
          document.addEventListener("visibilitychange", aoVoltar);
          window.addEventListener("focus", checarVersao);
        }).catch(() => {});
    };
    if (document.readyState === "complete") registrar();
    else window.addEventListener("load", registrar, { once: true });
    return () => {
      navigator.serviceWorker.removeEventListener("controllerchange", aoTrocar);
      document.removeEventListener("visibilitychange", aoVoltar);
      window.removeEventListener("focus", checarVersao);
      window.removeEventListener("load", registrar);
      if (intervalo) window.clearInterval(intervalo);
    };
  }, []);
  return null;
}
