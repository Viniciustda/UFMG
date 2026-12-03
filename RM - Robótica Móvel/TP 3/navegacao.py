"""Controla a exploração por desvio frontal e seguimento de parede à direita."""

import numpy as np


class Explorador:
    def __init__(self, semente=42):
        self.rng = np.random.default_rng(semente)
        self.proxima_mudanca = 20.0
        self.girar_ate = 0.0
        self.sentido = 1.0
        self.desviando = False
        self.inicio_desvio = 0.0
        self.estado = "avancar"

    def comando(self, pontos_robo, tempo):
        """Retorna velocidade linear (m/s) e angular (rad/s). +x é a frente."""
        pontos = np.asarray(pontos_robo, dtype=float).reshape(-1, 2)
        pontos = pontos[np.isfinite(pontos).all(axis=1)]
        if len(pontos) == 0:
            self.estado = "sem_laser"
            return 0.0, 0.0
        angulos = np.rad2deg(np.arctan2(pontos[:, 1], pontos[:, 0]))
        distancias = np.linalg.norm(pontos, axis=1)

        def setor(a, b):
            valores = distancias[(angulos >= a) & (angulos <= b)]
            # Um setor ausente não deve ser interpretado como espaço livre.
            return float(valores.min()) if len(valores) else 0.0

        frente = setor(-25, 25)
        esquerda = setor(35, 85)
        direita = setor(-85, -35)

        # A histerese mantém o giro até a frente ficar livre.
        if frente < 0.55 or (self.desviando and frente < 0.85):
            if not self.desviando:
                self.sentido = 1.0 if esquerda >= direita else -1.0
                self.inicio_desvio = tempo
            elif tempo - self.inicio_desvio > 8.0:
                self.sentido *= -1.0
                self.inicio_desvio = tempo
            self.desviando = True
            self.girar_ate = 0.0
            self.estado = "desviar"
            return 0.0, 0.8 * self.sentido
        self.desviando = False

        # Mantém distância mínima das paredes laterais.
        if min(esquerda, direita) < 0.27:
            self.estado = "afastar_parede"
            return 0.06, 0.6 if direita < esquerda else -0.6

        if tempo < self.girar_ate:
            self.estado = "mudar_direcao"
            return 0.0, 0.6 * self.sentido
        if tempo >= self.proxima_mudanca and min(frente, esquerda, direita) > 1.0:
            self.sentido = float(self.rng.choice([-1, 1]))
            self.girar_ate = tempo + float(self.rng.uniform(0.6, 1.8))
            self.proxima_mudanca = tempo + float(self.rng.uniform(18, 30))
            self.estado = "mudar_direcao"
            return 0.0, 0.6 * self.sentido

        if direita < 1.0:
            self.estado = "seguir_parede"
            # O sinal do erro define o lado da correção angular.
            w = float(np.clip(1.5 * (0.55 - direita), -0.6, 0.6))
        else:
            self.estado = "avancar"
            w = 0.0
        v = 0.20 * min(1.0, frente / 1.0)
        return v, w
