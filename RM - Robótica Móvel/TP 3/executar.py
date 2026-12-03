#!/usr/bin/env python3
"""Executa a exploração e grava a rota, o laser e o mapa de ocupação."""

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import signal
import time

import numpy as np

from mapeamento import OccupancyGrid, adicionar_ruido
from navegacao import Explorador
from simulador import KobukiSim


PASTA = Path(__file__).resolve().parent
EXPERIMENTOS = {
    "resolucao_001": ("estatico", 0.01),
    "resolucao_010": ("estatico", 0.10),
    "resolucao_050": ("estatico", 0.50),
    "estatico_a": ("estatico", 0.10),
    "estatico_b": ("estatico", 0.10),
    "dinamico_a": ("dinamico", 0.10),
    "dinamico_b": ("dinamico", 0.10),
}


def argumentos():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experimento", choices=EXPERIMENTOS, default="estatico_a")
    parser.add_argument("--celula", type=float, help="Lado da célula em metros (padrão: 0.10).")
    parser.add_argument("--duracao", type=float, default=300.0, help="Tempo de simulação, em s.")
    parser.add_argument("--ruido-distancia", type=float, default=0.01, help="Desvio padrão, em m.")
    parser.add_argument("--ruido-angulo", type=float, default=0.25, help="Desvio padrão, em graus.")
    parser.add_argument("--semente", type=int, default=42)
    parser.add_argument("--intervalo", type=float, default=0.20, help="Intervalo entre varreduras, em s.")
    parser.add_argument("--passo-laser", type=int, default=3, help="Usar 1 a cada N raios no mapa.")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--porta", type=int, default=23000)
    parser.add_argument("--robo", default="/kobuki")
    parser.add_argument("--sem-janela", action="store_true", help="Salva gráficos sem janela ao vivo.")
    parser.add_argument("--sobrescrever", action="store_true", help="Substitui os resultados desse ensaio.")
    args = parser.parse_args()
    if args.celula is None:
        args.celula = EXPERIMENTOS[args.experimento][1]
    if not 0.01 <= args.celula <= 1.0:
        parser.error("--celula deve estar entre 0.01 e 1.0 m.")
    valores = (args.duracao, args.intervalo, args.ruido_distancia, args.ruido_angulo)
    if not all(np.isfinite(valores)) or args.duracao <= 0 or args.intervalo <= 0:
        parser.error("Duração e intervalo devem ser finitos e positivos.")
    if min(args.ruido_distancia, args.ruido_angulo) < 0 or args.passo_laser < 1:
        parser.error("Ruídos devem ser não negativos e --passo-laser deve ser >= 1.")
    if args.experimento.startswith("resolucao_"):
        exigida = EXPERIMENTOS[args.experimento][1]
        if not np.isclose(args.celula, exigida):
            parser.error(f"O ensaio {args.experimento} utiliza célula de {exigida} m.")
    return args


class Graficos:
    """Dois painéis atualizados incrementalmente com todas as amostras usadas."""

    def __init__(self, mapa, janela):
        import matplotlib
        if not janela:
            matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        self.plt = plt
        self.janela = janela
        if janela:
            plt.ion()
        self.fig, (self.ax_rota, self.ax_mapa) = plt.subplots(1, 2, figsize=(12, 5))
        self.nuvem = self.ax_rota.scatter([], [], s=0.5, c="tab:blue", label="Retornos do laser")
        self.rota, = self.ax_rota.plot([], [], c="tab:orange", lw=1, label="Rota do robô")
        self.atual, = self.ax_rota.plot([], [], "ro", ms=4)
        self.imagem = self.ax_mapa.imshow(
            mapa.probabilidades(), origin="lower", extent=mapa.limites,
            cmap="Greys", vmin=0, vmax=1, interpolation="nearest")
        self.fig.colorbar(self.imagem, ax=self.ax_mapa, label="P(ocupada)", shrink=0.8)
        for ax in (self.ax_rota, self.ax_mapa):
            ax.set(xlabel="x (m)", ylabel="y (m)", aspect="equal")
        self.ax_rota.legend(loc="upper right", markerscale=4, fontsize=8)
        self.ax_rota.set_title("Rota e leituras acumuladas")
        self.ax_mapa.set_title("Occupancy Grid")
        self.fig.tight_layout(rect=(0, 0, 1, 0.90))
        if janela:
            plt.show(block=False)

    def atualizar(self, mapa, poses, nuvens, tempo_s):
        if not self.plt.fignum_exists(self.fig.number):
            return False
        rota = np.asarray(poses)
        pontos = np.concatenate(nuvens) if nuvens else np.empty((0, 2))
        self.nuvem.set_offsets(pontos)
        self.rota.set_data(rota[:, 0], rota[:, 1])
        self.atual.set_data(rota[-1:, 0], rota[-1:, 1])
        self.imagem.set_data(mapa.probabilidades())
        self.imagem.set_extent(mapa.limites)
        xmin, xmax, ymin, ymax = mapa.limites
        for ax in (self.ax_rota, self.ax_mapa):
            ax.set_xlim(xmin, xmax)
            ax.set_ylim(ymin, ymax)
        self.fig.suptitle(f"TP3 - célula {mapa.celula:g} m - {tempo_s:.1f} s de simulação")
        if self.janela:
            self.fig.canvas.draw_idle()
            self.plt.pause(0.001)
        return True

    def salvar(self, pasta, mapa, poses, nuvens, tempo_s):
        # Se a janela foi fechada, recria a figura para preservar as saídas.
        if not self.plt.fignum_exists(self.fig.number):
            self.__init__(mapa, False)
        self.atualizar(mapa, poses, nuvens, tempo_s)
        self.fig.savefig(pasta / "comparacao.png", dpi=160)
        for nome, tipo in (("occupancy_grid.png", "mapa"), ("rota_laser.png", "rota")):
            fig, ax = self.plt.subplots(figsize=(7, 7))
            if tipo == "mapa":
                im = ax.imshow(mapa.probabilidades(), origin="lower", extent=mapa.limites,
                               cmap="Greys", vmin=0, vmax=1, interpolation="nearest")
                fig.colorbar(im, ax=ax, label="P(ocupada)", shrink=0.8)
                ax.set_title(f"Occupancy Grid - célula {mapa.celula:g} m")
            else:
                pontos = np.concatenate(nuvens) if nuvens else np.empty((0, 2))
                rota = np.asarray(poses)
                ax.scatter(pontos[:, 0], pontos[:, 1], s=0.5, label="Retornos do laser")
                ax.plot(rota[:, 0], rota[:, 1], c="tab:orange", lw=1, label="Rota do robô")
                ax.legend(loc="upper right", markerscale=4)
                ax.set_title("Rota e leituras acumuladas")
            xmin, xmax, ymin, ymax = mapa.limites
            ax.set(xlim=(xmin, xmax), ylim=(ymin, ymax), xlabel="x (m)", ylabel="y (m)", aspect="equal")
            fig.tight_layout()
            fig.savefig(pasta / nome, dpi=160)
            self.plt.close(fig)
        self.plt.close(self.fig)


def salvar_dados(pasta, args, mapa, poses, tempos_rota, scans, resumo):
    """Mantém os números usados nos gráficos, sem edição dos resultados."""
    np.savez_compressed(
        pasta / "dados.npz", log_odds=mapa.log_odds, observado=mapa.observado,
        origem=mapa.origem, celula=mapa.celula, poses=np.asarray(poses),
        tempos_rota=np.asarray(tempos_rota),
        tempos_laser=np.asarray([s[0] for s in scans]),
        tamanhos_laser=np.asarray([len(s[1]) for s in scans]),
        origens=np.concatenate([s[1] for s in scans]),
        finais=np.concatenate([s[2] for s in scans]),
        detectou=np.concatenate([s[3] for s in scans]),
        finais_sem_ruido=np.concatenate([s[4] for s in scans]))
    rota = np.asarray(poses)
    ocupadas = (mapa.log_odds > 0) & mapa.observado
    livres = (mapa.log_odds < 0) & mapa.observado
    resumo.update({
        "experimento": args.experimento,
        "cenario": EXPERIMENTOS[args.experimento][0],
        "celula": args.celula,
        "pose_inicial": rota[0].tolist(),
        "pose_final": rota[-1].tolist(),
        "distancia_percorrida_m": float(np.linalg.norm(np.diff(rota[:, :2], axis=0), axis=1).sum()),
        "area_observada_m2": float(mapa.observado.sum() * args.celula ** 2),
        "celulas_observadas": int(mapa.observado.sum()),
        "celulas_livres": int(livres.sum()),
        "celulas_ocupadas": int(ocupadas.sum()),
        "fracao_observada": float(mapa.observado.mean()),
        "dimensoes_grid": list(mapa.log_odds.shape),
        "limites_mapa": list(mapa.limites),
        "atualizacoes": len(scans),
        "parametros": {"raio_roda_m": 0.035, "distancia_rodas_m": 0.230,
                       "ruido_distancia_m": args.ruido_distancia,
                       "ruido_angulo_graus": args.ruido_angulo,
                       "semente": args.semente, "intervalo_s": args.intervalo,
                       "passo_laser": args.passo_laser,
                       "p_livre": 0.30, "p_ocupada": 0.70, "saturacao_log_odds": 4.0},
    })
    (pasta / "resumo.json").write_text(json.dumps(resumo, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def interromper_por_sinal(_sinal, _quadro):
    raise KeyboardInterrupt


def conferir_cena(args):
    """Confere a cena ativa antes de apagar resultados ou iniciar o ensaio."""
    from coppeliasim_zmqremoteapi_client import RemoteAPIClient

    sim = RemoteAPIClient(host=args.host, port=args.porta).require("sim")
    caminho = sim.getStringParam(sim.stringparam_scene_path_and_name)
    esperada = EXPERIMENTOS[args.experimento][0]
    if f"cena-tp3-{esperada}.ttt" not in Path(caminho).name.lower():
        raise SystemExit(
            f"Cena ativa incorreta: {caminho}. O teste {args.experimento} "
            f"requer a cena {esperada}. Selecione a aba correta no CoppeliaSim."
        )
    return caminho


def main():
    args = argumentos()
    signal.signal(signal.SIGTERM, interromper_por_sinal)
    caminho_cena = conferir_cena(args)
    pasta = PASTA / "resultados" / args.experimento
    if pasta.exists() and any(pasta.iterdir()) and not args.sobrescrever:
        raise SystemExit(f"Já há resultados em {pasta}. Use --sobrescrever para substituí-los.")
    pasta.mkdir(parents=True, exist_ok=True)
    if args.sobrescrever:
        # Remove somente saídas conhecidas do programa, mantendo outros arquivos.
        for nome in ("comparacao.png", "occupancy_grid.png", "rota_laser.png", "dados.npz", "resumo.json"):
            (pasta / nome).unlink(missing_ok=True)
        for arquivo in pasta.glob("incremental_*.png"):
            arquivo.unlink()

    mapa = OccupancyGrid(args.celula)
    controle = Explorador(args.semente)
    rng = np.random.default_rng(args.semente)
    robo = KobukiSim(args.host, args.porta, args.robo)
    figuras = Graficos(mapa, not args.sem_janela)
    poses, tempos_rota, scans, nuvens = [], [], [], []
    estados = Counter()
    tempo_mapeamento = 0.0
    tempo_decorrido = 0.0
    resumo = {"status": "concluido", "data": datetime.now().astimezone().isoformat(),
              "duracao_solicitada_s": args.duracao, "arquivo_cena": caminho_cena}
    falha = None
    print(f"Ensaio: {args.experimento}; cena ativa: {caminho_cena}.")
    print("Conectando à cena já aberta. Ctrl+C ou fechar o gráfico encerra e salva.")
    try:
        robo.iniciar()
        inicio_sim = robo.tempo()
        proximo_scan, proximo_plot, proxima_captura = 0.0, 0.0, 30.0
        v, w = 0.0, 0.0
        while tempo_decorrido < args.duracao:
            tempo_decorrido = robo.tempo() - inicio_sim
            poses.append(robo.pose())
            tempos_rota.append(tempo_decorrido)
            if tempo_decorrido + 1e-9 >= proximo_scan:
                origens, finais, detectou, locais = robo.ler_laser()
                if len(finais) == 0:
                    raise RuntimeError("O laser não retornou nenhum raio válido.")
                # O controle recebe todos os raios válidos antes da adição de ruído.
                v, w = controle.comando(locais, tempo_decorrido)
                estados[controle.estado] += 1
                selecao = slice(None, None, args.passo_laser)
                origens, finais, detectou = origens[selecao], finais[selecao], detectou[selecao]
                com_ruido = adicionar_ruido(origens, finais, detectou, rng,
                                           args.ruido_distancia, np.deg2rad(args.ruido_angulo))
                inicio_mapa = time.perf_counter()
                mapa.atualizar(origens, com_ruido, detectou)
                tempo_mapeamento += time.perf_counter() - inicio_mapa
                scans.append((tempo_decorrido, origens, com_ruido, detectou, finais))
                nuvens.append(com_ruido[detectou])
                proximo_scan = tempo_decorrido + args.intervalo
            if tempo_decorrido >= proximo_plot:
                if not figuras.atualizar(mapa, poses, nuvens, tempo_decorrido):
                    resumo["status"] = "interrompido"
                    break
                proximo_plot = tempo_decorrido + 1.0
            if tempo_decorrido >= proxima_captura:
                figuras.fig.savefig(pasta / f"incremental_{int(tempo_decorrido):06d}.png", dpi=120)
                print(f"{tempo_decorrido:6.1f} s | {len(scans)} varreduras | {controle.estado}")
                proxima_captura += 30.0
            if tempo_decorrido + 1e-9 >= args.duracao:
                break
            robo.comandar(v, w)
            robo.passo()
    except KeyboardInterrupt:
        resumo["status"] = "interrompido"
        print("Execução interrompida; salvando os dados coletados.")
    except Exception as exc:
        resumo["status"] = "erro"
        resumo["erro"] = str(exc)
        falha = exc
    finally:
        try:
            robo.encerrar()
        except Exception as exc:
            print(f"Não foi possível finalizar a conexão: {exc}")
        if scans:
            resumo.update({"duracao_s": tempo_decorrido, "tempo_mapeamento_s": tempo_mapeamento,
                           "estados_navegacao": dict(estados)})
            salvar_dados(pasta, args, mapa, poses, tempos_rota, scans, resumo)
            figuras.salvar(pasta, mapa, poses, nuvens, tempo_decorrido)
            print(f"Resultados salvos em: {pasta}")
        else:
            figuras.plt.close(figuras.fig)
    if falha:
        raise SystemExit(f"Execução encerrada com erro: {falha}")


if __name__ == "__main__":
    main()
