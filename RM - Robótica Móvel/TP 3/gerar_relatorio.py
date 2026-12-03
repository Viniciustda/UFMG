#!/usr/bin/env python3
"""Gera o relatório do TP3 com os resultados existentes.

Edite analise_resultados.json depois dos experimentos e execute este arquivo.
O Word segue o formato do TP2. O gerador não se conecta ao CoppeliaSim.
"""

import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)


BASE = Path(__file__).resolve().parent
EXPERIMENTOS = (
    ("resolucao_001", "Resolução 0,01 m", "Estático"),
    ("resolucao_010", "Resolução 0,10 m", "Estático"),
    ("resolucao_050", "Resolução 0,50 m", "Estático"),
    ("estatico_a", "Estático A", "Estático"),
    ("estatico_b", "Estático B", "Estático"),
    ("dinamico_a", "Dinâmico A", "Dinâmico"),
    ("dinamico_b", "Dinâmico B", "Dinâmico"),
)
AZUL = colors.black
CLARO = colors.HexColor("#EEEEEE")
CINZA = colors.black
LARGURA = 17.4 * cm


def ler_json(caminho):
    """Retorna None para arquivo ausente; JSON inválido é um erro explícito."""
    if not caminho.exists():
        return None
    with caminho.open(encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    if not isinstance(dados, dict):
        raise ValueError(f"{caminho.name} deve conter um objeto JSON.")
    return dados


def numero(valor, casas=2):
    try:
        valor = float(valor)
    except (TypeError, ValueError):
        return "pendente"
    if not math.isfinite(valor):
        return "pendente"
    return f"{valor:.{casas}f}".replace(".", ",")


def texto_analise(analise, chave, mensagem):
    valor = analise.get(chave)
    return valor.strip() if isinstance(valor, str) and valor.strip() else mensagem


def listar_pendencias(analise, resumos):
    pendencias = []
    for identificador, titulo, _ in EXPERIMENTOS:
        pasta = BASE / "resultados" / identificador
        faltantes = [nome for nome in (
            "resumo.json", "comparacao.png", "occupancy_grid.png",
            "rota_laser.png", "dados.npz",
        ) if not (pasta / nome).is_file()]
        if faltantes:
            pendencias.append(f"{titulo}: faltam {', '.join(faltantes)}.")
        resumo = resumos.get(identificador, {})
        estado = str(resumo.get("status", "")).lower()
        if any(marca in estado for marca in ("erro", "interromp", "falh")):
            pendencias.append(f"{titulo}: execução registrada como {estado}.")
        if resumo.get("duracao_s", 0) >= 30 and not list(pasta.glob("incremental_*.png")):
            pendencias.append(f"{titulo}: não foi encontrada captura incremental "
                              "apesar da duração de pelo menos 30 s.")

    melhor = analise.get("melhor_celula")
    if not isinstance(melhor, (int, float)) or isinstance(melhor, bool) or melhor <= 0:
        pendencias.append("Escolher a resolução após comparar os três primeiros mapas "
                          "e preencher melhor_celula em analise_resultados.json.")
    else:
        for identificador, titulo, _ in EXPERIMENTOS[3:]:
            valor = resumos.get(identificador, {}).get("celula")
            if valor is not None and not math.isclose(float(valor), melhor, abs_tol=1e-9):
                pendencias.append(f"{titulo}: célula registrada ({valor} m) difere da "
                                  f"escolhida ({melhor} m).")

    for chave, rotulo in (
        ("justificativa_celula", "justificativa da resolução"),
        ("analise_resolucoes", "comparação das três resoluções"),
        ("analise_estatico", "análise do cenário estático"),
        ("analise_dinamico", "análise do cenário dinâmico"),
        ("eficiencia_eficacia", "análise de eficiência e eficácia"),
        ("conclusao", "conclusão dos testes"),
    ):
        if not isinstance(analise.get(chave), str) or not analise[chave].strip():
            pendencias.append(f"Preencher {rotulo} em analise_resultados.json.")

    for cenario in ("estatico", "dinamico"):
        a = resumos.get(f"{cenario}_a", {}).get("pose_inicial")
        b = resumos.get(f"{cenario}_b", {}).get("pose_inicial")
        if isinstance(a, list) and isinstance(b, list) and len(a) >= 2 and len(b) >= 2:
            if math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-3:
                pendencias.append(f"Cenário {cenario}: A e B têm a mesma posição inicial; "
                                  "o enunciado pede posições diferentes.")
    return pendencias


def criar_estilos():
    estilos = getSampleStyleSheet()
    estilos.add(ParagraphStyle(
        "CapaTP", fontName="Helvetica-Bold", fontSize=25, leading=29,
        textColor=AZUL, spaceAfter=14,
    ))
    estilos.add(ParagraphStyle(
        "SubTP", fontName="Helvetica", fontSize=12, leading=17,
        textColor=CINZA, spaceAfter=10,
    ))
    estilos.add(ParagraphStyle(
        "CorpoTP", fontName="Helvetica", fontSize=10, leading=14,
        spaceAfter=8, alignment=TA_LEFT,
    ))
    estilos.add(ParagraphStyle(
        "H1TP", fontName="Helvetica-Bold", fontSize=16, leading=20,
        textColor=AZUL, spaceBefore=10, spaceAfter=10, keepWithNext=True,
    ))
    estilos.add(ParagraphStyle(
        "H2TP", fontName="Helvetica-Bold", fontSize=11, leading=15,
        textColor=AZUL, spaceBefore=7, spaceAfter=6, keepWithNext=True,
    ))
    estilos.add(ParagraphStyle(
        "PequenoTP", fontName="Helvetica", fontSize=8, leading=11,
        textColor=CINZA, spaceAfter=6,
    ))
    estilos.add(ParagraphStyle(
        "CelulaTP", fontName="Helvetica", fontSize=8, leading=11,
    ))
    estilos.add(ParagraphStyle(
        "CodigoTP", fontName="Courier", fontSize=8, leading=11,
        backColor=CLARO, borderPadding=7, spaceAfter=10,
    ))
    estilos.add(ParagraphStyle(
        "LegendaTP", fontName="Helvetica", fontSize=8, leading=11,
        textColor=CINZA, alignment=TA_CENTER, spaceAfter=12,
    ))
    return estilos


def diagrama():
    """Fluxo ilustrativo, desenhado no próprio PDF; não é resultado de teste."""
    largura = LARGURA
    desenho = Drawing(largura, 68)
    blocos = ["Pose + laser", "Referenciais", "Grade log-odds", "Mapa + rota"]
    bloco = (largura - 3 * 15) / 4
    for indice, rotulo in enumerate(blocos):
        x = indice * (bloco + 15)
        desenho.add(Rect(x, 17, bloco, 36, fillColor=CLARO, strokeColor=AZUL,
                         strokeWidth=0.8, rx=4, ry=4))
        desenho.add(String(x + bloco / 2, 31, rotulo, fontName="Helvetica",
                           fontSize=8.5, textAnchor="middle", fillColor=AZUL))
        if indice < 3:
            inicio = x + bloco + 2
            desenho.add(Line(inicio, 35, inicio + 10, 35, strokeColor=AZUL))
            desenho.add(Polygon([inicio + 10, 35, inicio + 6, 38,
                                 inicio + 6, 32], fillColor=AZUL, strokeColor=AZUL))
    return desenho


def gerar(caminho_saida):
    analise = ler_json(BASE / "analise_resultados.json") or {}
    resumos = {}
    for identificador, _, _ in EXPERIMENTOS:
        resumo = ler_json(BASE / "resultados" / identificador / "resumo.json")
        if resumo is not None:
            resumos[identificador] = resumo
    pendencias = listar_pendencias(analise, resumos)
    melhor = analise.get("melhor_celula")
    celula_comando = f"{float(melhor):g}" if isinstance(melhor, (int, float)) and melhor > 0 else "0.1"
    duracoes_testes = {
        identificador: int(round(resumos.get(identificador, {}).get("duracao_solicitada_s", 360)))
        for identificador in ("estatico_a", "estatico_b", "dinamico_a", "dinamico_b")
    }
    estilos = criar_estilos()
    conteudo = []

    def p(texto, estilo="CorpoTP"):
        return Paragraph(escape(str(texto)).replace("\n", "<br/>"), estilos[estilo])

    def par(texto, estilo="CorpoTP"):
        conteudo.append(p(texto, estilo))

    def titulo(texto):
        par(texto, "H1TP")

    def subtitulo(texto):
        par(texto, "H2TP")

    def codigo(texto):
        conteudo.append(Preformatted(texto, estilos["CodigoTP"]))

    def tabela(linhas, larguras):
        dados = [[p(celula, "CelulaTP") for celula in linha] for linha in linhas]
        tab = Table(dados, colWidths=larguras, repeatRows=1, hAlign="LEFT")
        tab.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), CLARO),
            ("TEXTCOLOR", (0, 0), (-1, 0), AZUL),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, 0), 0.7, AZUL),
            ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#D9E0E6")),
        ]))
        conteudo.append(tab)
        conteudo.append(Spacer(1, 8))

    par("Trabalho Prático 3", "SubTP")
    par("Exploração e Mapeamento", "CapaTP")
    par("Universidade Federal de Minas Gerais\nInstituto de Ciências Exatas\n"
        "DCC042 - Robótica Móvel | 2º semestre de 2026\n"
        "Prof. Douglas G. Macharet", "SubTP")
    par("Vinicius Trindade Dias Abel - 2020007112\n"
        "Gustavo Ferreira Dias - 2017068270")
    conteudo.append(Spacer(1, 12))
    if pendencias:
        par("Estado da documentação: faltam resultados experimentais ou trechos "
            "da análise. A seção de resultados identifica cada pendência.",
            "SubTP")
    else:
        par("O documento apresenta as medições dos sete experimentos e a análise "
            "dos mapas correspondentes.", "SubTP")
    titulo("1. Introdução")
    par("O trabalho constrói um mapa global de ocupação enquanto o Kobuki explora "
        "o ambiente. Cada célula armazena a probabilidade de ocupação. O controle "
        "escolhe velocidades a partir do laser. O mapeamento transforma as medições "
        "para o referencial global e acumula evidências em log-odds. A RemoteAPI "
        "fornece a pose do robô, conforme o enunciado. O programa não estima a pose "
        "e não implementa SLAM.")
    par("Os experimentos ocorrem nas cenas estática e dinâmica do enunciado. "
        "Ambas contêm o Kobuki equipado com laser. O modelo diferencial "
        "considera distância entre rodas L = 0,230 m e raio r = 0,035 m. O controle "
        "define velocidade linear nominal de 0,20 m/s e velocidade angular máxima "
        "de 0,8 rad/s.")
    conteudo.append(diagrama())
    par("Figura 1. Fluxo do mapeamento em cada passo da simulação. A navegação "
        "recebe a leitura original do laser em paralelo a esse fluxo.", "LegendaTP")

    conteudo.append(PageBreak())
    titulo("2. Execução")
    par("O programa de exploração requer Python 3, NumPy para os vetores e a grade, "
        "scikit-image para Bresenham, Matplotlib para os gráficos e o cliente "
        "ZeroMQ para a RemoteAPI.")
    codigo("python3 -m venv .venv\nsource .venv/bin/activate\n"
           "python3 -m pip install -r requirements.txt\n"
           "python3 executar.py --help")
    par("A execução requer o CoppeliaSim 4.10 aberto, a cena carregada e o robô "
        "posicionado em uma região livre. Com a simulação parada, executar.py "
        "estabelece a conexão, inicia a "
        "simulação e avança em passos síncronos. Ao terminar, o programa zera as "
        "velocidades das rodas e encerra a simulação. A duração informada "
        "corresponde ao tempo simulado.")
    subtitulo("2.1. Três resoluções iniciais no cenário estático")
    codigo("python3 executar.py --experimento resolucao_001 --duracao 300\n"
           "python3 executar.py --experimento resolucao_010 --duracao 300\n"
           "python3 executar.py --experimento resolucao_050 --duracao 300")
    par("Os três nomes de teste indicam células de 0,01 m, 0,10 m e 0,50 m. "
        "O recarregamento da cena restaurou a posição inicial antes de cada teste. "
        "Os testes mantiveram duração, semente 42, ruído e configuração do laser. "
        "A comparação dos mapas levou à escolha da resolução.")
    subtitulo("2.2. Dois experimentos por cenário")
    if isinstance(melhor, (int, float)) and melhor > 0:
        par(f"Os comandos apresentam a resolução escolhida de {numero(melhor, 2)} m. "
            "A cena estática corresponde aos dois primeiros testes, e a dinâmica "
            "aos dois últimos. As posições iniciais A e B diferem em cada cenário.")
    else:
        par("Os comandos apresentam 0,10 m como exemplo. A resolução deve seguir "
            "a escolha após os três testes iniciais. A cena estática corresponde "
            "aos dois primeiros testes, e a dinâmica aos dois últimos. As posições "
            "iniciais A e B diferem em cada cenário.")
    codigo("\n".join(
        f"python3 executar.py --experimento {identificador} --celula {celula_comando} --duracao {duracoes_testes[identificador]}"
        for identificador in duracoes_testes
    ))
    par("A opção --sem-janela grava os arquivos sem abrir o gráfico ao vivo. "
        "O programa protege pastas existentes. A opção --sobrescrever permite "
        "substituir o resultado de um teste. O README apresenta as instruções "
        "para repetir os experimentos.")

    conteudo.append(PageBreak())
    titulo("3. Navegação e controle")
    par("A estratégia reativa acompanha paredes à direita e desvia de obstáculos "
        "frontais. O controle separa o laser em setores para medir a distância "
        "frontal e lateral. Em espaço livre, o robô avança. Quando encontra um "
        "obstáculo à frente, o controle interrompe o avanço e escolhe o lado mais "
        "livre para girar. Perto de uma parede, a correção angular mantém a "
        "distância lateral. Giros ocasionais alteram a direção em regiões livres, "
        "mas a estratégia não garante cobertura completa.")
    par("O controle recebe as leituras originais do laser. O mapeamento recebe "
        "essas leituras após a adição de ruído artificial. A separação preserva "
        "a reação aos obstáculos e permite observar o efeito do ruído no mapa.")
    par("O setor frontal cobre os ângulos de -25 a 25 graus. Os setores laterais "
        "cobrem de 35 a 85 graus em cada lado. Uma distância frontal inferior a "
        "0,55 m inicia o desvio a 0,8 rad/s. O controle mantém o giro até a frente "
        "superar 0,85 m. Uma distância lateral inferior a 0,27 m aciona o "
        "afastamento. O seguimento da parede direita adota referência de 0,55 m "
        "e ganho proporcional 1,5, com limite de 0,6 rad/s. Em espaço livre, o "
        "controle agenda giros de 0,6 a 1,8 s a cada 18 a 30 s.")
    subtitulo("3.1. Cinemática diferencial")
    par("A partir da velocidade linear v e da velocidade angular w, a cinemática "
        "inversa fornece as velocidades angulares das rodas, em rad/s:")
    codigo("w_direita = (2*v + L*w) / (2*r)\n"
           "w_esquerda = (2*v - L*w) / (2*r)")
    par("O controlador envia as velocidades às juntas kobuki_leftMotor e "
        "kobuki_rightMotor. A estratégia permite identificar a causa de cada "
        "mudança de direção. Corredores, cantos e obstáculos móveis podem reduzir "
        "a exploração de regiões novas.")
    titulo("4. Implementação")
    subtitulo("4.1. Organização e dados")
    tabela([
        ["Arquivo", "Responsabilidade"],
        ["executar.py", "Executar o experimento, coordenar passos, plotar e salvar os arquivos."],
        ["simulador.py", "Consultar pose e matrizes, ler o laser e comandar as rodas pela API ZeroMQ."],
        ["navegacao.py", "Transformar os setores do laser em velocidades linear e angular."],
        ["mapeamento.py", "Manter matriz de log-odds, discretizar os raios e atualizar as células."],
    ], [3.1 * cm, 14.3 * cm])
    par("Uma matriz NumPy armazena os log-odds, e outra marca as células que os "
        "raios observaram. A lista de poses registra a trajetória global. As "
        "leituras transformadas alimentam o gráfico incremental de rota e laser. "
        "O programa grava os valores numéricos para permitir a conferência dos "
        "resultados. O controle recebe todos os raios. A grade processa um em cada "
        "três raios a cada 0,20 s simulados para reduzir o custo. O gráfico ao vivo "
        "atualiza a cada 1 s, e o programa salva capturas a cada 30 s.")

    conteudo.append(PageBreak())
    subtitulo("4.2. Referenciais e leitura do laser")
    par("O mapeamento transforma cada ponto do sensor para o referencial global "
        "antes de atualizar a grade. A RemoteAPI fornece as matrizes com o "
        "deslocamento e a orientação reais do laser. Para um ponto homogêneo q_L:")
    codigo("q_M = T_MR * T_RL * q_L\n"
           "T_ML = T_MR * T_RL")
    par("M representa o mundo, R representa o robô e L representa o sensor. O "
        "mapeamento transforma a origem de cada raio e os pontos XYZ que o laser "
        "retorna. Os sensores das cenas fornecem 684 raios em um campo total de "
        "180 graus, com alcance de 5 m. O programa consulta os pacotes de pontos "
        "e as matrizes dos sensores a cada varredura.")
    par("O programa calcula a distância e o ângulo de cada retorno em relação à "
        "origem do sensor. Um sorteio gaussiano altera a distância, com desvio "
        "padrão de 0,01 m, e o ângulo, com desvio padrão de 0,25 grau. O programa "
        "recompõe o ponto global a partir da origem do raio. Raios sem retorno "
        "mantêm a ausência de obstáculo e não recebem ruído artificial.")
    subtitulo("4.3. Discretização e células atravessadas")
    par("A grade inicial cobre 20 x 20 m e começa em (-10, -10) m. A função piso "
        "transforma a coordenada contínua (x, y) em coluna j e linha i para uma "
        "célula de lado c:")
    codigo("j = floor((x - origem_x) / c)\ni = floor((y - origem_y) / c)")
    par("A matriz segue a ordem [linha, coluna] = [y, x]. A função piso mantém "
        "a discretização correta nas coordenadas negativas, onde o truncamento "
        "em direção a zero escolheria outra célula. A origem permanece em metros. "
        "Quando uma leitura ultrapassa os limites, o programa amplia a grade em "
        "blocos de 1 m e preserva os valores anteriores.")
    par("O algoritmo de Bresenham, por skimage.draw.line, identifica as células entre "
        "a origem e o fim de cada raio. Quando o laser detecta um obstáculo, o "
        "programa marca o percurso anterior como livre e a última célula como "
        "ocupada. Sem detecção, marca todo o percurso observado como livre.")
    subtitulo("4.4. Atualização probabilística em log-odds")
    par("Todas as células começam com probabilidade p0 = 0,5 e log-odds zero. "
        "O modelo inverso atribui p_livre = 0,30 e p_ocupado = 0,70. Cada "
        "atualização soma a evidência à estimativa anterior:")
    codigo("logit(p) = log(p / (1 - p))\n"
           "l_novo = clip(l_anterior + logit(p_evidencia) - logit(p0), -4, 4)\n"
           "p_ocupacao = 1 / (1 + exp(-l_novo))")
    par("Cada célula recebe no máximo uma atualização por varredura. Quando "
        "raios livres e retornos ocupados alcançam a mesma célula, a evidência "
        "ocupada tem prioridade. Essa regra limita a contagem repetida de raios "
        "correlacionados. A saturação em [-4, 4] limita os log-odds e permite "
        "que novas observações livres reduzam a ocupação anterior.")

    conteudo.append(PageBreak())
    titulo("5. Protocolo dos experimentos")
    par("A dupla executou sete testes no CoppeliaSim. Os três primeiros "
        "comparam resoluções na cena estática a partir da mesma posição. As quatro "
        "seguintes avaliam duas posições iniciais em cada cena com a resolução "
        "escolhida. Os quatro testes finais duram 360 s simulados para ampliar a "
        "observação, com o mesmo tempo para as duas posições de cada cenário. "
        "A tabela identifica as condições de cada teste.")
    def condicao(identificador):
        resumo = resumos.get(identificador, {})
        pose = resumo.get("pose_inicial", [0, 0, 0])
        celula = resumo.get("celula", 0.1)
        duracao = resumo.get("duracao_solicitada_s", 0)
        return (f"{numero(celula)} m, início em ({numero(pose[0], 0)}, "
                f"{numero(pose[1], 0)}) m, orientação {numero(pose[2])} rad, "
                f"{numero(duracao, 0)} s.")
    tabela([
        ["Identificador", "Cena", "Célula / condição"],
        *[[identificador, "Estática" if identificador.startswith(("resolucao", "estatico")) else "Dinâmica", condicao(identificador)]
          for identificador, _, _ in EXPERIMENTOS],
    ], [3.5 * cm, 2.1 * cm, 11.8 * cm])
    subtitulo("5.1. Registros preservados")
    par("Cada execução grava o mapa final, a rota com as leituras do laser, "
        "capturas incrementais e dados numéricos. O mapa representa "
        "alta probabilidade de ocupação com tons escuros, baixa probabilidade "
        "com tons claros e regiões desconhecidas com cinza. A comparação coloca "
        "a rota, as leituras do laser e a grade lado a lado. Os arquivos numéricos "
        "e as figuras permitem conferir cada execução. Uma captura da simulação "
        "do teste Dinâmico A mostra o robô na cena.")
    subtitulo("5.2. Como comparar os resultados")
    par("A comparação das resoluções considera continuidade e espessura das "
        "paredes, detalhes, ruído, separação entre obstáculos, número de células "
        "e tempo de atualização da grade. Células menores podem distinguir "
        "detalhes próximos, mas exigem mais memória e processamento. Células "
        "maiores agrupam obstáculos e podem ocultar passagens estreitas.")
    par("Os testes A e B de cada cenário partem de poses iniciais distintas. "
        "A comparação mostra diferenças de rota e área observada, mas não isola "
        "posição e orientação como causas independentes. No cenário dinâmico, os mapas podem "
        "mostrar rastros de obstáculos móveis. A análise relaciona esses "
        "registros à capacidade do robô de alcançar regiões novas e à posição "
        "das células ocupadas em relação às paredes e aos obstáculos.")
    subtitulo("5.3. Métricas e suas limitações")
    par("O resumo registra duração simulada, poses inicial e final, percurso do "
        "robô, área e quantidade de células observadas, fração observada, "
        "tempo de atualização da grade e número de varreduras. A área "
        "observada corresponde à soma das áreas das células que os raios "
        "atravessaram. A fração observada divide esse número pelo tamanho atual "
        "da grade, que pode crescer. Portanto, essa fração não mede a cobertura "
        "física da cena. Os testes não incluem um mapa de referência para medir "
        "erro geométrico absoluto.")

    conteudo.append(PageBreak())
    titulo("6. Resultados e análise")
    if not resumos:
        par("O programa ainda não encontrou os resultados dos experimentos. "
            "A tabela identifica as medições que faltam.")
    else:
        par("O programa soma as distâncias entre posições consecutivas do robô "
            "para calcular o Percurso (m). A Atualização da grade (s) soma os "
            "intervalos que o computador gastou para incorporar as leituras do "
            "laser ao mapa. Esse tempo exclui comunicação com o simulador, "
            "controle do robô e geração de gráficos. O Tempo simulado (s) "
            "indica a duração da execução dentro da cena. A tabela mostra as "
            "medidas, e as páginas seguintes apresentam os gráficos de cada teste.")
    linhas = [["Teste", "Célula\n(m)", "Tempo\nsimulado (s)", "Percurso\n(m)",
               "Área obs.\n(m²)", "Atualização\nda grade (s)"]]
    for identificador, nome, _ in EXPERIMENTOS:
        resumo = resumos.get(identificador, {})
        linhas.append([
            nome, numero(resumo.get("celula"), 2),
            numero(resumo.get("duracao_s"), 1),
            numero(resumo.get("distancia_percorrida_m")),
            numero(resumo.get("area_observada_m2")),
            numero(resumo.get("tempo_mapeamento_s")),
        ])
    tabela(linhas, [3.6 * cm, 2.0 * cm, 2.2 * cm, 2.8 * cm, 3.0 * cm, 3.8 * cm])
    par("O tempo de atualização mede o processamento do mapa no computador, "
        "enquanto o tempo simulado mede a duração do teste na cena.", "PequenoTP")
    subtitulo("6.1. Comparação das resoluções e escolha")
    par(texto_analise(analise, "analise_resolucoes",
        "Pendente: examinar os três mapas e descrever o efeito real do tamanho "
        "de célula sobre detalhe, ruído, continuidade das paredes e custo."))
    par("Resolução escolhida: " + (
        numero(melhor, 3) + " m." if isinstance(melhor, (int, float)) and melhor > 0
        else "pendente. A escolha depende da comparação dos mapas."
    ))
    par(texto_analise(analise, "justificativa_celula",
        "Justificativa pendente: preencher melhor_celula e justificativa_celula "
        "em analise_resultados.json após a comparação."))
    numero_figura = 2
    figura_controlada = BASE / "resultados" / "comparacao_controlada" / "comparacao_controlada.png"
    resumo_controlado = ler_json(BASE / "resultados" / "comparacao_controlada" / "resumo.json")
    if figura_controlada.is_file() and resumo_controlado:
        par("A comparação complementar recalcula as três grades a partir da "
            "mesma trajetória e das mesmas varreduras do teste de 0,10 m. "
            "Assim, a mudança no mapa corresponde ao tamanho da célula.")
        imagem_controlada = Image(str(figura_controlada))
        fator = min(LARGURA / imagem_controlada.imageWidth,
                    7 * cm / imagem_controlada.imageHeight)
        imagem_controlada.drawWidth *= fator
        imagem_controlada.drawHeight *= fator
        conteudo.append(imagem_controlada)
        par(f"Figura {numero_figura}. Três mapas calculados com "
            f"{resumo_controlado.get('varreduras', 'pendente')} varreduras idênticas "
            "do teste de 0,10 m. Os mapas das execuções independentes aparecem nas páginas seguintes.", "LegendaTP")
        numero_figura += 1
    subtitulo("6.2. Cenário estático")
    par(texto_analise(analise, "analise_estatico",
        "Pendente: comparar Estático A e B com posições iniciais distintas e "
        "a mesma resolução, discutindo regiões exploradas e mapas finais."))
    subtitulo("6.3. Cenário dinâmico")
    par(texto_analise(analise, "analise_dinamico",
        "Pendente: comparar Dinâmico A e B e descrever o efeito dos objetos "
        "móveis sobre o mapa e a navegação."))
    subtitulo("6.4. Eficiência e eficácia")
    par(texto_analise(analise, "eficiencia_eficacia",
        "Pendente: relacionar coerência do mapa e exploração com duração, "
        "distância percorrida, área observada e tempo de processamento."))

    evolucao = BASE / "resultados" / "estatico_a" / "evolucao_incremental.png"
    if evolucao.is_file():
        conteudo.append(PageBreak())
        titulo("Evolução incremental no Estático A")
        par("As capturas mostram a rota, as leituras do laser e o mapa durante "
            "o mesmo teste. Entre os dois instantes, o robô alcançou novas "
            "regiões e a grade acumulou novas observações.")
        imagem_evolucao = Image(str(evolucao))
        fator = min(LARGURA / imagem_evolucao.imageWidth,
                    15.0 * cm / imagem_evolucao.imageHeight)
        imagem_evolucao.drawWidth = imagem_evolucao.imageWidth * fator
        imagem_evolucao.drawHeight = imagem_evolucao.imageHeight * fator
        conteudo.append(imagem_evolucao)
        par(f"Figura {numero_figura}. Evolução incremental da rota, das leituras "
            "do laser e do mapa de ocupação do Estático A, por volta de "
            "30 e 180 s simulados.", "LegendaTP")
        numero_figura += 1
        par("Aos 30 s, a rota permanece na faixa inferior e o mapa mostra "
            "apenas parte dos obstáculos. Aos 180 s, o robô já percorreu o "
            "lado direito e as leituras mostram o contorno da sala superior. "
            "As regiões cinzas ainda não receberam medições.")

    observacoes = analise.get("observacoes_experimentos", {})
    if not isinstance(observacoes, dict):
        observacoes = {}
    for identificador, nome, cenario in EXPERIMENTOS:
        figura = BASE / "resultados" / identificador / "comparacao.png"
        if not figura.is_file():
            continue
        if identificador == "dinamico_a":
            captura = BASE / "resultados" / identificador / "simulacao.png"
            if captura.is_file():
                par("A captura mostra o robô durante a exploração da cena dinâmica.")
                imagem_captura = Image(str(captura))
                fator = min(8 * cm / imagem_captura.imageWidth,
                            9 * cm / imagem_captura.imageHeight)
                imagem_captura.drawWidth *= fator
                imagem_captura.drawHeight *= fator
                conteudo.append(imagem_captura)
                par(f"Figura {numero_figura}. Robô na cena dinâmica durante o teste A.",
                    "LegendaTP")
                numero_figura += 1
        conteudo.append(PageBreak())
        titulo(f"Resultado: {nome}")
        resumo = resumos.get(identificador, {})
        pose = resumo.get("pose_inicial")
        if isinstance(pose, list) and len(pose) >= 3:
            pose_texto = (f"({numero(pose[0])} m, {numero(pose[1])} m, "
                          f"{numero(pose[2])} rad)")
        else:
            pose_texto = "pendente"
        par(f"Cenário: {cenario}. Célula: {numero(resumo.get('celula'), 3)} m. "
            f"Pose inicial (x, y, theta): {pose_texto}. "
            f"Duração simulada: {numero(resumo.get('duracao_s'), 1)} s. "
            f"Estado registrado: {resumo.get('status', 'pendente')}.")
        imagem = Image(str(figura))
        altura = 8.5 * cm
        fator = min(LARGURA / imagem.imageWidth, altura / imagem.imageHeight)
        imagem.drawWidth = imagem.imageWidth * fator
        imagem.drawHeight = imagem.imageHeight * fator
        conteudo.append(imagem)
        par(f"Figura {numero_figura}. Rota e leituras acumuladas do laser "
            f"ao lado do Occupancy Grid final no teste {nome}.", "LegendaTP")
        numero_figura += 1
        nota = observacoes.get(identificador)
        if isinstance(nota, str) and nota.strip():
            par(nota.strip())
        else:
            par("A análise correspondente precisa interpretar este mapa e a "
                "trajetória do robô.")

    if pendencias:
        conteudo.append(PageBreak())
        titulo("6.5. Pendências detectadas")
        par("Este levantamento é automático. Após produzir os arquivos e completar "
            "a análise, execute novamente gerar_relatorio.py. A existência dos "
            "arquivos não substitui conferir a qualidade dos resultados e o vídeo.")
        for indice, item in enumerate(pendencias, 1):
            par(f"{indice}. {item}", "PequenoTP")

    conteudo.append(PageBreak())
    titulo("7. Conclusão")
    par("O programa combina navegação reativa, transformações de referenciais "
        "e mapeamento probabilístico. A RemoteAPI fornece a pose. A grade "
        "representa células desconhecidas por probabilidade 0,5, aplica a função "
        "piso na discretização, percorre raios por Bresenham e limita os log-odds "
        "a [-4, 4]. Os arquivos de cada teste preservam as medições e as figuras "
        "que sustentam a comparação.")
    par(texto_analise(analise, "conclusao",
        "Conclusão experimental pendente. Ainda não é possível afirmar qual "
        "resolução foi melhor, qual cenário foi mais bem mapeado nem se a "
        "exploração atingiu cobertura suficiente. Essas afirmações dependem "
        "dos sete testes que serão realizados pela dupla."))
    subtitulo("7.1. Dificuldades técnicas e limitações")
    par("A leitura do laser exige a transformação da origem e dos retornos para "
        "o referencial global. O mapeamento também distingue ausência de retorno "
        "de uma detecção no limite do sensor. A expansão da grade preserva as "
        "coordenadas métricas, enquanto as células finas elevam o custo de memória "
        "e processamento.")
    par("A navegação reativa não calcula fronteiras e não garante a visita a "
        "todas as regiões. A grade acumula observações estáticas e dinâmicas, "
        "de modo que objetos móveis podem deixar rastros. Novas observações livres "
        "podem reduzir esses rastros, mas o programa não distingue explicitamente "
        "obstáculos móveis de paredes. A localização fornecida pelo simulador "
        "também elimina a deriva de pose que um robô real teria de enfrentar.")
    titulo("8. Bibliografia")
    referencias = [
        "MACHARET, Douglas G. Trabalho Prático 3 - Exploração e Mapeamento. "
        "DCC042, UFMG, 2º semestre de 2026. Enunciado fornecido em TP3.pdf.",
        "Material de aula DCC042. Aula 18 - Mapeamento: Occupancy Grid. "
        "dcc042-robotica-movel/jupyter-notebooks/aula18-mapeamento-occupancy-grid.ipynb.",
        "Material de aula DCC042. Aula 11 - Planejamento de caminhos: Bug e "
        "seguimento de paredes, versão ZeroMQ. "
        "dcc042-robotica-movel/jupyter-notebooks/aula11-planejamento-caminhos-bug-zmq.ipynb.",
        "Material de aula DCC042. Aulas 04 e 05 - Descrição espacial, "
        "transformações rígidas e homogêneas. Notebooks em dcc042-robotica-movel.",
        "Material de aula DCC042. Aula 07 - Locomoção e modelos cinemáticos, "
        "versão ZeroMQ. Notebooks em dcc042-robotica-movel.",
        "Coppelia Robotics. Manual e exemplos da ZeroMQ Remote API e sensores "
        "de visão distribuídos com o CoppeliaSim Edu 4.10.",
        "Yujin Robot. Kobuki Parameters. Endereço indicado no enunciado: "
        "https://yujinrobot.github.io/kobuki/enAppendixKobukiParameters.html. "
        "O enunciado recomenda os valores L e r adotados neste trabalho.",
    ]
    for indice, referencia in enumerate(referencias, 1):
        par(f"[{indice}] {referencia}", "PequenoTP")

    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    if caminho_saida.suffix.lower() == ".docx":
        from relatorio_word import gerar_word
        gerar_word(conteudo, caminho_saida)
    elif caminho_saida.suffix.lower() == ".pdf":
        from relatorio_word import gerar_word
        conversor = shutil.which("libreoffice") or shutil.which("soffice")
        if not conversor:
            raise OSError("LibreOffice é necessário para exportar o PDF no formato do Word.")
        with tempfile.TemporaryDirectory(prefix="tp3-relatorio-") as temporario:
            pasta = Path(temporario)
            intermediario = pasta / "TP3_Relatorio.docx"
            gerar_word(conteudo, intermediario)
            saida_temporaria = pasta / "pdf"
            saida_temporaria.mkdir()
            comando = [conversor, f"-env:UserInstallation={(pasta / 'perfil').as_uri()}",
                       "--headless", "--convert-to", "pdf", "--outdir",
                       str(saida_temporaria), str(intermediario)]
            subprocess.run(comando, check=True, capture_output=True, text=True)
            pdf = saida_temporaria / "TP3_Relatorio.pdf"
            if not pdf.is_file():
                raise OSError("O LibreOffice não criou o PDF do relatório.")
            shutil.copyfile(pdf, caminho_saida)
    else:
        raise ValueError("Use a extensão .docx ou .pdf em --saida.")
    print(f"Relatório gerado: {caminho_saida}")
    if pendencias:
        print(f"Pendências detectadas: {len(pendencias)}")
        for item in pendencias:
            print(f"- {item}")
    else:
        print("Arquivos e textos obrigatórios encontrados. Confira o documento e o vídeo.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saida", type=Path, default=BASE / "TP3_Relatorio.docx",
                        help="caminho do documento gerado (padrão: TP3_Relatorio.docx)")
    argumentos = parser.parse_args()
    try:
        gerar(argumentos.saida)
    except (ValueError, json.JSONDecodeError, OSError) as erro:
        parser.exit(1, f"Não foi possível gerar o relatório: {erro}\n")


if __name__ == "__main__":
    main()
