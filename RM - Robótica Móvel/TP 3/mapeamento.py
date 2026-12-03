"""Occupancy Grid com log-odds e discretização de raios por Bresenham."""

import numpy as np
from skimage.draw import line


class OccupancyGrid:
    """Matriz [linha y, coluna x]; o mundo é expresso em metros."""

    def __init__(self, celula=0.1):
        self.celula = float(celula)
        self.origem = np.array([-10.0, -10.0])
        lado = int(np.ceil(20.0 / self.celula))
        # Log-odds zero representa probabilidade inicial de 0,5.
        self.log_odds = np.zeros((lado, lado), dtype=np.float32)
        self.observado = np.zeros((lado, lado), dtype=bool)
        self.l_livre = np.log(0.30 / 0.70)
        self.l_ocupado = np.log(0.70 / 0.30)

    def _expandir(self, pontos):
        """Expande em blocos de pelo menos 1 m, preservando o mapa global."""
        indices = np.floor((pontos - self.origem) / self.celula).astype(int)
        minimo = indices.min(axis=0)
        maximo = indices.max(axis=0)
        tamanho_xy = np.array(self.log_odds.shape[::-1])
        bloco = max(1, int(np.ceil(1.0 / self.celula)))
        antes = np.maximum(0, -minimo)
        depois = np.maximum(0, maximo - tamanho_xy + 1)
        antes = ((antes + bloco - 1) // bloco) * bloco
        depois = ((depois + bloco - 1) // bloco) * bloco
        if np.any(antes) or np.any(depois):
            margens = ((int(antes[1]), int(depois[1])),
                       (int(antes[0]), int(depois[0])))
            self.log_odds = np.pad(self.log_odds, margens)
            self.observado = np.pad(self.observado, margens)
            self.origem -= antes * self.celula

    def atualizar(self, origens, finais, detectou):
        """Atualiza cada célula uma vez por varredura, com prioridade para retornos."""
        origens = np.asarray(origens, dtype=float).reshape(-1, 2)
        finais = np.asarray(finais, dtype=float).reshape(-1, 2)
        detectou = np.asarray(detectou, dtype=bool)
        valido = np.isfinite(origens).all(axis=1) & np.isfinite(finais).all(axis=1)
        origens, finais, detectou = origens[valido], finais[valido], detectou[valido]
        if len(finais) == 0:
            return
        self._expandir(np.vstack((origens, finais)))
        inicio = np.floor((origens - self.origem) / self.celula).astype(int)
        fim = np.floor((finais - self.origem) / self.celula).astype(int)
        largura = self.log_odds.shape[1]
        livres, ocupadas = [], []
        for (xi, yi), (xf, yf), hit in zip(inicio, fim, detectou):
            rr, cc = line(yi, xi, yf, xf)
            ids = rr * largura + cc
            if hit:
                livres.append(ids[:-1])
                ocupadas.append(ids[-1])
            else:
                # Alcance máximo não é um obstáculo.
                livres.append(ids)
        ids_ocupadas = np.unique(ocupadas).astype(int)
        ids_livres = np.unique(np.concatenate(livres)).astype(int)
        ids_livres = np.setdiff1d(ids_livres, ids_ocupadas, assume_unique=True)
        mapa = self.log_odds.ravel()
        mapa[ids_livres] = np.clip(mapa[ids_livres] + self.l_livre, -4.0, 4.0)
        mapa[ids_ocupadas] = np.clip(mapa[ids_ocupadas] + self.l_ocupado, -4.0, 4.0)
        self.observado.ravel()[ids_livres] = True
        self.observado.ravel()[ids_ocupadas] = True

    def probabilidades(self):
        return 1.0 / (1.0 + np.exp(-self.log_odds))

    @property
    def limites(self):
        """Retorna os limites do mapa para exibição, em metros."""
        linhas, colunas = self.log_odds.shape
        x, y = self.origem
        return (x, x + colunas * self.celula, y, y + linhas * self.celula)


def adicionar_ruido(origens, finais, detectou, rng, sigma_distancia, sigma_angulo):
    """Aplica ruído polar aos retornos, sem alterar raios sem detecção."""
    saida = np.array(finais, dtype=float, copy=True)
    ids = np.flatnonzero(detectou)
    if len(ids):
        vetores = saida[ids] - origens[ids]
        distancias = np.linalg.norm(vetores, axis=1)
        angulos = np.arctan2(vetores[:, 1], vetores[:, 0])
        distancias = np.maximum(0.02, distancias + rng.normal(0, sigma_distancia, len(ids)))
        angulos += rng.normal(0, sigma_angulo, len(ids))
        saida[ids] = origens[ids] + distancias[:, None] * np.column_stack(
            (np.cos(angulos), np.sin(angulos)))
    return saida
