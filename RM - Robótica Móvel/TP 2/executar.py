"""Teste local de um robô na cena do TP2 já aberta no CoppeliaSim."""
import csv
import hashlib
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image
from Agente1 import Agent, PotentialMap, VisibilityGraph, EXCLUDED_VERTEX_RADIUS

ROOT = Path(__file__).resolve().parent
INICIO = [-12.0, 12.0, math.pi]
OBJETIVOS = [[-3.0, 12.0], [12.0, -12.0], [-12.0, -12.0]]
LIMITE_REAL = 3000.0 # Limite de duração do teste, em segundos reais.

# A imagem escura representa ocupação, com valor um para o agente.
def ler_mapa():
    return (np.asarray(Image.open(ROOT/'assets/tp2mapa.png').convert('L')) < 128).astype(int)

# Conecta ao CoppeliaSim, com timeout de 5 segundos.
def conectar():
    from coppeliasim_zmqremoteapi_client import RemoteAPIClient
    import zmq
    cliente = RemoteAPIClient(host='127.0.0.1', port=23000)
    for option in (zmq.RCVTIMEO, zmq.SNDTIMEO):
        cliente.socket.setsockopt(option, 5000)
    cliente.socket.setsockopt(zmq.LINGER, 0)
    try:
        return cliente, cliente.require('sim')
    except Exception:
        cliente.socket.close()
        raise

# Usa os robôs existentes e importa o modelo somente quando faltar.
def preparar_robos(sim, configs, wheels, prazo):
    existentes = [h for h in sim.getObjectsInTree(sim.handle_scene, sim.handle_all, 0)
                  if sim.getObjectAlias(h) == 'PioneerP3DX']
    if not existentes:
        base = sim.loadModel(str(ROOT/'assets/pioneer_sensor.ttm'))
        sim.setObjectAlias(base, 'PioneerP3DX')
        # Preserva os scripts do laser e remove apenas o controle do modelo importado.
        for script in sim.getObjectsInTree(base, sim.object_script_type, 0):
            if sim.getObjectParent(script) == base and sim.getObjectAlias(script) == 'Script':
                sim.removeObjects([script])
        existentes.append(base)
    while len(existentes) < len(configs):
        prazo()
        clone = sim.copyPasteObjects([existentes[0]], 1)[0]
        sim.setObjectAlias(clone, 'PioneerP3DX')
        existentes.append(clone)
    handles, sensors = [], []
    for i, config in enumerate(configs):
        prazo()
        prefix = f'/PioneerP3DX[{i}]'
        robot = sim.getObject(prefix)
        pair = []
        wheels.append(pair)
        for side in ('left', 'right'):
            pair.append(sim.getObject(prefix+'/'+side+'Motor'))
        laser = [sim.getObject(prefix+'/fastHokuyo/sensor'+str(n)) for n in (1, 2)]
        handles.append(robot)
        sensors.extend(laser)
        position = sim.getObjectPosition(robot, sim.handle_world)
        sim.setObjectPosition(robot, [*config['start'][:2], position[2]], sim.handle_world)
        sim.setObjectOrientation(robot, [0., 0., config['start'][2]], sim.handle_world)
    selected = handles + [h for pair in wheels for h in pair] + sensors
    if len(set(selected)) != 5*len(configs) or min(selected) < 0:
        raise ValueError('Robôs, motores e lasers devem possuir handles exclusivos.')
    return handles


def avancar(sim):
    before = sim.getSimulationTime()
    sim.step()
    after = sim.getSimulationTime()
    if not math.isfinite(before) or not math.isfinite(after) or after <= before:
        raise RuntimeError("O relógio simulado não avançou após sim.step().")


def parar_rodas(sim, wheels):
    errors = []
    for pair in wheels:
        for handle in pair:
            try:
                sim.setJointTargetVelocity(handle, 0.)
            except Exception as error:
                errors.append(str(error))
    return errors


def plotar_planejadores(image, start, goal, folder):
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    mapa = PotentialMap(image)
    graph = VisibilityGraph(mapa)
    route = graph.route(start, goal)
    values = mapa.potential(goal)
    extent = (-15.029354207436398, 15.029354207436398)*2
    segments = [(graph.vertices[i], graph.vertices[j])
                for i, neighbors in enumerate(graph.edges) for j, _ in neighbors if i < j]
    figures = []
    for kind in ('grafo', 'wavefront', 'combinado'):
        fig, ax = plt.subplots(figsize=(8, 8))
        ax.imshow(image, cmap='gray_r', origin='upper', extent=extent)
        if kind != 'grafo':
            view = ax.imshow(np.ma.masked_invalid(values), origin='upper', extent=extent, cmap='viridis')
            fig.colorbar(view, ax=ax, label='Distância em células')
        if kind == 'grafo':
            ax.add_collection(LineCollection(segments, colors='steelblue', linewidths=.4))
        if kind != 'wavefront' and route is not None:
            ax.plot(route[:, 0], route[:, 1], 'r.-', label='Rota nominal')
        ax.scatter(*start, marker='o', color='green')
        ax.scatter(*goal, marker='*', color='red')
        ax.set(title=kind.capitalize(), xlabel='x [m]', ylabel='y [m]', aspect='equal')
        fig.tight_layout()
        fig.savefig(folder/(kind+'.png'), dpi=150)
        figures.append(fig)
    return figures


def plotar_resultados(image, configs, records, folder):
    import matplotlib.pyplot as plt
    figures = []
    colors = plt.get_cmap('tab10')
    fig, ax = plt.subplots(figsize=(9, 9))
    ax.imshow(image, cmap='gray_r', origin='upper', extent=(-15.029354207436398, 15.029354207436398)*2)
    for i, config in enumerate(configs):
        rows = [r for r in records if r['robot'] == i+1]
        color = colors(i % 10)
        if rows:
            ax.plot([r['x'] for r in rows], [r['y'] for r in rows], color=color, label=f'Robô {i+1}')
        ax.scatter(*config['start'][:2], color=color, marker='o')
        for j, goal in enumerate(config['goals']):
            ax.scatter(*goal, color=color, marker='*', s=90)
            ax.annotate(f'{i+1}.{j+1}', goal, xytext=(4, 4), textcoords='offset points')
    ax.set(xlabel='x [m]', ylabel='y [m]', title='Trajetórias medidas e metas', aspect='equal')
    if records:
        ax.legend()
    fig.tight_layout()
    fig.savefig(folder/'trajetorias.png', dpi=150)
    figures.append(fig)
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    for i in range(len(configs)):
        rows = [r for r in records if r['robot'] == i+1]
        if rows:
            times = [r['time_s'] for r in rows]
            axes[0].plot(times, [r['distance_m'] for r in rows], label=f'Robô {i+1}')
            axes[1].plot(times, [r['speed_m_s'] for r in rows], label=f'Robô {i+1}')
    axes[0].set(ylabel='Distância à meta ativa [m]')
    axes[1].set(ylabel='Velocidade linear [m/s]', xlabel='Tempo simulado [s]')
    if records:
        axes[0].legend()
    fig.tight_layout()
    fig.savefig(folder/'distancia_velocidade.png', dpi=150)
    figures.append(fig)
    return figures


def executar(configs, limite_real=LIMITE_REAL, nome='um_robo', mostrar=True):
    inicio_real = time.monotonic()
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
    folder = ROOT/'resultados'/('simples_'+nome+'_'+stamp)
    folder.mkdir(parents=True)
    image = ler_mapa()
    configs = json.loads(json.dumps(configs))
    source_dir = Path(__file__).resolve().parent
    source_hashes = {name: hashlib.sha256((source_dir/name).read_bytes()).hexdigest()
                     for name in ('Agente1.py', 'executar.py', 'executar_8_robos.py')}
    records, figures, wheels = [], [], []
    completed = [0]*len(configs)
    error, cleanup_errors = None, []
    cliente = sim = None
    started, stopped = False, False
    def prazo():
        if time.monotonic()-inicio_real >= limite_real:
            raise TimeoutError('Limite de tempo real atingido.')
    fields = ['time_s', 'robot', 'goal_index', 'x', 'y', 'yaw', 'distance_m',
              'speed_m_s', 'angular_speed_rad_s', 'returned_reached', 'mode']
    with (folder/'trajetoria.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        try:
            if not configs:
                raise ValueError('Informe pelo menos um robô.')
            mapa = PotentialMap(image)
            for config in configs:
                prazo()
                if len(config['goals']) != 3:
                    raise ValueError('Cada robô deve receber três metas explícitas.')
                previous = config['start'][:2]
                for goal in config['goals']:
                    prazo()
                    values = mapa.potential(goal)
                    cell = mapa.cell(previous)
                    if cell is None or not mapa.free(previous) or not np.isfinite(values[cell]):
                        raise ValueError('Partida ou meta sem ligação livre no mapa.')
                    previous = goal
            prazo()
            cliente, sim = conectar()
            if sim.getSimulationState() != sim.simulation_stopped:
                raise RuntimeError('Deixe a simulação parada antes de executar.')
            handles = preparar_robos(sim, configs, wheels, prazo)
            cleanup_errors.extend(parar_rodas(sim, wheels))
            if cleanup_errors:
                raise RuntimeError('Não foi possível parar os motores antes do teste.')
            if len(configs) == 1:
                figures.extend(plotar_planejadores(image, configs[0]['start'][:2], configs[0]['goals'][0], folder))
                if mostrar:
                    import matplotlib.pyplot as plt
                    plt.show(block=False)
                    plt.pause(.1)
            prazo()
            agents = [Agent(i+1) for i in range(len(configs))]
            handoff = [False]*len(configs)
            # Todos os agentes são comandados antes de um único passo físico.
            sim.setStepping(True)
            started = True
            sim.startSimulation()
            avancar(sim)  # Primeira leitura do laser após iniciar os sensores.
            inicio_sim = sim.getSimulationTime()
            while any(completed[i] < len(c['goals']) for i, c in enumerate(configs)):
                prazo()
                if sim.getSimulationState() == sim.simulation_stopped:
                    raise RuntimeError('A simulação parou antes de concluir as metas.')
                now = sim.getSimulationTime()-inicio_sim
                for i, agent in enumerate(agents):
                    prazo()
                    index = completed[i]
                    goal = configs[i]['goals'][index] if index < len(configs[i]['goals']) else None
                    # Uma atribuição vazia permite repetir uma meta consecutiva.
                    assignment = [] if handoff[i] or goal is None else [goal.copy()]
                    before_assignment = [point.copy() for point in assignment]
                    was_handoff = handoff[i]
                    result = agent.movement(sim, image, assignment)
                    if assignment != before_assignment:
                        raise RuntimeError('O agente alterou a lista recebida.')
                    if type(result) is not bool:
                        raise TypeError('movement deve retornar bool nativo.')
                    pose = sim.getObjectPosition(handles[i], sim.handle_world)
                    yaw = sim.getObjectOrientation(handles[i], sim.handle_world)[2]
                    linear, angular = sim.getObjectVelocity(handles[i])
                    distance = float(np.linalg.norm(np.asarray(goal)-pose[:2])) if goal is not None else None
                    speed = float(np.linalg.norm(linear[:2]))
                    row = dict(zip(fields, [now, i+1, index, pose[0], pose[1], yaw, distance,
                                            speed, abs(angular[2]), result, agent.info.get('mode', agent.info.get('status'))]))
                    # Salva cada leitura antes de verificar falhas ou aceitar chegada.
                    records.append(row)
                    writer.writerow(row)
                    stream.flush()
                    if not np.all(np.isfinite([*pose, yaw, *linear, *angular])):
                        raise ValueError('Pose ou velocidade não finita.')
                    if agent.info.get('status') == 'fault':
                        raise RuntimeError(f'Robô {i+1}: {agent.info.get("reason")}')
                    if result:
                        if goal is None or was_handoff or distance >= .06 or speed >= .03 or abs(angular[2]) >= .08:
                            raise RuntimeError('Chegada não confirmada pela pose e velocidades.')
                        completed[i] += 1
                        handoff[i] = True
                    elif was_handoff:
                        handoff[i] = False
                prazo()
                if any(completed[i] < len(c['goals']) for i, c in enumerate(configs)):
                    avancar(sim)
        except (Exception, KeyboardInterrupt) as failure:
            error = str(failure) or type(failure).__name__
            print('Teste interrompido:', error)
        finally:
            # Parada também ocorre quando o usuário interrompe o teste.
            if sim is not None:
                cleanup_errors.extend(parar_rodas(sim, wheels))
                if started:
                    try:
                        sim.stopSimulation()
                        end = time.monotonic()+5
                        while sim.getSimulationState() != sim.simulation_stopped and time.monotonic() < end:
                            time.sleep(.05)
                        stopped = sim.getSimulationState() == sim.simulation_stopped
                        if not stopped:
                            cleanup_errors.append('Parada da simulação não confirmada.')
                    except Exception as failure:
                        cleanup_errors.append(str(failure))
                    try:
                        sim.setStepping(False)
                    except Exception as failure:
                        cleanup_errors.append(str(failure))
                else:
                    try:
                        stopped = sim.getSimulationState() == sim.simulation_stopped
                    except Exception as failure:
                        cleanup_errors.append(str(failure))
            if cliente is not None:
                try:
                    cliente.socket.close()
                except Exception as failure:
                    cleanup_errors.append(str(failure))
    summary = {'source_sha256': source_hashes, 'excluded_vertex_radius_m': EXCLUDED_VERTEX_RADIUS,
               'configuration': configs, 'completed_goals': completed,
               'completed': all(completed[i] == len(c['goals']) for i, c in enumerate(configs)) and error is None and not cleanup_errors and stopped,
               'error': error, 'cleanup_errors': cleanup_errors, 'wall_seconds': time.monotonic()-inicio_real,
               'wall_limit_seconds': limite_real, 'simulation_stopped': stopped}
    (folder/'resumo.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n')
    # Os gráficos finais só são exibidos depois da parada confirmada.
    figures.extend(plotar_resultados(image, configs, records, folder))
    print('Resultados:', folder)
    import matplotlib.pyplot as plt
    if mostrar and stopped:
        plt.show()
    for figure in figures:
        plt.close(figure)
    return folder


if __name__ == '__main__':
    executar([{'start': INICIO, 'goals': OBJETIVOS}])
