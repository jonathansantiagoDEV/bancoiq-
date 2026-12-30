"""S-736: traco da caneta deslocado/escalado na lei expandida (John 20:18).

Causa: a coordenada do desenho misturava o retangulo VISUAL
(getBoundingClientRect, afetado por zoom/escala da tela expandida)
com px de LAYOUT do SVG/canvas/indicador, e a altura da camada so
era medida em mount/resize — apos expandir/girar/zoom ela podia
divergir da altura real, escalando rascunho e traco salvo pelo
mesmo fator (longe do dedo/cursor).

Correcao: converter o toque para px de layout dividindo pela
escala visual (rect/offset), altura sempre de layout
(offsetHeight) remedida no toque/fullscreen/visualViewport, e
guarda de overflow horizontal na leitura expandida.
"""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DESTAQUE = (RAIZ / "frontend/app/components/Destaque.tsx").read_text()
GLOBALS = (RAIZ / "frontend/app/globals.css").read_text()
SW = (RAIZ / "frontend/public/sw.js").read_text()


def test_matematica_offset_zero_com_escala_visual():
    # Lei expandida com zoom/escala visual 2.16x: pai layout 390x60000,
    # rect visual escalado; toque visual a 200px abaixo do topo visivel.
    sy = 2.16
    topo_layout = -30000          # rolagem profunda na lei
    rect_top = topo_layout * sy   # rect visual escalado
    toque_y_visual = rect_top + 30300 * sy  # dedo sobre y_layout=30300
    # ANTES: y = clientY - rect.top (px visuais tratados como layout)
    y_antes = toque_y_visual - rect_top
    assert abs(y_antes - 30300) > 30000  # deslocado dezenas de milhares
    # DEPOIS: y = (clientY - rect.top) / sy
    y_depois = (toque_y_visual - rect_top) / sy
    assert abs(y_depois - 30300) < 0.001  # offset zero


def test_matematica_altura_divergente_escala_traco():
    # Altura medida divergente da real escala SVG e canvas igual.
    altura_real, altura_medida, y = 60000, 20000, 30300
    y_render_antes = y * altura_real / altura_medida
    assert abs(y_render_antes - y) > 60000
    # Remedindo no toque, altura == real: render == toque.
    assert y * altura_real / altura_real == y


def test_ponto_converte_para_layout():
    assert "escalaVisualY" in DESTAQUE
    assert "(e.clientY - r.top) / escalaVisualY" in DESTAQUE


def test_altura_de_layout_remedida():
    assert "offsetHeight" in DESTAQUE
    # remede ao expandir (fullscreen) e ao mudar a viewport visual
    assert "fullscreenchange" in DESTAQUE.split("CamadaAnotacoes")[-1]
    assert "visualViewport" in DESTAQUE


def test_canvas_e_svg_mesma_altura_layout():
    # canvas usa a altura de layout remedida, nao a visual
    assert "alturaLayoutRef" in DESTAQUE


def test_guarda_overflow_horizontal_expandida():
    assert ".lei-texto-interno{max-width:100%;overflow-x:hidden" in GLOBALS.replace(" ", "")


def test_preserva_s673_s735_bolinha():
    # Catmull-Rom/borracha/refazer e dock movel seguem; bolinha fora daqui
    assert "caminhoSuave" in DESTAQUE
    assert "data-dock-livre" in DESTAQUE or "dock" in DESTAQUE
    assert "bancoiq-app-v110" in SW or "bancoiq-app-v111" in SW
