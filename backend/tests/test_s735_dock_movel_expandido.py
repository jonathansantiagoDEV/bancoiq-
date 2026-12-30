"""S-735 (John 30/12 20:08): dock marcacoes/anotar MOVEL igual a
bolinha do cronometro e dentro do espaco da lei expandida.

A S-734 prendeu o dock na linha Art./lista no mobile
(.lei-dock-linha estatico + pointerdown ignorado <640px). John
corrigiu: movel/arrastavel, posicao persiste, toque curto abre,
arrastar nao dispara clique, visivel na leitura expandida, sem
duplicar na linha. Bolinha e ferramentas S-673 intocados.
"""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DEST = (RAIZ / "frontend/app/components/Destaque.tsx").read_text()
LEI = (RAIZ / "frontend/app/components/LeiSeca.tsx").read_text()
CSS = (RAIZ / "frontend/app/globals.css").read_text()
SW = (RAIZ / "frontend/public/sw.js").read_text()


def test_dock_nao_esta_preso_na_linha_mobile():
    assert "lei-dock-linha" not in DEST
    assert "lei-dock-linha" not in CSS
    assert "linhaMobile" not in DEST
    assert "linhaMobile" not in LEI


def test_dock_arrastavel_com_persistencia_e_toque():
    # arrasto com limiar: toque curto abre, arrastar nao dispara
    assert "data-dock-livre" in DEST
    assert "Math.hypot(e.clientX - a.x, e.clientY - a.y) < 6" in DEST
    assert "setPointerCapture" in DEST
    assert "dockSuprimirClique" in DEST
    assert "acaoDock(a.acao)" in DEST
    # posicao persiste no aparelho e volta ao recarregar
    assert 'localStorage.setItem("editalize_dock_anotacoes_pos"' in DEST
    assert 'localStorage.getItem("editalize_dock_anotacoes_pos")' in DEST
    # dock flutuante fixo, nao estatico na linha
    assert "fixed z-40 flex touch-none" in DEST


def test_dock_dentro_da_lei_expandida():
    # fullscreen: portal p/ dentro do elemento em tela inteira;
    # fallback expandido: lei-leitura fixed z-35 e dock z-40 acima,
    # menu inferior some no expandido
    assert "createPortal(conteudo, elementoTelaInteira)" in DEST
    assert "fullscreenchange" in DEST
    assert 'html[data-lei-tela-inteira="1"] .menu-inferior{display:none!important}' in CSS
    assert "z-index:35" in CSS
    # posicao reclampada p/ nunca ficar fora da tela/menu ao
    # recarregar, girar ou expandir
    assert "reclamparDock" in DEST
    assert 'addEventListener("resize", reclamparDock)' in DEST


def test_sem_duplicar_e_toque_44_contador_dinamico():
    assert DEST.count("data-dock-lista") >= 1
    assert LEI.count("<PainelDestaques modoIcone") == 1
    assert "h-11 w-11" in DEST  # btnDock 44px
    assert "{grupos.size}" in DEST  # contador dinamico, sem fixo


def test_bolinha_e_ferramentas_intocadas_sw_sobe():
    # barra de ferramentas S-673 continua presente
    assert "data-barra-caneta" in DEST
    assert "data-borracha-na-lei" in DEST
    assert "data-chip-refazer" in DEST
    assert "bancoiq-app-v111" in SW
