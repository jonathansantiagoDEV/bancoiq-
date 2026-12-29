"use client";
import { useEffect, useRef, useState } from "react";
import type { Slice } from "./Pie";

/**
 * Rosca 3D interativa das Estatísticas (S-272, spec do Jon 2026-12-26,
 * referência visual dele: fatias grossas inclinadas, brilho especular,
 * glow suave, tooltip glassmorphism, total no centro).
 *
 * Three.js puro com lazy-load (import dinâmico: o resto do site não
 * carrega a lib). Arraste gira (orbit/tilt), hover/toque na fatia
 * desliza para fora e eleva com tooltip, sair volta suave à angulação
 * isométrica padrão. Mobile: touch-action pan-y (rolagem vertical da
 * página preservada), pixelRatio limitado, render pausa fora da tela
 * ou com a aba oculta. Se WebGL falhar, chama onFalha e o Pie mostra
 * o fallback SVG — nunca tela vazia.
 */
export default function Rosca3D({ data, total, hover, setHover, fixada, setFixada, fmt, fmtPct, onFalha, onPronto }: {
  data: Slice[];
  total: number;
  hover: number | null;
  setHover: (i: number | null) => void;
  /** Fatia fixada pelo toque (S-273): no celular nao existe hover, entao
      tocar fixa a selecao igual ao hover do mouse, estavel, ate tocar
      fora ou na mesma fatia. */
  fixada: number | null;
  setFixada: (i: number | null) => void;
  fmt: (n: number) => string;
  fmtPct: (v: number) => string;
  onFalha: () => void;
  onPronto?: () => void;
}) {
  const caixaRef = useRef<HTMLDivElement>(null);
  const hoverRef = useRef<number | null>(hover);
  hoverRef.current = hover;
  const setHoverRef = useRef(setHover);
  setHoverRef.current = setHover;
  const fixadaRef = useRef<number | null>(fixada);
  fixadaRef.current = fixada;
  const setFixadaRef = useRef(setFixada);
  setFixadaRef.current = setFixada;
  const [dica, setDica] = useState<{ i: number; x: number; y: number } | null>(null);
  const assinatura = data.map(d => `${d.label}:${d.value}:${d.color}`).join("|");

  useEffect(() => {
    const caixa = caixaRef.current;
    if (!caixa || total <= 0) return;
    let vivo = true;
    let limpar = () => {};
    (async () => {
      let THREE: typeof import("three");
      try {
        // S-359: chunk pendurado (sem internet/sinal fraco) nao pode
        // deixar caixa vazia: 4s e o Pie mostra o fallback SVG.
        THREE = await Promise.race([
          import("three"),
          new Promise<never>((_, rejeitar) =>
            setTimeout(() => rejeitar(new Error("three timeout")), 4000)),
        ]);
      } catch {
        if (vivo) onFalha();
        return;
      }
      if (!vivo) return;
      let renderer: import("three").WebGLRenderer;
      try {
        renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
      } catch {
        if (vivo) onFalha();
        return;
      }
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFSoftShadowMap;
      renderer.domElement.style.display = "block";
      renderer.domElement.style.width = "100%";
      renderer.domElement.style.height = "100%";
      renderer.domElement.style.touchAction = "pan-y"; // scroll vertical livre
      renderer.domElement.style.cursor = "grab";
      renderer.domElement.addEventListener("webglcontextlost", (e) => {
        e.preventDefault(); if (vivo) onFalha();
      });
      caixa.appendChild(renderer.domElement);
      onPronto?.();

      const cena = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 100);
      camera.position.set(0, 2.7, 5.8);
      camera.lookAt(0, -0.15, 0);

      cena.add(new THREE.AmbientLight(0xffffff, 0.85));
      const chave = new THREE.DirectionalLight(0xffffff, 2.4);
      chave.position.set(3.5, 6, 4);
      chave.castShadow = true;
      chave.shadow.mapSize.set(1024, 1024);
      cena.add(chave);
      const preenchimento = new THREE.DirectionalLight(0xbfdbfe, 0.9);
      preenchimento.position.set(-5, 2.5, 3);
      cena.add(preenchimento);
      const brilho = new THREE.PointLight(0x8b5cf6, 12, 30);
      brilho.position.set(0, 1.5, 5);
      cena.add(brilho);

      // sombra suave no "chão" sob a rosca
      const chao = new THREE.Mesh(
        new THREE.PlaneGeometry(9, 9),
        new THREE.ShadowMaterial({ opacity: 0.28 }),
      );
      chao.rotation.x = -Math.PI / 2;
      chao.position.y = -1.55;
      chao.receiveShadow = true;
      cena.add(chao);

      const grupo = new THREE.Group();
      cena.add(grupo);
      const ISO_X = -1.02, ISO_Y = 0; // angulação isométrica padrão
      let alvoX = ISO_X, alvoY = ISO_Y;
      grupo.rotation.set(ISO_X, ISO_Y, 0);

      type FatiaMesh = {
        mesh: import("three").Mesh;
        mat: import("three").MeshPhysicalMaterial;
        indice: number; // índice em data (legenda)
        dirX: number; dirY: number;
        fora: number; // 0..1 animado
      };
      const fatias: FatiaMesh[] = [];
      const R = 2.05, RI = 1.18, PROF = 0.62;
      let acc = 0;
      data.forEach((d, indice) => {
        if (d.value <= 0) return;
        const frac = d.value / total;
        const a0 = Math.PI / 2 - (acc / total) * Math.PI * 2;
        acc += d.value;
        const a1 = Math.PI / 2 - (acc / total) * Math.PI * 2;
        const folga = frac * Math.PI * 2 > 0.06 ? 0.016 : 0;
        const ini = a1 + folga, fim = a0 - folga; // ini < fim
        const forma = new THREE.Shape();
        forma.absarc(0, 0, R, ini, fim, false);
        forma.absarc(0, 0, RI, fim, ini, true);
        forma.closePath();
        const geo = new THREE.ExtrudeGeometry(forma, {
          depth: PROF, bevelEnabled: true, bevelThickness: 0.07,
          bevelSize: 0.055, bevelSegments: 3, curveSegments: 72,
        });
        geo.translate(0, 0, -PROF / 2);
        const cor = new THREE.Color(d.color);
        const mat = new THREE.MeshPhysicalMaterial({
          color: cor, roughness: 0.24, metalness: 0.05,
          clearcoat: 0.85, clearcoatRoughness: 0.22,
          emissive: cor, emissiveIntensity: 0.16,
        });
        const mesh = new THREE.Mesh(geo, mat);
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        grupo.add(mesh);
        const meio = (a0 + a1) / 2;
        fatias.push({ mesh, mat, indice, dirX: Math.cos(meio), dirY: Math.sin(meio), fora: 0 });
      });

      const ray = new THREE.Raycaster();
      const ponteiro = new THREE.Vector2();
      let arrastando = false, ultimoX = 0, ultimoY = 0, moveu = 0;
      let idPonteiro = -1, ultimoToque = 0, dicaEscondidaNoArraste = false;

      const posicao = (e: PointerEvent) => {
        const r = renderer.domElement.getBoundingClientRect();
        return { x: e.clientX - r.left, y: e.clientY - r.top, w: r.width, h: r.height };
      };
      const fatiaSob = (e: PointerEvent): FatiaMesh | null => {
        const p = posicao(e);
        ponteiro.set((p.x / p.w) * 2 - 1, -(p.y / p.h) * 2 + 1);
        ray.setFromCamera(ponteiro, camera);
        const hits = ray.intersectObjects(fatias.map(f => f.mesh), false);
        if (!hits.length) return null;
        return fatias.find(f => f.mesh === hits[0].object) ?? null;
      };

      const fecharSelecao = () => {
        setFixadaRef.current(null);
        setHoverRef.current(null);
        setDica(null);
        alvoX = ISO_X; alvoY = ISO_Y; // volta suave ao isométrico
      };
      const aoMover = (e: PointerEvent) => {
        if (arrastando) {
          if (e.pointerId !== idPonteiro) return;
          const dx = e.clientX - ultimoX, dy = e.clientY - ultimoY;
          ultimoX = e.clientX; ultimoY = e.clientY;
          moveu += Math.abs(dx) + Math.abs(dy);
          if (moveu > 7 && !dicaEscondidaNoArraste) {
            dicaEscondidaNoArraste = true;
            setDica(null); // girando: tooltip nao persegue o dedo
          }
          alvoY += dx * 0.011;
          alvoX = Math.max(-1.45, Math.min(-0.25, alvoX + dy * 0.008));
          return;
        }
        if (e.pointerType !== "mouse") return;
        // S-273: selecao fixada pelo toque manda; mouse sintetico
        // pos-toque nao alterna hover on/off (era o "bugando").
        if (fixadaRef.current !== null) return;
        if (Date.now() - ultimoToque < 800) return;
        const f = fatiaSob(e);
        if (f) {
          const p = posicao(e);
          if (hoverRef.current !== f.indice) setHoverRef.current(f.indice);
          setDica({ i: f.indice, x: p.x, y: p.y });
          renderer.domElement.style.cursor = "pointer";
        } else {
          if (hoverRef.current !== null) setHoverRef.current(null);
          setDica(null);
          renderer.domElement.style.cursor = "grab";
        }
      };
      const aoDescer = (e: PointerEvent) => {
        if (!e.isPrimary) return;
        arrastando = true; moveu = 0; idPonteiro = e.pointerId;
        dicaEscondidaNoArraste = false;
        ultimoX = e.clientX; ultimoY = e.clientY;
        renderer.domElement.setPointerCapture?.(e.pointerId);
        renderer.domElement.style.cursor = "grabbing";
      };
      const aoSubir = (e: PointerEvent) => {
        if (e.pointerId !== idPonteiro) return;
        const eraArraste = moveu > 7;
        arrastando = false; idPonteiro = -1;
        renderer.domElement.style.cursor = "grab";
        if (eraArraste) return; // arrastar gira, nao seleciona nem fecha
        const f = fatiaSob(e);
        if (e.pointerType === "mouse") {
          if (f && fixadaRef.current !== f.indice) {
            const p = posicao(e);
            setFixadaRef.current(null);
            setHoverRef.current(f.indice);
            setDica({ i: f.indice, x: p.x, y: p.y });
          } else if (f) {
            fecharSelecao();
          } else {
            fecharSelecao();
          }
          return;
        }
        // Toque/caneta (S-273): mesmo movimento do hover do mouse,
        // fixado e estavel. Tocar na mesma fatia ou fora fecha.
        ultimoToque = Date.now();
        if (f && fixadaRef.current !== f.indice) {
          const p = posicao(e);
          setFixadaRef.current(f.indice);
          setHoverRef.current(f.indice);
          setDica({ i: f.indice, x: p.x, y: p.y });
        } else {
          fecharSelecao();
        }
      };
      const aoCancelar = (e: PointerEvent) => {
        // S-273: pointercancel (scroll vertical pan-y, gesto do sistema)
        // NUNCA conta como toque: nao seleciona, nao fecha, nao alterna.
        if (e.pointerId !== idPonteiro) return;
        arrastando = false; idPonteiro = -1;
        if (e.pointerType !== "mouse") ultimoToque = Date.now();
        renderer.domElement.style.cursor = "grab";
      };
      const aoSair = (e: PointerEvent) => {
        // S-273: pointerleave do toque disparava logo apos soltar o dedo
        // e apagava a selecao (fatia ia e voltava). So mouse sai de verdade.
        if (e.pointerType !== "mouse") return;
        if (fixadaRef.current !== null) return;
        if (Date.now() - ultimoToque < 800) return;
        arrastando = false;
        alvoX = ISO_X; alvoY = ISO_Y; // volta suave ao isométrico
        setHoverRef.current(null);
        setDica(null);
      };
      const el = renderer.domElement;
      el.addEventListener("pointermove", aoMover);
      el.addEventListener("pointerdown", aoDescer);
      el.addEventListener("pointerup", aoSubir);
      el.addEventListener("pointercancel", aoCancelar);
      el.addEventListener("pointerleave", aoSair);

      const dimensionar = () => {
        const w = caixa.clientWidth || 280, h = caixa.clientHeight || 230;
        renderer.setSize(w, h, false);
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
      };
      dimensionar();
      const ro = new ResizeObserver(dimensionar);
      ro.observe(caixa);

      let naTela = true;
      const io = new IntersectionObserver(en => { naTela = en[0]?.isIntersecting ?? true; });
      io.observe(caixa);

      let raf = 0;
      const animar = () => {
        raf = requestAnimationFrame(animar);
        if (!naTela || document.hidden) return; // pausa fora da tela/aba oculta
        grupo.rotation.x += (alvoX - grupo.rotation.x) * 0.085;
        grupo.rotation.y += (alvoY - grupo.rotation.y) * 0.085;
        for (const f of fatias) {
          const alvo = hoverRef.current === f.indice ? 1 : 0;
          f.fora += (alvo - f.fora) * 0.14;
          f.mesh.position.set(f.dirX * 0.3 * f.fora, f.dirY * 0.3 * f.fora, 0.22 * f.fora);
          f.mat.emissiveIntensity = 0.16 + 0.34 * f.fora;
        }
        renderer.render(cena, camera);
      };
      animar();

      limpar = () => {
        cancelAnimationFrame(raf);
        ro.disconnect(); io.disconnect();
        el.removeEventListener("pointermove", aoMover);
        el.removeEventListener("pointerdown", aoDescer);
        el.removeEventListener("pointerup", aoSubir);
        el.removeEventListener("pointercancel", aoCancelar);
        el.removeEventListener("pointerleave", aoSair);
        fatias.forEach(f => { f.mesh.geometry.dispose(); f.mat.dispose(); });
        chao.geometry.dispose();
        (chao.material as import("three").Material).dispose();
        renderer.dispose();
        renderer.forceContextLoss?.();
        el.remove();
      };
    })();
    return () => { vivo = false; limpar(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [assinatura, total]);

  const fatiaDica = dica ? data[dica.i] : null;
  return (
    <div className="relative w-full" style={{ height: 168, maxWidth: 240, margin: "0 auto" }}>
      <div ref={caixaRef} className="absolute inset-0" role="img"
        aria-label="Gráfico de rosca 3D interativo. Arraste para girar; toque numa fatia para ver o detalhe." />
      {fatiaDica && dica && (
        <div aria-hidden className="pointer-events-none absolute z-10 -translate-x-1/2 rounded-xl border border-white/25 bg-slate-900/55 px-3 py-2 text-center shadow-xl backdrop-blur-md"
          style={{
            left: Math.min(Math.max(dica.x, 74), 256),
            top: Math.max(dica.y - 74, 2),
            minWidth: 132,
          }}>
          <div className="flex items-center justify-center gap-1.5 text-[13px] font-bold text-white">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: fatiaDica.color }} />
            {fatiaDica.label}: {fmtPct(fatiaDica.value)}
          </div>
          <div className="text-[11.5px] font-medium text-slate-200">
            ({fmt(fatiaDica.value)} {fatiaDica.value === 1 ? "questão" : "questões"})
          </div>
        </div>
      )}
    </div>
  );
}
