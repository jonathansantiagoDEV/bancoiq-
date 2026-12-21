"use client";
import { useEffect } from "react";

// v17.17k — foco completo dos modais (pendência declarada para o 10/10).
// Os diálogos já têm role="dialog"/aria-modal e muitos têm autoFocus e
// Escape próprios, mas nada prendia o Tab: dava para tabular para a tela
// de trás com o modal aberto, e ao fechar o foco caía no body em vez de
// voltar para o botão que abriu. Este guardião global, montado uma vez
// no layout, cuida dos três pontos para TODOS os aria-modal atuais e
// futuros, sem tocar em cada tela:
//  1. ao abrir, se o foco ficou fora do modal, leva o foco para dentro
//     (respeita autoFocus/foco próprio que já tenha acontecido);
//  2. Tab/Shift+Tab circulam só dentro do modal do topo;
//  3. ao fechar, devolve o foco a quem abriu (se ainda existir).
// Popovers sem aria-modal (barra de grifo, cor, nota) ficam de fora de
// propósito: são ferramentas sobre o texto, não modais.

const SELETOR_FOCAVEL =
  'a[href],button:not([disabled]),input:not([disabled]):not([type="hidden"]),select:not([disabled]),textarea:not([disabled]),summary,[contenteditable]:not([contenteditable="false"]),[tabindex]:not([tabindex="-1"])';

function visivel(el: HTMLElement): boolean {
  const r = el.getClientRects();
  if (!r.length) return false;
  const s = getComputedStyle(el);
  if (el.closest('[aria-hidden="true"],[inert]')) return false;
  return s.visibility !== "hidden" && s.display !== "none";
}

function focaveis(modal: HTMLElement): HTMLElement[] {
  return Array.from(modal.querySelectorAll<HTMLElement>(SELETOR_FOCAVEL)).filter(visivel);
}

// Modal do topo: maior z-index (próprio ou de ancestral); empate, o
// último no DOM. Necessário porque há modais sobre modais (ex.: busca
// global e cronômetro sobre a tela, confirmações sobre o simulado).
function modalDoTopo(): HTMLElement | null {
  const modais = Array.from(
    document.querySelectorAll<HTMLElement>('[aria-modal="true"]')
  ).filter(visivel);
  let topo: HTMLElement | null = null;
  let topoZ = -Infinity;
  for (const m of modais) {
    let z = 0;
    let n: HTMLElement | null = m;
    while (n && n !== document.body) {
      const v = parseInt(getComputedStyle(n).zIndex, 10);
      if (!Number.isNaN(v)) z = Math.max(z, v);
      n = n.parentElement;
    }
    if (z >= topoZ) {
      topoZ = z;
      topo = m;
    }
  }
  return topo;
}

export default function FocoModais() {
  useEffect(() => {
    let atual: HTMLElement | null = null;
    let quemAbriu: HTMLElement | null = null;
    let timer: number | undefined;

    const conferir = () => {
      const topo = modalDoTopo();
      if (topo === atual) return;
      const anterior = atual;
      atual = topo;
      window.clearTimeout(timer);
      if (topo) {
        // Modal novo (ou um por cima do anterior): guarda quem tinha o
        // foco fora dele para devolver no fechamento.
        const ativo = document.activeElement as HTMLElement | null;
        if (ativo && ativo !== document.body && !topo.contains(ativo)) {
          quemAbriu = ativo;
        }
        // Espera o autoFocus/foco próprio da tela; só age se o foco
        // continuar fora do modal.
        timer = window.setTimeout(() => {
          if (modalDoTopo() !== topo) return;
          const a = document.activeElement as HTMLElement | null;
          if (a && topo.contains(a)) return;
          const lista = focaveis(topo);
          if (!lista.length && topo.tabIndex < 0) topo.tabIndex = -1;
          (lista[0] ?? topo).focus({ preventScroll: true });
        }, 60);
      } else if (anterior) {
        // Fechou o último modal: foco de volta a quem abriu. Se quem
        // abriu sumiu da tela, não força nada (fica onde está).
        if (quemAbriu && document.contains(quemAbriu) && visivel(quemAbriu)) {
          quemAbriu.focus({ preventScroll: true });
        }
        quemAbriu = null;
      }
    };

    const aoTeclar = (e: KeyboardEvent) => {
      if (e.key !== "Tab") return;
      const topo = modalDoTopo();
      if (!topo) return;
      const lista = focaveis(topo);
      if (!lista.length) {
        e.preventDefault();
        if (topo.tabIndex < 0) topo.tabIndex = -1;
        topo.focus({ preventScroll: true });
        return;
      }
      const ativo = document.activeElement as HTMLElement | null;
      const i = ativo ? lista.indexOf(ativo) : -1;
      if (i === -1) {
        // Foco fora (ou no contêiner): Tab entra pelo começo,
        // Shift+Tab pelo fim — nunca para a tela de trás.
        e.preventDefault();
        (e.shiftKey ? lista[lista.length - 1] : lista[0]).focus();
      } else if (e.shiftKey && i === 0) {
        e.preventDefault();
        lista[lista.length - 1].focus();
      } else if (!e.shiftKey && i === lista.length - 1) {
        e.preventDefault();
        lista[0].focus();
      }
    };

    const obs = new MutationObserver(conferir);
    obs.observe(document.body, { childList: true, subtree: true });
    document.addEventListener("keydown", aoTeclar, true);
    conferir();
    return () => {
      obs.disconnect();
      document.removeEventListener("keydown", aoTeclar, true);
      window.clearTimeout(timer);
    };
  }, []);
  return null;
}
