"""
Requerimentos numpy matplotlib coppeliasim-zmqremoteapi-client cbor2 pyzmq

como executar:
    1. Abrir `tp1.ttt` no CoppeliaSim e deixar a simulação PARADA.
    2. python tp1.py

As figuras são salvas em ./saidas
"""

import os
import time

import numpy as np
import matplotlib.pyplot as plt
from coppeliasim_zmqremoteapi_client import RemoteAPIClient

# Representação dos objetos, caminhos e parâmetros do Pioneer 3DX (R)

FRAMES = {
    'W': '/world_dummy',             # mundo (origem global)
    'R': '/PioneerP3DX/dummy',       # Pioneer 3DX
    'N': '/NAO/dummy',               # robô NAO
    'U': '/Quadcopter[1]/dummy',     # drone 1 - Que está no ar
    'D': '/Quadcopter[0]/dummy',     # drone 2
    'T': '/customizableTable/dummy', # mesa
    'P': '/indoorPlant/dummy',       # planta
    'S': '/sofa/dummy',              # sofá
    'B': '/Bill/dummy',              # pessoa
    'C': '/cupboard/dummy',          # armário
}

# Partes do Pioneer 3DX e do sensor Hokuyo URG 04LX UG01
ROBO = '/PioneerP3DX'
RODA_ESQ = '/PioneerP3DX/leftMotor'
RODA_DIR = '/PioneerP3DX/rightMotor'
LASER = '/PioneerP3DX/fastHokuyo'

# Parâmetros do Pioneer 3DX em METROS
L = 0.331    # distância entre as rodas
r = 0.09751  # raio da roda


# Funções auxiliares compartilhadas entre os itens do enunciado.

# Função auxiliar que salva a figura em /saidas
def salvar_figura(fig, nome, fechar=True):
    os.makedirs('saidas', exist_ok=True)
    fig.savefig(os.path.join('saidas', nome + '.png'), dpi=150, bbox_inches='tight')
    if fechar:
        plt.close(fig)

# Matriz de rotação em torno do eixo z, theta -> radianos
def Rz(theta):
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s, 0.0],
                      [s, c, 0.0],
                      [0.0, 0.0, 1.0]])

# Monta a transformação homogênea 4x4 a partir da rotação R (3x3) e da translação p (3,).
def transf_homogenea(R, p):
    return np.vstack((np.column_stack((R, p)), np.array([0.0, 0.0, 0.0, 1.0])))

# Inversa de uma transformação homogênea.
def inversa(T):
    R, p = T[:3, :3], T[:3, 3]
    return transf_homogenea(R.T, -R.T @ p)

# Converte a matriz 3x4 devolvida pelo Coppelia em uma 4x4.
def matriz_da_api(m12):
    return np.vstack((np.array(m12, dtype=float).reshape(3, 4), [0.0, 0.0, 0.0, 1.0]))

# Desenha os eixos x e y do referencial T no plano.
def plot_frame(ax, T, nome='', tamanho=0.35, cores=('r', 'g')):
    p = T[:3, 3]
    eixo_x = tamanho * T[:3, 0]
    eixo_y = tamanho * T[:3, 1]
    ax.quiver(p[0], p[1], eixo_x[0], eixo_x[1], color=cores[0],
              angles='xy', scale_units='xy', scale=1)
    ax.quiver(p[0], p[1], eixo_y[0], eixo_y[1], color=cores[1],
              angles='xy', scale_units='xy', scale=1)
    if nome:
        ax.annotate(nome, (p[0], p[1]), textcoords='offset points',
                    xytext=(6, 6), fontsize=10, weight='bold')


# ---------------------------------


# Item 3 - elementos da cena no referencial local do robô

#Lê a pose (posição + yaw) de um objeto no referencial do mundo.
def pose_global(sim, caminho):
    handle = sim.getObject(caminho)
    p = np.array(sim.getObjectPosition(handle, sim.handle_world))
    yaw = sim.getObjectOrientation(handle, sim.handle_world)[2]
    return p, yaw

# Transformação homogênea que leva do referencial do objeto para o mundo (T_WX).
def T_global(sim, caminho):
    p, yaw = pose_global(sim, caminho)
    return transf_homogenea(Rz(yaw), p)

# Configuração do robô no referencial global: q = [x, y, theta].
def configuracao_robo(sim):
    p, yaw = pose_global(sim, FRAMES['R'])
    return np.array([p[0], p[1], yaw])

#Reescreve as transformações globais no referencial local do robô.
def no_referencial_do_robo(T_globais, q):
    T_WR = transf_homogenea(Rz(q[2]), np.array([q[0], q[1], 0.0]))
    T_RW = inversa(T_WR)
    return {rotulo: T_RW @ T_WX for rotulo, T_WX in T_globais.items()}

#Plota os referenciais e os vetores de posição no referencial local do robô.
def plotar_no_referencial_do_robo(T_locais, titulo, nome_arquivo):
    fig, ax = plt.subplots(figsize=(7, 7), dpi=110)

    plot_frame(ax, np.eye(4), 'R', tamanho=0.5)

    for rotulo, T in T_locais.items():
        if rotulo == 'R':
            continue
        p = T[:3, 3]
        ax.quiver(0, 0, p[0], p[1], color='darkorange',
                  angles='xy', scale_units='xy', scale=1, width=0.004)
        plot_frame(ax, T, rotulo)

    limite = 1.15 * max(np.linalg.norm(T[:2, 3]) for T in T_locais.values())
    ax.set_title(titulo)
    ax.set_xlabel('x [m]')
    ax.set_ylabel('y [m]')
    ax.grid(True, linestyle=':')
    ax.set_aspect('equal')
    ax.axis((-limite, limite, -limite, limite))
    salvar_figura(fig, nome_arquivo)

# Executa o item 3: matrizes T_RX de todos os elementos e plot no referencial do robô.
def item3(sim):
    T_globais = {rotulo: T_global(sim, caminho) for rotulo, caminho in FRAMES.items()}
    q = configuracao_robo(sim)
    T_locais = no_referencial_do_robo(T_globais, q)

    print(f'  q = [x = {q[0]:.3f} m, y = {q[1]:.3f} m, theta = {np.rad2deg(q[2]) + 0.0:.1f} deg]')
    print(f"  {'':6s}{'x [m]':>9s}{'y [m]':>9s}{'z [m]':>9s}{'yaw [deg]':>11s}{'dist [m]':>10s}")
    for rotulo, T in T_locais.items():
        if rotulo == 'R':
            continue
        x, y, z = T[:3, 3] + 0.0
        yaw = np.rad2deg(np.arctan2(T[1, 0], T[0, 0])) + 0.0
        print(f'  T_R{rotulo:<3s}{x:9.3f}{y:9.3f}{z:9.3f}{yaw:11.1f}{np.hypot(x, y):10.3f}')

    # Matrizes de transformação homogênea pedidas pelo enunciado
    for rotulo, T in T_locais.items():
        if rotulo == 'R':
            continue
        print(f'\n  T_R{rotulo} =')
        print('  ' + np.array2string(T + 0.0, precision=3,
                                     suppress_small=True).replace('\n', '\n  '))

    plotar_no_referencial_do_robo(
        T_locais, 'Item 3 - elementos da cena no referencial local do robô', 'item3')
    return T_globais


# ---------------------------------


# Item 4 - verificação em outras configurações do robô

#Reposiciona o robô na cena rodando em z.
def mover_robo(sim, x, y, theta):
    handle = sim.getObject(ROBO)
    z = sim.getObjectPosition(handle, sim.handle_world)[2]
    sim.setObjectPosition(handle, [x, y, z], sim.handle_world)
    sim.setObjectOrientation(handle, [0.0, 0.0, theta], sim.handle_world)

# Move o robô, relê a configuração pela API e refaz o cálculo do item 3.
def analisar_configuracao(sim, T_globais, x, y, theta, descricao, nome_arquivo):
    mover_robo(sim, x, y, theta)
    q = configuracao_robo(sim)
    T_locais = no_referencial_do_robo(T_globais, q)

    # Conferência: armário a 0 deg de frente, -90 de lado, 180 de costas
    x_C, y_C = T_locais['C'][:2, 3]
    print(f'  {descricao}')
    print(f'    q = [x = {q[0]:.3f} m, y = {q[1]:.3f} m, theta = {np.rad2deg(q[2]) + 0.0:.1f} deg]')
    print(f'    armário visto do robô: {np.rad2deg(np.arctan2(y_C, x_C)) + 0.0:+.1f} deg, '
          f'a {np.hypot(x_C, y_C):.3f} m')

    plotar_no_referencial_do_robo(T_locais, f'Item 4 - {descricao}', nome_arquivo)

# Executa o item 4
def item4(sim, T_globais):
    handle_robo = sim.getObject(ROBO)
    pose_original = (sim.getObjectPosition(handle_robo, sim.handle_world),
                      sim.getObjectOrientation(handle_robo, sim.handle_world))

    x_C, y_C = T_globais['C'][:2, 3]

    configuracoes = [
        (-1.00, -0.80, 0, 'de frente para o armário'),
        (-1.25, 0.90, 90, 'de lado para o armário'),
        (1.20, -0.40, 180, 'de costas para o armário'),
    ]

    for i, (x, y, desvio, descricao) in enumerate(configuracoes, start=1):
        # Aponta o robô para o armário e soma o desvio desejado, normalizando
        # o ângulo para o intervalo (-180, 180]
        alvo = np.arctan2(y_C - y, x_C - x) + np.deg2rad(desvio)
        theta = np.arctan2(np.sin(alvo), np.cos(alvo))
        analisar_configuracao(sim, T_globais, x, y, theta, descricao, f'item4_{i}')

    # Devolve o robô à pose original para não alterar a cena entregue
    sim.setObjectPosition(handle_robo, pose_original[0], sim.handle_world)
    sim.setObjectOrientation(handle_robo, pose_original[1], sim.handle_world)

    return handle_robo, pose_original, configuracoes, x_C, y_C


# ---------------------------------


# Item 5 - leituras do laser no referencial global

#Interface para o laser Hokuyo simulado no CoppeliaSim.
class HokuyoSensorSim:
    _vision_sensor_name_template = '{}/sensor{}'

    _angle_min = np.deg2rad(-120)
    _angle_increment = np.deg2rad(240 / 684)   # 240 graus, 684 pontos

    def __init__(self, sim, base_name, is_range_data=False):
        self._sim = sim
        self._is_range_data = is_range_data
        self._base_obj = sim.getObject(base_name)
        self._vision_sensors_obj = [
            sim.getObject(self._vision_sensor_name_template.format(base_name, 1)),
            sim.getObject(self._vision_sensor_name_template.format(base_name, 2)),
        ]

    def getSensorData(self):
        sim = self._sim
        angle = self._angle_min
        sensor_data = []

        # Pose do objeto-base (o laser), lida uma única vez por varredura 
        T_base_inv = inversa(matriz_da_api(sim.getObjectMatrix(self._base_obj)))

        for vision_sensor in self._vision_sensors_obj:
            leitura = sim.readVisionSensor(vision_sensor)

            if not isinstance(leitura, (tuple, list)) or len(leitura) != 3:
                continue

            _, _, u = leitura
            if u:
                # Transformação sensor de visão -> laser
                T_sensor = matriz_da_api(sim.getObjectMatrix(vision_sensor))
                R_t = (T_base_inv @ T_sensor)[:3, :]   # 3x4: sensor de visão -> laser
                R, t = R_t[:, :3], R_t[:, 3]

                n_pts = int(u[1]) * int(u[0])
                if n_pts:
                    # Pacote da API: [nCols, nLinhas, (x, y, z, distância) x n_pts]
                    bloco = np.array(u[2:2 + 4 * n_pts], dtype=float).reshape(n_pts, 4)

                    if self._is_range_data:
                        angulos = angle + self._angle_increment * np.arange(1, n_pts + 1)
                        sensor_data.extend(np.column_stack((angulos, bloco[:, 3])).tolist())
                    else:
                        pontos = bloco[:, :3] @ R.T + t
                        sensor_data.extend(pontos.tolist())

                    angle += self._angle_increment * n_pts

        return np.array(sensor_data)

# Transformação laser -> robô, para reproduzir a pose global do laser a partir da pose global do robô.
def T_laser_robo(sim, caminho_laser=LASER):
    T_WL = matriz_da_api(sim.getObjectMatrix(sim.getObject(caminho_laser), sim.handle_world))
    q = configuracao_robo(sim)
    T_WR = transf_homogenea(Rz(q[2]), np.array([q[0], q[1], 0.0]))
    return inversa(T_WR) @ T_WL


# Para a simulação e espera a parada, porque stopSimulation é assíncrono.
def parar_simulacao(sim, espera_max=10.0):
    if sim.getSimulationState() != sim.simulation_stopped:
        sim.stopSimulation()
    inicio = time.time()
    while (sim.getSimulationState() != sim.simulation_stopped
           and time.time() - inicio < espera_max):
        time.sleep(0.05)


# Posiciona o robô e lê o laser; a simulação precisa estar rodando para o sensor produzir dados, mas o reposicionamento precisa ser com ela parada.
def ler_laser(sim, laser, x, y, theta, passos=5):
    parar_simulacao(sim)
    mover_robo(sim, x, y, theta)

    sim.setStepping(True)
    sim.startSimulation()
    for _ in range(passos):
        sim.step()

    q = configuracao_robo(sim)
    pontos_L = laser.getSensorData()

    parar_simulacao(sim)
    return q, pontos_L


# Leva as leituras do laser para o referencial global; descarta pontos no alcance máximo (nada detectado, não um obstáculo).
def pontos_no_mundo(pontos_L, T_RL, q, alcance_max=5.0):
    if len(pontos_L) == 0:
        return np.empty((0, 3))

    p = np.asarray(pontos_L, dtype=float)
    p = p[(alcance_max - np.linalg.norm(p, axis=1)) > 0.1]

    T_WR = transf_homogenea(Rz(q[2]), np.array([q[0], q[1], 0.0]))
    homogeneos = np.hstack((p, np.ones((len(p), 1))))          # N x 4
    return (T_WR @ T_RL @ homogeneos.T).T[:, :3]


# Plota as leituras do laser no referencial global, junto da cena e do robô.
def plotar_laser_global(pontos_W, q, T_globais, titulo, nome_arquivo, limite=2.6):
    fig = plt.figure(figsize=(7, 7), dpi=110)
    ax = fig.add_subplot(111, aspect='equal')

    for rotulo, T in T_globais.items():
        if rotulo in ('R', 'W'):
            continue
        plot_frame(ax, T, rotulo, tamanho=0.22)

    if len(pontos_W):
        ax.plot(pontos_W[:, 0], pontos_W[:, 1], '.', color='tab:blue',
                markersize=3, label='leituras do laser')

    T_WR = transf_homogenea(Rz(q[2]), np.array([q[0], q[1], 0.0]))
    plot_frame(ax, T_WR, 'R', tamanho=0.45)
    ax.plot(q[0], q[1], 'k>', markersize=9)

    ax.set_title(titulo)
    ax.set_xlabel('x [m]')
    ax.set_ylabel('y [m]')
    ax.grid(True, linestyle=':')
    ax.set_xlim([-limite, limite])
    ax.set_ylim([-limite, limite])
    ax.legend(loc='upper right', fontsize=8)
    salvar_figura(fig, nome_arquivo)


# Executa o item 5: leituras do laser no referencial global, nas mesmas três configurações do item 4.
def item5(sim, T_globais, handle_robo, pose_original, configuracoes, x_C, y_C):
    laser = HokuyoSensorSim(sim, LASER, is_range_data=False)

    # ^R_L T: constante, porque o laser é rígido em relação ao robô
    T_RL = T_laser_robo(sim)
    print('  ^R_L T (laser -> robô) =')
    print('  ' + np.array2string(T_RL + 0.0, precision=3,
                                 suppress_small=True).replace('\n', '\n  '))

    for i, (x, y, desvio, descricao) in enumerate(configuracoes, start=1):
        alvo = np.arctan2(y_C - y, x_C - x) + np.deg2rad(desvio)
        theta = np.arctan2(np.sin(alvo), np.cos(alvo))

        q, pontos_L = ler_laser(sim, laser, x, y, theta)
        pontos_W = pontos_no_mundo(pontos_L, T_RL, q)
        print(f'  {descricao}: q = [{q[0]:.3f} m, {q[1]:.3f} m, '
              f'{np.rad2deg(q[2]) + 0.0:.1f} deg] - '
              f'{len(pontos_L)} feixes, {len(pontos_W)} pontos válidos')
        plotar_laser_global(pontos_W, q, T_globais, f'Item 5 - {descricao}', f'item5_{i}')

    # Devolve o robô à pose original
    parar_simulacao(sim)
    sim.setObjectPosition(handle_robo, pose_original[0], sim.handle_world)
    sim.setObjectOrientation(handle_robo, pose_original[1], sim.handle_world)

    return laser, T_RL


# ---------------------------------


# Item 6 - navegação com plot incremental

# Desvio de obstáculo reativo. Cada setor é medido pela menor distância numa janela angular.
def escolher_velocidade(pontos_L, limiar=0.6, sentido=0, v_max=0.5,
                        w_max=np.deg2rad(35), meia_janela=np.deg2rad(25),
                        fator_retomada=1.6):
    pontos_L = np.asarray(pontos_L)
    if pontos_L.ndim != 2 or len(pontos_L) == 0:
        return 0.0, w_max, 1  # sem leitura válida neste passo: gira no lugar

    angulos = np.arctan2(pontos_L[:, 1], pontos_L[:, 0])
    dist = np.linalg.norm(pontos_L[:, :2], axis=1)

    def menor_distancia(centro):
        janela = np.abs(normalizar_angulo(angulos - centro)) <= meia_janela
        return dist[janela].min() if np.any(janela) else np.inf

    frente = menor_distancia(0.0)
    direita = menor_distancia(np.deg2rad(-60))
    esquerda = menor_distancia(np.deg2rad(+60))

    # Histerese: retoma a marcha só com folga maior que a que o fez parar
    livre = limiar * fator_retomada if sentido else limiar

    if frente > livre:
        return v_max, 0.0, 0

    # Lado do giro escolhido uma vez e mantido até a frente liberar
    if sentido == 0:
        sentido = 1 if esquerda >= direita else -1
    return 0.0, sentido * w_max, sentido


# Velocidades das rodas (esquerda, direita) para (v, w) desejados: wl = v/r - wL/(2r), wr = v/r + wL/(2r).
def cinematica_inversa(v, w, L=L, r=r):
    wl = v / r - (w * L) / (2.0 * r)
    wr = v / r + (w * L) / (2.0 * r)
    return wl, wr


# Normaliza um ângulo para o intervalo [-pi, pi)
def normalizar_angulo(angulo):
    return np.mod(angulo + np.pi, 2 * np.pi) - np.pi


# Velocidades (v, w) do robô a partir das velocidades das rodas
def cinematica_direta(wl, wr, L=L, r=r):
    v = r * (wr + wl) / 2.0
    w = r * (wr - wl) / L
    return v, w


# Um passo de integração da cinemática direta: estima a próxima configuração a partir de (v, w) e dt, sem consultar o simulador.
def integrar_cinematica_direta(q, v, w, dt):
    x, y, theta = q
    return np.array([x + v * np.cos(theta) * dt,
                      y + v * np.sin(theta) * dt,
                      normalizar_angulo(theta + w * dt)])


# Cria a figura do plot incremental e devolve os artistas atualizados a cada passo
def preparar_plot_incremental(T_globais, limite=2.6):
    plt.ion()
    fig = plt.figure(figsize=(8, 8), dpi=110)
    ax = fig.add_subplot(111, aspect='equal')

    for rotulo, T in T_globais.items():
        if rotulo in ('R', 'W'):
            continue
        plot_frame(ax, T, rotulo, tamanho=0.2)

    (pontos,) = ax.plot([], [], '.', color='tab:blue', markersize=2, alpha=0.4,
                        label='leituras do laser (acumuladas)')
    (caminho,) = ax.plot([], [], 'k--', linewidth=1.5, label='trajetória (pose real, API)')
    (estim,) = ax.plot([], [], ':', color='tab:red', linewidth=1.2,
                       label='odometria (cinemática direta das rodas)')
    (robo,) = ax.plot([], [], 'k>', markersize=9)

    ax.set_title('Item 6 - trajetória e mapa no referencial global (em construção)')
    ax.set_xlabel('x [m]')
    ax.set_ylabel('y [m]')
    ax.grid(True, linestyle=':')
    ax.set_xlim([-limite, limite])
    ax.set_ylim([-limite, limite])
    ax.legend(loc='upper right', fontsize=8)
    return fig, (pontos, caminho, estim, robo)


# Atualiza a figura do plot incremental com o acumulado até agora
def atualizar_plot_incremental(fig, artistas, trajetoria, estimativa, mapa):
    pontos, caminho, estim, robo = artistas

    if mapa:
        nuvem = np.vstack(mapa)
        pontos.set_data(nuvem[:, 0], nuvem[:, 1])

    traj = np.array(trajetoria)
    caminho.set_data(traj[:, 0], traj[:, 1])
    robo.set_data([traj[-1, 0]], [traj[-1, 1]])

    est = np.array(estimativa)
    estim.set_data(est[:, 0], est[:, 1])

    fig.canvas.draw_idle()
    try:
        fig.canvas.flush_events()
    except Exception:
        # Backend não interativo, a figura final ainda é salva em disco
        pass


# Navegação reativa em modo stepping, com plot incremental e snapshots parciais.
def navegar_e_mapear(sim, laser, T_RL, T_globais, pose_original, tempo_max=60.0,
                      limiar=1.0, passos_por_iteracao=4, snapshots=(0.33, 0.66)):
    l_wheel = sim.getObject(RODA_ESQ)
    r_wheel = sim.getObject(RODA_DIR)

    # Reposiciona o robô com a simulação parada e só então inicia.
    parar_simulacao(sim)
    x0, y0 = pose_original[0][:2]
    mover_robo(sim, x0, y0, pose_original[1][2])

    sim.setStepping(True)
    sim.startSimulation()
    sim.step()

    # Uma decisão de controle a cada passos_por_iteracao passos de simulação
    dt_sim = sim.getSimulationTimeStep()
    fig, artistas = preparar_plot_incremental(T_globais)

    trajetoria, estimativa, mapa = [], [], []
    q_est = None
    sentido = 0        # sentido do giro em curso (+1 esquerda, -1 direita)
    pendentes = list(snapshots)
    n_snapshot = 0

    try:
        while (t := sim.getSimulationTime()) < tempo_max:
            q = configuracao_robo(sim)
            if q_est is None:
                q_est = q.copy()   # a estimativa parte da pose real

            pontos_L = laser.getSensorData()
            pontos_W = pontos_no_mundo(pontos_L, T_RL, q)

            trajetoria.append(q)
            estimativa.append(q_est)
            mapa.append(pontos_W)

            v, w, sentido = escolher_velocidade(pontos_L, limiar=limiar,
                                                sentido=sentido)
            wl, wr = cinematica_inversa(v, w)
            sim.setJointTargetVelocity(l_wheel, wl)
            sim.setJointTargetVelocity(r_wheel, wr)

            atualizar_plot_incremental(fig, artistas, trajetoria, estimativa, mapa)

            # Snapshots parciais do gráfico em construção
            if pendentes and t >= pendentes[0] * tempo_max:
                pendentes.pop(0)
                n_snapshot += 1
                salvar_figura(fig, f'item6_parcial_{n_snapshot}', fechar=False)

            # Odometria: integra as velocidades medidas nas rodas a cada passo
            for _ in range(passos_por_iteracao):
                sim.step()
                v_odo, w_odo = cinematica_direta(sim.getJointVelocity(l_wheel),
                                                 sim.getJointVelocity(r_wheel))
                q_est = integrar_cinematica_direta(q_est, v_odo, w_odo, dt_sim)
    finally:
        # Sempre executa, mesmo se o laço acima lançar uma exceção: para as
        # rodas e para a simulação de verdade.
        sim.setJointTargetVelocity(l_wheel, 0.0)
        sim.setJointTargetVelocity(r_wheel, 0.0)
        parar_simulacao(sim)
        plt.close(fig)
        plt.ioff()

    return (np.array(trajetoria), np.array(estimativa),
            np.vstack(mapa) if mapa else np.empty((0, 3)))


# Plota, num único gráfico global: a cena, a nuvem de pontos do laser acumulada e a trajetória do robô (real e estimada).
def plotar_navegacao(trajetoria, estimativa, mapa, T_globais,
                      titulo='Item 6 - trajetória e mapa no referencial global',
                      nome_arquivo='item6', limite=2.6):
    fig = plt.figure(figsize=(8, 8), dpi=110)
    ax = fig.add_subplot(111, aspect='equal')

    for rotulo, T in T_globais.items():
        if rotulo in ('R', 'W'):
            continue
        plot_frame(ax, T, rotulo, tamanho=0.2)

    if len(mapa):
        ax.plot(mapa[:, 0], mapa[:, 1], '.', color='tab:blue', markersize=2,
                alpha=0.4, label='leituras do laser (acumuladas)')

    ax.plot(trajetoria[:, 0], trajetoria[:, 1], 'k--', linewidth=1.5,
            label='trajetória (pose real, API)')
    ax.plot(estimativa[:, 0], estimativa[:, 1], ':', color='tab:red', linewidth=1.2,
            label='odometria (cinemática direta das rodas)')
    ax.plot(trajetoria[0, 0], trajetoria[0, 1], 'go', markersize=9, label='início')
    ax.plot(trajetoria[-1, 0], trajetoria[-1, 1], 'rs', markersize=9, label='fim')

    ax.set_title(titulo)
    ax.set_xlabel('x [m]')
    ax.set_ylabel('y [m]')
    ax.grid(True, linestyle=':')
    ax.set_xlim([-limite, limite])
    ax.set_ylim([-limite, limite])
    ax.legend(loc='upper right', fontsize=8)
    salvar_figura(fig, nome_arquivo)


# Executa o item 6: navegação reativa, com plot incremental do caminho e do mapa.
def item6(sim, laser, T_RL, T_globais, handle_robo, pose_original, tempo_max=60.0):
    trajetoria, estimativa, mapa = navegar_e_mapear(
        sim, laser, T_RL, T_globais, pose_original, tempo_max=tempo_max, limiar=0.6)

    # Compara a pose real (API) com a estimada por odometria
    erro = np.linalg.norm(trajetoria[-1, :2] - estimativa[-1, :2])
    percorrido = np.sum(np.linalg.norm(np.diff(trajetoria[:, :2], axis=0), axis=1))
    print(f'  {len(trajetoria)} passos, {percorrido:.2f} m percorridos, '
          f'{len(mapa)} pontos de laser acumulados')
    erro_medio = np.mean(np.linalg.norm(trajetoria[:, :2] - estimativa[:, :2], axis=1))
    print(f'  pose final real     : x={trajetoria[-1, 0]:+.3f} y={trajetoria[-1, 1]:+.3f} '
          f'theta={np.rad2deg(normalizar_angulo(trajetoria[-1, 2])) + 0.0:+.1f} deg')
    print(f'  pose final odometria: x={estimativa[-1, 0]:+.3f} y={estimativa[-1, 1]:+.3f} '
          f'theta={np.rad2deg(normalizar_angulo(estimativa[-1, 2])) + 0.0:+.1f} deg')
    print(f'  erro da odometria: {erro:.3f} m no fim, {erro_medio:.3f} m em média '
          f'ao longo dos {percorrido:.2f} m percorridos')

    plotar_navegacao(trajetoria, estimativa, mapa, T_globais)

    # Devolve o robô à pose original, para não alterar a cena entregue
    parar_simulacao(sim)
    sim.setObjectPosition(handle_robo, pose_original[0], sim.handle_world)
    sim.setObjectOrientation(handle_robo, pose_original[1], sim.handle_world)


# ---------------------------------


# Execução

# Conecta ao simulador e executa os itens 3 a 6 em sequência.
def main():
    sim = RemoteAPIClient().require('sim')

    print('Processando Item 3')
    T_globais = item3(sim)

    print('Processando Item 4')
    handle_robo, pose_original, configuracoes, x_C, y_C = item4(sim, T_globais)

    print('Processando Item 5')
    laser, T_RL = item5(sim, T_globais, handle_robo, pose_original, configuracoes, x_C, y_C)

    print('Processando Item 6')
    item6(sim, laser, T_RL, T_globais, handle_robo, pose_original)

    print('Terminado, imagens salvas em ./saidas')


if __name__ == '__main__':
    main()
