"""S-734 (John 30/12 19:55): reorganizar leitura de lei mobile, spec 1-9.
Estatico: layout mobile sem tocar bolinha/itens de marcacao/desktop."""
import pathlib, re
RAIZ = pathlib.Path(__file__).resolve().parents[2]
lei = (RAIZ/"frontend/app/components/LeiSeca.tsx").read_text()
des = (RAIZ/"frontend/app/components/Destaque.tsx").read_text()
page = (RAIZ/"frontend/app/page.tsx").read_text()
css = (RAIZ/"frontend/app/globals.css").read_text()
sw = (RAIZ/"frontend/public/sw.js").read_text()

def test_acoes_uma_linha_44():
    assert "lei-acoes-mobile" in lei and "h-11" in lei
    assert lei.count("lei-acao-44") >= 2  # PDF + template dos 3 gerar = 4 renderizados
def test_voltar_livro_linha():
    assert "lei-voltar-linha" in lei
def test_sem_mostrando_so_painel_3col():
    assert "hidden flex-wrap" in lei  # Mostrando so: fora do mobile, desktop igual
    assert "painelArtigosAberto" in lei and "grid-cols-3" in lei
    assert "filtro.found.length" in lei  # contador dinamico
def test_linha_art_lista_marcacoes():
    assert "lei-linha-artigos" in lei and "chipsAnotados[0]" in lei
    assert "data-dock-livre" in des  # S-735: dock movel, ferramentas intactas
def test_texto_17_16():
    assert "--lei-fonte" in lei and "--lei-fonte:17px" in css and "line-height:1.6" in css
def test_menu_inferior_ordem():
    assert '["painel","topicos","acervo","resolver"]' in page
def test_cabecalho_mobile_alinhado():
    assert "cabecalho-mobile-app" in page
def test_css_mobile_e_sw():
    assert "lei-acoes-mobile" in css and "@media (max-width:639px)" in css
    assert "bancoiq-app-v109" in sw
