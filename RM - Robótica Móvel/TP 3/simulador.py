"""Controla o Kobuki e lê o laser do CoppeliaSim pela API ZeroMQ."""

import math

import numpy as np


class KobukiSim:
    """Controla as rodas e lê pose/laser; encerra a simulação sob seu controle."""

    def __init__(
        self,
        host="localhost",
        port=23000,
        robo="/kobuki",
        raio_roda=0.035,
        distancia_rodas=0.230,
    ):
        self.host = host
        self.port = port
        self.caminho_robo = "/" + robo.strip("/")
        self.raio_roda = raio_roda
        self.distancia_rodas = distancia_rodas
        self.limite_roda = 12.0  # Limite em rad/s para as duas rodas.
        self.client = None
        self.sim = None
        self.robo = None
        self.roda_esquerda = None
        self.roda_direita = None
        self.sensores = []
        self._controlando = False

    def iniciar(self):
        """Conecta à cena carregada e inicia a simulação em passos síncronos."""
        from coppeliasim_zmqremoteapi_client import RemoteAPIClient

        self.client = RemoteAPIClient(host=self.host, port=self.port)
        self.sim = self.client.require("sim")
        sim = self.sim
        caminhos = [self.caminho_robo]
        # Aceita os dois nomes do objeto do robô.
        if self.caminho_robo == "/kobuki":
            caminhos.append("/Turtlebot2")
        for caminho in caminhos:
            self.robo = sim.getObject(caminho, {"noError": True})
            if self.robo != -1:
                break
        if self.robo == -1:
            raise RuntimeError(
                f"Robô {self.caminho_robo} não encontrado. Carregue uma cena do "
                "TP3 ou informe o caminho correto com --robo."
            )

        juntas = sim.getObjectsInTree(self.robo, sim.object_joint_type, 0)
        aliases = {h: sim.getObjectAlias(h, -1).lower() for h in juntas}
        self.roda_esquerda = self._encontrar_roda(aliases, "left")
        self.roda_direita = self._encontrar_roda(aliases, "right")
        cameras = sim.getObjectsInTree(self.robo, sim.object_visionsensor_type, 0)
        hokuyo = [
            h for h in cameras
            if "hokuyo" in sim.getObjectAlias(h, 2).lower()
        ]
        if len(hokuyo) != 2:
            raise RuntimeError(
                "Esperadas as duas câmeras do fastHokuyo dentro do Kobuki; "
                f"foram encontradas {len(hokuyo)}."
            )
        self.sensores = sorted(hokuyo, key=lambda h: sim.getObjectAlias(h, 2))

        sim.setStepping(True)
        self._controlando = True
        if sim.getSimulationState() in (
            sim.simulation_stopped,
            sim.simulation_paused,
        ):
            sim.startSimulation()
        self.comandar(0.0, 0.0)
        self.passo()
        self.passo()

    @staticmethod
    def _encontrar_roda(aliases, lado):
        encontrados = [
            h for h, alias in aliases.items()
            if (f"{lado}motor" in alias.replace("_", "")
                or f"wheel{lado}joint" in alias.replace("_", ""))
        ]
        if len(encontrados) != 1:
            raise RuntimeError(f"Não foi possível identificar a roda {lado}.")
        return encontrados[0]

    def passo(self):
        """Avança um passo de simulação, independentemente do tempo real."""
        self.sim.step()

    def tempo(self):
        return float(self.sim.getSimulationTime())

    def pose(self):
        """Retorna [x, y, yaw] em metros/radianos no referencial do mundo."""
        matriz = self._matriz(self.robo)
        return np.array([
            matriz[0, 3],
            matriz[1, 3],
            math.atan2(matriz[1, 0], matriz[0, 0]),
        ])

    def _matriz(self, objeto):
        return np.asarray(
            self.sim.getObjectMatrix(objeto, self.sim.handle_world), dtype=float
        ).reshape(3, 4)

    def ler_laser(self):
        """Retorna origens, finais, detecções e pontos no referencial do robô."""
        origens, finais, detectou = [], [], []
        for sensor in self.sensores:
            leitura = self.sim.readVisionSensor(sensor)
            if len(leitura) < 3 or leitura[0] < 0 or not leitura[2]:
                raise RuntimeError(
                    "Hokuyo sem leitura. Verifique se a simulação está "
                    "executando e se o script do sensor não apresenta erro."
                )
            pacote = np.asarray(leitura[2], dtype=float)
            if pacote.ndim != 1 or pacote.size < 2:
                raise RuntimeError("Pacote de pontos do Hokuyo inválido.")
            quantidade = int(pacote[0]) * int(pacote[1])
            if quantidade <= 0 or pacote.size != 2 + 4 * quantidade:
                raise RuntimeError("Pacote de pontos do Hokuyo inválido.")
            dados = pacote[2:].reshape(quantidade, 4)
            validos = np.all(np.isfinite(dados), axis=1) & (dados[:, 3] > 0)
            dados = dados[validos]
            pontos = dados[:, :3].copy()
            alcance = float(self.sim.getObjectFloatParam(
                sensor, self.sim.visionfloatparam_far_clipping
            ))
            # A quarta coluna indica a distância radial usada para detectar retornos.
            acertos = dados[:, 3] < alcance * 0.9999
            normas = np.linalg.norm(pontos, axis=1)
            validos = normas > 0
            pontos, normas, acertos = (
                pontos[validos], normas[validos], acertos[validos]
            )
            # Limita os raios sem retorno ao alcance radial do sensor.
            pontos[~acertos] *= (alcance / normas[~acertos])[:, None]
            matriz = self._matriz(sensor)
            mundo = pontos @ matriz[:, :3].T + matriz[:, 3]
            origens.append(np.tile(matriz[:2, 3], (len(pontos), 1)))
            finais.append(mundo[:, :2])
            detectou.append(acertos)

        origens = np.concatenate(origens)
        finais = np.concatenate(finais)
        detectou = np.concatenate(detectou)
        matriz_robo = self._matriz(self.robo)
        # Projeta os pontos no plano usando a orientação do robô.
        yaw = math.atan2(matriz_robo[1, 0], matriz_robo[0, 0])
        rotacao = np.array([
            [math.cos(yaw), -math.sin(yaw)],
            [math.sin(yaw), math.cos(yaw)],
        ])
        pontos_robo = (finais - matriz_robo[:2, 3]) @ rotacao
        return origens, finais, detectou, pontos_robo

    def comandar(self, v, w):
        """Converte v [m/s], w [rad/s] nas velocidades das duas rodas."""
        esquerda = (v - w * self.distancia_rodas / 2) / self.raio_roda
        direita = (v + w * self.distancia_rodas / 2) / self.raio_roda
        escala = max(1.0, abs(esquerda) / self.limite_roda,
                     abs(direita) / self.limite_roda)
        self.sim.setJointTargetVelocity(self.roda_esquerda, esquerda / escala)
        self.sim.setJointTargetVelocity(self.roda_direita, direita / escala)

    def encerrar(self):
        """Encerra a simulação somente depois que esta instância assumiu o controle."""
        if self.sim is None or not self._controlando:
            return
        try:
            if self.roda_esquerda is not None and self.roda_direita is not None:
                self.comandar(0.0, 0.0)
        finally:
            try:
                if self.sim.getSimulationState() != self.sim.simulation_stopped:
                    self.sim.stopSimulation()
            finally:
                try:
                    self.sim.setStepping(False)
                finally:
                    self._controlando = False
