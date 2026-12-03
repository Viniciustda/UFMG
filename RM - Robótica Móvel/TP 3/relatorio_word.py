"""Exporta o conteúdo do relatório para Word com a formatação final do TP2."""

from copy import deepcopy
from html import unescape
from pathlib import Path
import re

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from reportlab.graphics.shapes import Drawing
from reportlab.platypus import Image, KeepTogether, Paragraph, Preformatted, Table


BASE = Path(__file__).resolve().parent
REFERENCIA_TP2 = BASE.parent / "TP 2" / "tp2-vinicius-gustavo" / "TP2_Relatorio.docx"


def texto_limpo(texto):
    texto = re.sub(r"<br\s*/?>", "\n", str(texto))
    return unescape(re.sub(r"<[^>]+>", "", texto))


def fonte(run, tamanho=12, negrito=False):
    run.font.name = "Arial"
    run.font.size = Pt(tamanho)
    run.font.bold = negrito
    run.font.color.rgb = RGBColor(0, 0, 0)
    rfont = run._element.get_or_add_rPr().get_or_add_rFonts()
    for atributo in ("ascii", "hAnsi", "cs", "eastAsia"):
        rfont.set(qn(f"w:{atributo}"), "Arial")
    for atributo in ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme"):
        rfont.attrib.pop(qn(f"w:{atributo}"), None)


def estilo(doc, identificador):
    return doc.styles.get_by_id(identificador, WD_STYLE_TYPE.PARAGRAPH)


def paragrafo(doc, texto, papel="corpo"):
    ids = {"corpo": "Normal", "titulo": "Title", "h1": "Heading1",
           "h2": "Heading2", "legenda": "Caption1"}
    p = doc.add_paragraph(style=estilo(doc, ids.get(papel, "Normal")))
    fonte(p.add_run(texto), 14 if papel == "titulo" else 13 if papel == "h1"
          else 10.5 if papel in ("legenda", "referencia") else 12,
          papel in ("titulo", "h1", "h2"))
    pf = p.paragraph_format
    pf.line_spacing = 1.0 if papel == "referencia" else 1.10
    pf.space_after = Pt(4 if papel == "referencia" else 8)
    pf.widow_control = True
    pf.keep_with_next = papel in ("titulo", "h1", "h2")
    if texto == "Evolução incremental no Estático A":
        pf.page_break_before = True
    if papel in ("titulo", "legenda", "instituicao", "fluxo"):
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif papel == "corpo":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf.first_line_indent = Cm(1.25)
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        if papel == "referencia" and not texto.startswith("["):
            pf.first_line_indent = Cm(1.25)
    if papel in ("h1", "h2"):
        pf.space_before = Pt(11)
    if papel == "comando":
        pf.space_after = Pt(2)
    return p


# Equações OMML nativas: os símbolos, índices e frações continuam editáveis.
def mrun(texto):
    r = OxmlElement("m:r")
    t = OxmlElement("m:t")
    t.text = texto
    r.append(t)
    return r


def indice(base, sub):
    s = OxmlElement("m:sSub")
    e, subelemento = OxmlElement("m:e"), OxmlElement("m:sub")
    e.append(mrun(base))
    subelemento.append(mrun(sub))
    s.extend((e, subelemento))
    return s


def fracao(numerador, denominador):
    f = OxmlElement("m:f")
    for nome, elementos in (("m:num", numerador), ("m:den", denominador)):
        elemento = OxmlElement(nome)
        elemento.extend(elementos)
        f.append(elemento)
    return f


def equacao(doc, expressao):
    expressoes = {
        "w_direita = (2*v + L*w) / (2*r)": [indice("ω", "direita"), mrun(" = "), fracao([mrun("2v + Lω")], [mrun("2r")])],
        "w_esquerda = (2*v - L*w) / (2*r)": [indice("ω", "esquerda"), mrun(" = "), fracao([mrun("2v − Lω")], [mrun("2r")])],
        "q_M = T_MR * T_RL * q_L": [indice("q", "M"), mrun(" = "), indice("T", "MR"), mrun(" "), indice("T", "RL"), mrun(" "), indice("q", "L")],
        "T_ML = T_MR * T_RL": [indice("T", "ML"), mrun(" = "), indice("T", "MR"), mrun(" "), indice("T", "RL")],
        "j = floor((x - origem_x) / c)": [mrun("j = ⌊"), fracao([mrun("x − "), indice("x", "origem")], [mrun("c")]), mrun("⌋")],
        "i = floor((y - origem_y) / c)": [mrun("i = ⌊"), fracao([mrun("y − "), indice("y", "origem")], [mrun("c")]), mrun("⌋")],
        "logit(p) = log(p / (1 - p))": [mrun("logit(p) = ln("), fracao([mrun("p")], [mrun("1 − p")]), mrun(")")],
        "l_novo = clip(l_anterior + logit(p_evidencia) - logit(p0), -4, 4)": [indice("l", "novo"), mrun(" = clip("), indice("l", "anterior"), mrun(" + logit("), indice("p", "evidência"), mrun(") − logit("), indice("p", "0"), mrun("), −4, 4)")],
        "p_ocupacao = 1 / (1 + exp(-l_novo))": [indice("p", "ocupação"), mrun(" = "), fracao([mrun("1")], [mrun("1 + exp(−"), indice("l", "novo"), mrun(")")])],
    }
    if expressao not in expressoes:
        return False
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    math = OxmlElement("m:oMath")
    math.extend(expressoes[expressao])
    p._p.append(math)
    return True


def tabela(doc, origem):
    linhas = origem._cellvalues
    tabela = doc.add_table(rows=len(linhas), cols=len(linhas[0]))
    tabela.autofit = False
    fator = 16.6 / sum(origem._colWidths)
    larguras = [largura * fator for largura in origem._colWidths]
    cabecalho = texto_limpo(linhas[0][0].text)
    if cabecalho == "Arquivo":
        larguras = [3.7, 12.9]
    elif cabecalho == "Teste":
        larguras = [3.8, 2.2, 2.2, 2.5, 2.7, 3.2]
    for coluna, largura in zip(tabela.columns, larguras):
        coluna.width = Cm(largura)
    for i, linha in enumerate(linhas):
        for j, valor in enumerate(linha):
            cell = tabela.cell(i, j)
            cell.width = Cm(larguras[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            conteudo = valor if isinstance(valor, list) else [valor]
            txt = "\n".join(texto_limpo(v.text if isinstance(v, Paragraph) else v) for v in conteudo)
            fonte(p.add_run(txt), 11, i == 0)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.05
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 or len(linha) <= 3 else WD_ALIGN_PARAGRAPH.CENTER
            tcpr = cell._tc.get_or_add_tcPr()
            margens = OxmlElement("w:tcMar")
            for lado, valor in (("top", 90), ("bottom", 90), ("left", 110), ("right", 110)):
                el = OxmlElement(f"w:{lado}")
                el.set(qn("w:w"), str(valor))
                el.set(qn("w:type"), "dxa")
                margens.append(el)
            tcpr.append(margens)
            fill = OxmlElement("w:shd")
            fill.set(qn("w:fill"), "EEEEEE" if i == 0 else "FFFFFF")
            tcpr.append(fill)
        if i == 0:
            tabela.rows[i]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        tabela.rows[i]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    bordas = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        elemento = OxmlElement(f"w:{lado}")
        for nome, valor in (("val", "single"), ("sz", "4"), ("color", "D9D9D9")):
            elemento.set(qn(f"w:{nome}"), valor)
        bordas.append(elemento)
    tabela._tbl.tblPr.append(bordas)
    # Um parágrafo curto separa a tabela do texto seguinte.
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = Pt(2)


def gerar_word(conteudo, destino):
    """Parte sempre do modelo original do relatório."""
    modelo = BASE / "modelo_relatorio.docx"
    if not modelo.exists():
        modelo = REFERENCIA_TP2
    doc = Document(modelo)
    # As duas seções do TP2 têm a mesma geometria. Retém-se a primeira,
    # que também contém as referências aos rodapés com o campo PAGE.
    secao = deepcopy(doc.sections[0]._sectPr)
    for elemento in list(doc._element.body):
        doc._element.body.remove(elemento)
    doc._element.body.append(secao)
    # Descarta imagens do conteúdo anterior antes de inserir figuras novas.
    for rid, rel in list(doc.part.rels.items()):
        if rel.reltype.endswith("/image"):
            doc.part.drop_rel(rid)
    for id_estilo in ("Normal", "Title", "Heading1", "Heading2", "Caption1"):
        st = estilo(doc, id_estilo)
        st.font.name = "Arial"
        st.font.color.rgb = RGBColor(0, 0, 0)
        rfonts = st.element.get_or_add_rPr().get_or_add_rFonts()
        rfonts.set(qn("w:ascii"), "Arial")
        rfonts.set(qn("w:hAnsi"), "Arial")
        for attr in ("asciiTheme", "hAnsiTheme"):
            rfonts.attrib.pop(qn(f"w:{attr}"), None)
    for sec in doc.sections:
        for footer in (sec.footer, sec.first_page_footer, sec.even_page_footer):
            for t in footer._element.iter(qn("w:t")):
                if t.text and t.text.isdigit():
                    t.text = "1"
    atualizar = OxmlElement("w:updateFields")
    atualizar.set(qn("w:val"), "true")
    doc.settings.element.append(atualizar)
    doc.core_properties.title = "Trabalho Prático 3 Exploração e Mapeamento"
    doc.core_properties.subject = "DCC042 Robótica Móvel"
    doc.core_properties.author = "Vinicius Trindade Dias Abel; Gustavo Ferreira Dias"

    paragrafo(doc, "Universidade Federal de Minas Gerais\nInstituto de Ciências Exatas\nDepartamento de Ciência da Computação", "instituicao")
    paragrafo(doc, "Trabalho Prático 3", "titulo")
    paragrafo(doc, "Exploração e Mapeamento", "instituicao")
    paragrafo(doc, "Robótica Móvel\nProfessor Douglas G. Macharet", "identificacao")
    paragrafo(doc, "Vinicius Trindade Dias Abel - 2020007112\nGustavo Ferreira Dias - 2017068270", "identificacao")

    titulos = {
        "1. Introdução": ("1 Introdução", "h1"),
        "2. Execução": ("Como executar", "h2"),
        "2.1. Três resoluções iniciais no cenário estático": ("Comparação inicial das resoluções", "h2"),
        "2.2. Dois experimentos por cenário": ("Execução dos experimentos por cenário", "h2"),
        "3. Navegação e controle": ("2 Implementação", "h1"),
        "3.1. Cinemática diferencial": ("Cinemática diferencial", "h2"),
        "4. Implementação": None,
        "4.1. Organização e dados": ("Organização e estruturas de dados", "h2"),
        "4.2. Referenciais e leitura do laser": ("Referenciais e leitura do laser", "h2"),
        "4.3. Discretização e células atravessadas": ("Discretização e células atravessadas", "h2"),
        "4.4. Atualização probabilística em log-odds": ("Atualização probabilística em log odds", "h2"),
        "5. Protocolo dos experimentos": ("3 Testes e resultados", "h1"),
        "5.1. Registros preservados": ("Registros preservados", "h2"),
        "5.2. Como comparar os resultados": ("Comparação dos resultados", "h2"),
        "5.3. Métricas e suas limitações": ("Métricas e limitações", "h2"),
        "6. Resultados e análise": ("Resultados e análise", "h2"),
        "6.1. Comparação das resoluções e escolha": ("Escolha da resolução", "h2"),
        "6.2. Cenário estático": ("Cenário estático", "h2"),
        "6.3. Cenário dinâmico": ("Cenário dinâmico", "h2"),
        "6.4. Eficiência e eficácia": ("Eficiência e eficácia", "h2"),
        "6.5. Pendências detectadas": ("Resultados pendentes", "h2"),
        "7. Conclusão": ("4 Discussão e conclusão", "h1"),
        "7.1. Dificuldades técnicas e limitações": ("Dificuldades técnicas e limitações", "h2"),
        "8. Bibliografia": ("5 Referências", "h1"),
    }
    iniciou = False

    def inserir(item):
        nonlocal iniciou
        if isinstance(item, KeepTogether):
            for filho in item._content:
                inserir(filho)
        elif isinstance(item, Paragraph):
            texto = texto_limpo(item.text)
            if texto == "1. Introdução":
                iniciou = True
            if not iniciou:
                return
            if texto in titulos:
                if titulos[texto]:
                    rotulo, papel = titulos[texto]
                    paragrafo(doc, rotulo, papel)
            elif item.style.name in ("H1TP", "H2TP"):
                paragrafo(doc, texto.replace("Resultado: ", "Resultado "), "h2")
            else:
                papel = ("legenda" if item.style.name == "LegendaTP" else
                         "referencia" if item.style.name == "PequenoTP" else "corpo")
                p = paragrafo(doc, texto.replace("Confira o PDF", "Confira o documento"), papel)
                if texto.startswith("Cenário:"):
                    p.paragraph_format.keep_with_next = True
        elif isinstance(item, Preformatted):
            for linha in item.lines:
                if not equacao(doc, linha):
                    paragrafo(doc, linha, "comando")
        elif isinstance(item, Table):
            tabela(doc, item)
        elif isinstance(item, Drawing):
            paragrafo(doc, "Pose e laser → Referenciais → Grade em log odds → Mapa e rota", "fluxo")
        elif isinstance(item, Image):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            largura = min(16.6, item.drawWidth / 28.3464567)
            p.add_run().add_picture(item.filename, width=Cm(largura))

    for item in conteudo:
        inserir(item)
    destino.parent.mkdir(parents=True, exist_ok=True)
    doc.save(destino)
