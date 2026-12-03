#!/usr/bin/env python3
"""Confere os arquivos e as condições dos sete testes."""

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


BASE = Path(__file__).resolve().parent
TESTES = {
    "resolucao_001": ("estatico", 0.01),
    "resolucao_010": ("estatico", 0.10),
    "resolucao_050": ("estatico", 0.50),
    "estatico_a": ("estatico", 0.10),
    "estatico_b": ("estatico", 0.10),
    "dinamico_a": ("dinamico", 0.10),
    "dinamico_b": ("dinamico", 0.10),
}
FIGURAS = ("comparacao.png", "occupancy_grid.png", "rota_laser.png")


def conferir_teste(nome, cenario, celula):
    pasta = BASE / "resultados" / nome
    resumo = json.loads((pasta / "resumo.json").read_text(encoding="utf-8"))
    assert resumo["status"] == "concluido", f"{nome}: status {resumo['status']}"
    assert resumo["cenario"] == cenario, f"{nome}: cena incorreta"
    if "arquivo_cena" in resumo:
        assert Path(resumo["arquivo_cena"]).name.lower() == f"cena-tp3-{cenario}.ttt", \
            f"{nome}: arquivo de cena incorreto"
    assert np.isclose(resumo["celula"], celula), f"{nome}: resolução incorreta"
    assert resumo["duracao_s"] >= 180, f"{nome}: duração insuficiente"
    assert np.isclose(resumo["duracao_s"], resumo["duracao_solicitada_s"], atol=0.11)
    assert list(pasta.glob("incremental_*.png")), f"{nome}: sem captura incremental"

    for arquivo in FIGURAS:
        with Image.open(pasta / arquivo) as imagem:
            imagem.verify()

    with np.load(pasta / "dados.npz") as dados:
        assert len(dados["poses"]) == len(dados["tempos_rota"])
        assert len(dados["tempos_laser"]) == resumo["atualizacoes"]
        assert len(dados["tamanhos_laser"]) == resumo["atualizacoes"]
        total = int(dados["tamanhos_laser"].sum())
        for chave in ("origens", "finais", "detectou", "finais_sem_ruido"):
            assert len(dados[chave]) == total, f"{nome}: tamanho de {chave} incorreto"
        assert np.allclose(dados["poses"][0], resumo["pose_inicial"])
        assert np.allclose(dados["poses"][-1], resumo["pose_final"])
        assert list(dados["log_odds"].shape) == resumo["dimensoes_grid"]
        assert int(dados["observado"].sum()) == resumo["celulas_observadas"]
    print(f"{nome}: {resumo['duracao_s']:.0f} s, {resumo['atualizacoes']} varreduras, dados íntegros")
    return resumo


def main():
    resumos = {
        nome: conferir_teste(nome, *condicoes)
        for nome, condicoes in TESTES.items()
    }
    inicial = np.asarray(resumos["resolucao_010"]["pose_inicial"])
    for nome in ("resolucao_001", "resolucao_050"):
        pose = np.asarray(resumos[nome]["pose_inicial"])
        assert np.linalg.norm(pose[:2] - inicial[:2]) < 0.01
        assert abs(pose[2] - inicial[2]) < 0.01
    for cenario in ("estatico", "dinamico"):
        a = np.asarray(resumos[f"{cenario}_a"]["pose_inicial"])
        b = np.asarray(resumos[f"{cenario}_b"]["pose_inicial"])
        assert np.linalg.norm(a[:2] - b[:2]) > 1.0

    fonte = BASE / "resultados" / "resolucao_010" / "dados.npz"
    controle = json.loads((BASE / "resultados" / "comparacao_controlada" /
                          "resumo.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(fonte.read_bytes()).hexdigest() == controle["sha256_fonte"]
    print("Condições dos sete testes e origem da comparação controlada conferidas.")


if __name__ == "__main__":
    main()
