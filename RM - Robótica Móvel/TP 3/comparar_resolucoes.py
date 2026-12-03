#!/usr/bin/env python3
"""Compara três grades com as mesmas varreduras do teste de 0,10 m."""

import hashlib
import json
from pathlib import Path
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from mapeamento import OccupancyGrid


BASE = Path(__file__).resolve().parent
FONTE = BASE / "resultados" / "resolucao_010" / "dados.npz"
DESTINO = BASE / "resultados" / "comparacao_controlada"
RESOLUCOES = (("001", 0.01), ("010", 0.10), ("050", 0.50))


def carregar_varreduras():
    if not FONTE.is_file():
        raise SystemExit(f"Dados do ensaio de 0,10 m não encontrados: {FONTE}")
    with np.load(FONTE) as dados:
        tamanhos = dados["tamanhos_laser"].astype(int)
        origens = dados["origens"]
        finais = dados["finais"]
        detectou = dados["detectou"]
    if tamanhos.sum() != len(origens) or len(origens) != len(finais) or len(finais) != len(detectou):
        raise SystemExit("Os tamanhos das varreduras não correspondem aos pontos salvos.")
    return tamanhos, origens, finais, detectou


def main():
    tamanhos, origens, finais, detectou = carregar_varreduras()
    DESTINO.mkdir(parents=True, exist_ok=True)
    fig, eixos = plt.subplots(1, 3, figsize=(15, 5), sharex=True, sharey=True)
    resultados = []
    imagem = None

    for eixo, (codigo, celula) in zip(eixos, RESOLUCOES):
        mapa = OccupancyGrid(celula)
        inicio = time.perf_counter()
        deslocamento = 0
        for tamanho in tamanhos:
            fim = deslocamento + tamanho
            mapa.atualizar(origens[deslocamento:fim], finais[deslocamento:fim],
                           detectou[deslocamento:fim])
            deslocamento = fim
        tempo = time.perf_counter() - inicio
        probabilidades = mapa.probabilidades()
        imagem = eixo.imshow(probabilidades, origin="lower", extent=mapa.limites,
                             cmap="Greys", vmin=0, vmax=1, interpolation="nearest")
        eixo.set(xlim=(-5.5, 5.5), ylim=(-5.5, 5.5), xlabel="x (m)",
                 title=f"Célula {celula:g} m")
        eixo.set_aspect("equal")
        resultado = {
            "celula_m": celula,
            "dimensoes_grid": list(mapa.log_odds.shape),
            "celulas_observadas": int(mapa.observado.sum()),
            "area_observada_m2": float(mapa.observado.sum() * celula ** 2),
            "celulas_ocupadas": int(((mapa.log_odds > 0) & mapa.observado).sum()),
            "tempo_mapeamento_s": tempo,
        }
        resultados.append(resultado)
        imagem_individual, eixo_individual = plt.subplots(figsize=(6, 6))
        eixo_individual.imshow(probabilidades, origin="lower", extent=mapa.limites,
                              cmap="Greys", vmin=0, vmax=1, interpolation="nearest")
        eixo_individual.set(xlim=(-5.5, 5.5), ylim=(-5.5, 5.5), xlabel="x (m)",
                            ylabel="y (m)", title=f"Occupancy Grid, célula {celula:g} m")
        eixo_individual.set_aspect("equal")
        imagem_individual.tight_layout()
        imagem_individual.savefig(DESTINO / f"mapa_{codigo}.png", dpi=160)
        plt.close(imagem_individual)
        print(f"{celula:g} m: {resultado['celulas_observadas']} células observadas, {tempo:.2f} s")

    eixos[0].set_ylabel("y (m)")
    fig.suptitle("Mesma trajetória e mesmas varreduras, resolução diferente")
    fig.subplots_adjust(left=0.06, right=0.88, bottom=0.10, top=0.86, wspace=0.10)
    barra = fig.add_axes((0.91, 0.20, 0.015, 0.60))
    fig.colorbar(imagem, cax=barra, label="P(ocupada)")
    fig.savefig(DESTINO / "comparacao_controlada.png", dpi=160)
    plt.close(fig)

    resumo = {
        "fonte": str(FONTE.relative_to(BASE)),
        "sha256_fonte": hashlib.sha256(FONTE.read_bytes()).hexdigest(),
        "varreduras": len(tamanhos),
        "raios": int(tamanhos.sum()),
        "resultados": resultados,
    }
    (DESTINO / "resumo.json").write_text(
        json.dumps(resumo, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
