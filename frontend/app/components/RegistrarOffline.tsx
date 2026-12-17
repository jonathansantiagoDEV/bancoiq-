"use client";
import { useEffect } from "react";

// Registra o service worker (app abre offline após a primeira visita e
// pode ser instalado na tela inicial). Atualização segura: a navegação
// é rede-primeiro no sw.js, então deploy novo aparece online na hora.
export default function RegistrarOffline() {
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    const registrar = () => {
      navigator.serviceWorker.register("/sw.js")
        .then((reg) => reg.update()).catch(() => {});
    };
    if (document.readyState === "complete") registrar();
    else window.addEventListener("load", registrar, { once: true });
  }, []);
  return null;
}
