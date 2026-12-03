#!/usr/bin/env python3
"""Monta um vídeo sem voz a partir dos resultados reais do TP 3."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont, ImageOps

BASE = Path(__file__).resolve().parent
RESULTADOS = BASE / "resultados"
FUNDO = "#f7f9fc"
AZUL = "#142b45"
AZUL_CLARO = "#dceaf4"
CIANO = "#137c9e"
CINZA = "#526477"
FONTE = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTE_NEGRITO = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def fonte(tamanho, negrito=False):
    return ImageFont.truetype(FONTE_NEGRITO if negrito else FONTE, tamanho)


def texto(draw, xy, frase, tamanho=34, cor=AZUL, negrito=False, largura=None, espaco=12):
    x, y = xy
    f = fonte(tamanho, negrito)
    linhas = []
    for paragrafo in frase.split("\n"):
        palavras = paragrafo.split()
        if not palavras:
            linhas.append("")
            continue
        linha = palavras[0]
        for palavra in palavras[1:]:
            proposta = linha + " " + palavra
            if largura and draw.textbbox((0, 0), proposta, font=f)[2] > largura:
                linhas.append(linha)
                linha = palavra
            else:
                linha = proposta
        linhas.append(linha)
    for linha in linhas:
        draw.text((x, y), linha, font=f, fill=cor)
        y += tamanho + espaco
    return y


def base(titulo, secao):
    im = Image.new("RGB", (1920, 1080), FUNDO)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1920, 18), fill=CIANO)
    texto(d, (90, 64), titulo, 55, AZUL, True)
    texto(d, (92, 132), secao.upper(), 23, CIANO, True)
    d.line((90, 1003, 1830, 1003), fill="#c7d5df", width=3)
    texto(d, (90, 1020), "DCC042  |  TP 3  |  UFMG", 19, CINZA)
    return im


def caixa(im, xy, tamanho, titulo, corpo):
    d = ImageDraw.Draw(im)
    x, y = xy
    w, h = tamanho
    d.rounded_rectangle((x, y, x+w, y+h), radius=20, fill="white", outline="#d4e1e9", width=3)
    texto(d, (x+30, y+26), titulo, 32, CIANO, True, w-60)
    texto(d, (x+30, y+88), corpo, 26, AZUL, largura=w-60, espaco=10)


def figura(im, caminho, retangulo, moldura=True):
    x0, y0, x1, y1 = retangulo
    d = ImageDraw.Draw(im)
    if moldura:
        d.rounded_rectangle(retangulo, radius=15, fill="white", outline="#d4e1e9", width=3)
    original = Image.open(caminho).convert("RGB")
    ajustada = ImageOps.contain(original, (x1-x0-28, y1-y0-28), Image.Resampling.LANCZOS)
    x = x0 + (x1-x0-ajustada.width)//2
    y = y0 + (y1-y0-ajustada.height)//2
    im.paste(ajustada, (x, y))


def resumo(nome):
    return json.loads((RESULTADOS / nome / "resumo.json").read_text())


def valor(numero):
    return f"{numero:.2f}".replace(".", ",")


def posicao(resumo_teste):
    x, y = resumo_teste["pose_inicial"][:2]
    return f"({x:.0f}, {y:.0f}) m"


def montar(caminho_saida):
    quadros = []

    im = base("Exploração e Mapeamento", "Trabalho Prático 3")
    d = ImageDraw.Draw(im)
    texto(d, (95, 255), "Kobuki, laser e Occupancy Grid no CoppeliaSim", 43, AZUL, largura=1730)
    caixa(im, (92, 400), (835, 320), "Dupla", "Vinicius Trindade Dias Abel\nGustavo Ferreira Dias")
    caixa(im, (970, 400), (855, 320), "Experimentos", "Três resoluções e duas posições iniciais em cada cena.")
    quadros.append((im, 20))

    gravacao = BASE / "gravacao_coppelia_dinamico_a.mp4"
    if gravacao.is_file():
        quadros.append((("gravacao", gravacao), 20))

    im = base("O problema", "Cenas e objetivo")
    figura(im, RESULTADOS / "estatico_a" / "occupancy_grid.png", (90, 205, 920, 865))
    figura(im, RESULTADOS / "dinamico_a" / "occupancy_grid.png", (1000, 205, 1830, 865))
    d = ImageDraw.Draw(im)
    texto(d, (300, 895), "Cena estática", 28, CIANO, True)
    texto(d, (1240, 895), "Cena dinâmica", 28, CIANO, True)
    quadros.append((im, 28))

    im = base("Como o mapa é construído", "Implementação")
    caixa(im, (90, 230), (550, 540), "Pose e laser", "A RemoteAPI fornece a pose. O programa transforma cada leitura para o referencial global.")
    caixa(im, (685, 230), (550, 540), "Células", "Bresenham percorre as células de cada raio. O percurso recebe evidência livre.")
    caixa(im, (1280, 230), (550, 540), "Log-odds", "O retorno recebe evidência ocupada. A grade acumula as observações no tempo.")
    quadros.append((im, 32))

    im = base("Rota e leituras globais", "Navegação")
    figura(im, RESULTADOS / "estatico_a" / "rota_laser.png", (90, 205, 1030, 925))
    caixa(im, (1080, 265), (745, 565), "Controle reativo", "O Kobuki acompanha paredes à direita e desvia de obstáculos frontais. A linha laranja mostra a rota. Os pontos azuis mostram retornos do laser.")
    quadros.append((im, 28))

    for arquivo in sorted((RESULTADOS / "estatico_a").glob("incremental_*.png")):
        tempo = int(arquivo.stem.split("_")[-1])
        im = base("Mapa incremental", "Estático A")
        figura(im, arquivo, (110, 200, 1810, 920))
        d = ImageDraw.Draw(im)
        texto(d, (1370, 935), f"{tempo} s simulados", 28, CIANO, True)
        quadros.append((im, 4))

    im = base("Três resoluções, mesmas leituras", "Comparação controlada")
    figura(im, RESULTADOS / "comparacao_controlada" / "comparacao_controlada.png", (70, 195, 1850, 865))
    d = ImageDraw.Draw(im)
    texto(d, (140, 895), "1.501 varreduras da mesma trajetória", 29, CIANO, True)
    quadros.append((im, 35))

    im = base("Resolução escolhida: 0,10 m", "Decisão")
    caixa(im, (90, 225), (550, 555), "0,01 m", "Contornos finos e traços esparsos entre raios vizinhos. Quatro milhões de células na grade inicial.")
    caixa(im, (685, 225), (550, 555), "0,10 m", "Paredes e obstáculos separados. Quarenta mil células na grade inicial.")
    caixa(im, (1280, 225), (550, 555), "0,50 m", "Paredes mais grossas e agrupamento de obstáculos próximos. Mil e seiscentas células.")
    quadros.append((im, 28))

    for cenario, titulo, duracao in (("estatico", "Cenário estático", 32), ("dinamico", "Cenário dinâmico", 32)):
        im = base(titulo, "Duas posições iniciais")
        figura(im, RESULTADOS / f"{cenario}_a" / "occupancy_grid.png", (85, 220, 925, 850))
        figura(im, RESULTADOS / f"{cenario}_b" / "occupancy_grid.png", (995, 220, 1835, 850))
        d = ImageDraw.Draw(im)
        a = resumo(f"{cenario}_a")
        b = resumo(f"{cenario}_b")
        texto(d, (170, 870), f"A  |  {posicao(a)}  |  {valor(a['area_observada_m2'])} m²", 28, AZUL, True)
        texto(d, (1060, 870), f"B  |  {posicao(b)}  |  {valor(b['area_observada_m2'])} m²", 28, AZUL, True)
        quadros.append((im, duracao))

    for arquivo in sorted((RESULTADOS / "dinamico_a").glob("incremental_*.png")):
        tempo = int(arquivo.stem.split("_")[-1])
        im = base("Mapa incremental", "Dinâmico A")
        figura(im, arquivo, (110, 200, 1810, 920))
        d = ImageDraw.Draw(im)
        texto(d, (1370, 935), f"{tempo} s simulados", 28, CIANO, True)
        quadros.append((im, 4))

    im = base("Leitura dos resultados", "Eficiência e eficácia")
    ea, eb, da, db = (resumo(nome) for nome in ("estatico_a", "estatico_b", "dinamico_a", "dinamico_b"))
    areas = (f"Estático A: {valor(ea['area_observada_m2'])} m²\n"
             f"Estático B: {valor(eb['area_observada_m2'])} m²\n"
             f"Dinâmico A: {valor(da['area_observada_m2'])} m²\n"
             f"Dinâmico B: {valor(db['area_observada_m2'])} m²")
    caixa(im, (90, 220), (835, 620), "Áreas observadas", areas)
    caixa(im, (995, 220), (835, 620), "O que os mapas mostram", "As posições e orientações iniciais mudaram as regiões visitadas. Os testes de 360 segundos ampliaram a observação.")
    quadros.append((im, 32))

    im = base("Conclusão", "Limites e próximos passos")
    caixa(im, (90, 245), (835, 500), "Resultado", "A célula de 0,10 m preservou os obstáculos. As uniões registraram 100,00 m² na cena estática e 99,05 m² na dinâmica.")
    caixa(im, (995, 245), (835, 500), "Limites", "O controle repetiu trechos. Objetos móveis deixaram marcas sucessivas no mapa. A grade não separa movimento de paredes.")
    quadros.append((im, 25))

    with tempfile.TemporaryDirectory(prefix="tp3-video-") as tmp:
        pasta = Path(tmp)
        linhas = []
        for indice, (quadro, duracao) in enumerate(quadros):
            if isinstance(quadro, tuple) and quadro[0] == "gravacao":
                origem = quadro[1]
                pasta_frames = pasta / "frames_coppelia"
                pasta_frames.mkdir()
                subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                                "-i", str(origem), "-vf", "fps=8",
                                str(pasta_frames / "frame_%04d.png")], check=True)
                for frame in sorted(pasta_frames.glob("frame_*.png")):
                    tela = base("CoppeliaSim em execução", "Cena dinâmica")
                    figura(tela, frame, (90, 195, 980, 965))
                    caixa(tela, (1040, 245), (790, 565), "Ensaio real", "O Kobuki percorre a cena enquanto o laser mede obstáculos. Uma pessoa e outros objetos móveis mudam de posição durante a exploração.")
                    caminho = pasta / f"quadro_{indice:03d}_{frame.stem}.png"
                    tela.save(caminho)
                    linhas.extend([f"file '{caminho}'", "duration 0.125"])
                continue
            caminho = pasta / f"quadro_{indice:03d}.png"
            quadro.save(caminho, optimize=True)
            linhas.extend([f"file '{caminho}'", f"duration {duracao}"])
        linhas.append(f"file '{caminho}'")
        lista = pasta / "sequencia.txt"
        lista.write_text("\n".join(linhas) + "\n")
        comando = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat",
                   "-safe", "0", "-i", str(lista), "-vf", "fps=24,format=yuv420p",
                   "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-movflags", "+faststart",
                   str(caminho_saida)]
        subprocess.run(comando, check=True)
    print(f"Vídeo gerado: {caminho_saida}")
    print(f"Duração planejada: {sum(d for _, d in quadros)} s")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--saida", type=Path, default=BASE / "video_tp3_sem_narracao.mp4")
    args = p.parse_args()
    montar(args.saida)


if __name__ == "__main__":
    main()
