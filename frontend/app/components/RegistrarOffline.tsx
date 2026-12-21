"use client";
import { useEffect } from "react";

// Registra o service worker (app abre offline após a primeira visita e
// pode ser instalado na tela inicial). Atualização segura: a navegação
// é rede-primeiro no sw.js, então deploy novo aparece online na hora.
// Aba aberta há horas (ex.: PC pausado no cronômetro) também se
// atualiza sozinha: procura versão nova a cada minuto e, quando o
// service worker novo assume, recarrega uma vez — estado local
// (cronômetro pausado, lei, sessão) é restaurado do aparelho/conta.
export default function RegistrarOffline() {
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    const tinhaControlador = !!navigator.serviceWorker.controller;
    let recarregando = false;
    const aoTrocar = () => {
      if (!tinhaControlador || recarregando) return;
      recarregando = true;
      window.location.reload();
    };
    navigator.serviceWorker.addEventListener("controllerchange", aoTrocar);
    let intervalo: number | undefined;
    const registrar = () => {
      navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" })
        .then((reg) => {
          reg.update().catch(() => {});
          intervalo = window.setInterval(() => { reg.update().catch(() => {}); }, 60000);
        }).catch(() => {});
    };
    if (document.readyState === "complete") registrar();
    else window.addEventListener("load", registrar, { once: true });
    return () => {
      navigator.serviceWorker.removeEventListener("controllerchange", aoTrocar);
      window.removeEventListener("load", registrar);
      if (intervalo) window.clearInterval(intervalo);
    };
  }, []);
  return null;
}
