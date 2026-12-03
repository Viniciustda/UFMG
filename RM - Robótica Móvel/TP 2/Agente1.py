from collections import deque
import heapq
import math
import numpy as np

# Escala medida na cena. Máscara recebida: 1 ocupado e 0 livre.
MAP_MIN = -15.029354207436398
MAP_SIZE = 30.058708414872797
RADIUS = 0.34 # Raio do robô, em metros.
MARGIN = 0.12 # Margem adicional para obstáculos, em metros.
CELL = 0.10 # Tamanho da célula da grade, em metros.
MAX_V = 0.22
MAX_W = 0.8
SPEED_WINDOW = 10.0 # Janela da velocidade média, em segundos.
MIN_AVERAGE_SPEED = .13 # Limiar de velocidade para replanejar, em m/s.
EXCLUDED_VERTEX_RADIUS = 5.0 # Raio de exclusão de vértices, em metros.
OTHER_EXTENSION = .37 # Extensão dos retornos residuais, em metros.
AXLE_OFFSET = .04451243951915007  # Origem atrás do eixo das rodas.


def angle(value):
    return math.atan2(math.sin(value), math.cos(value))



# Grade de obstáculos inflados e distâncias wavefront até o objetivo.
class PotentialMap:
    def __init__(self, image):
        raw = np.asarray(image)
        if raw.ndim == 3:
            if raw.shape[2] not in (3, 4) or not np.all(raw[..., :3] == raw[..., :1]):
                raise ValueError("A máscara RGB deve ter canais iguais.")
            if raw.shape[2] == 4 and not np.all(raw[..., 3] == 1):
                raise ValueError("Alpha deve ser 1.")
            raw = raw[..., 0]
        if raw.ndim != 2 or not raw.size or not np.all((raw == 0) | (raw == 1)):
            raise ValueError("Use uma máscara binária de ocupação.")
        self.raw = raw.astype(bool)
        self.n = math.ceil(MAP_SIZE / CELL)
        self.step = MAP_SIZE / self.n
        self.occupied = np.zeros((self.n, self.n), dtype=bool)
        for row in range(self.n):
            a, b = math.floor(row * raw.shape[0] / self.n), math.ceil((row + 1) * raw.shape[0] / self.n)
            for col in range(self.n):
                c, d = math.floor(col * raw.shape[1] / self.n), math.ceil((col + 1) * raw.shape[1] / self.n)
                self.occupied[row, col] = self.raw[a:b, c:d].any()
        self.blocked = self.occupied.copy()
        radius = RADIUS + MARGIN
        reach = math.ceil(radius / self.step) + 1
        for dr in range(-reach, reach + 1):
            for dc in range(-reach, reach + 1):
                if math.hypot(max(abs(dr)-1, 0), max(abs(dc)-1, 0)) * self.step > radius:
                    continue
                r0, r1 = max(0, dr), min(self.n, self.n + dr)
                c0, c1 = max(0, dc), min(self.n, self.n + dc)
                self.blocked[r0:r1, c0:c1] |= self.occupied[r0-dr:r1-dr, c0-dc:c1-dc]
        self.blocked[:reach] = self.blocked[-reach:] = True
        self.blocked[:, :reach] = self.blocked[:, -reach:] = True

    def cell(self, point):
        x, y = point
        if not (MAP_MIN <= x < MAP_MIN + MAP_SIZE and MAP_MIN < y <= MAP_MIN + MAP_SIZE):
            return None
        return (int((MAP_MIN + MAP_SIZE - y) / self.step), int((x - MAP_MIN) / self.step))

    def world(self, cell):
        row, col = cell
        return np.array((MAP_MIN + (col + .5) * self.step,
                         MAP_MIN + MAP_SIZE - (row + .5) * self.step))

    def free(self, point):
        cell = self.cell(point)
        return cell is not None and not self.blocked[cell]

    def segment_free(self, a, b):
        a, b = np.asarray(a), np.asarray(b)
        if not self.free(a) or not self.free(b):
            return False
        delta = b - a
        times = [0., 1.]
        # Verifica cruzamentos da grade e o interior de cada trecho.
        for axis in (0, 1):
            if delta[axis] != 0:
                lo, hi = sorted((a[axis], b[axis]))
                first = math.floor((lo - MAP_MIN) / self.step) + 1
                last = math.ceil((hi - MAP_MIN) / self.step)
                for index in range(first, last):
                    times.append((MAP_MIN + index*self.step - a[axis]) / delta[axis])
        times = sorted(set(times))
        samples = times + [(x+y)/2 for x, y in zip(times, times[1:])]
        for t in samples:
            point = a + t*delta
            for dx in (-1e-9, 0., 1e-9):
                for dy in (-1e-9, 0., 1e-9):
                    if not self.free(point + (dx, dy)):
                        return False
        return True

    def disk_free(self, point, radius):
        # O disco adicional precisa caber fora de todos os retângulos bloqueados.
        point = np.asarray(point)
        lower, upper = MAP_MIN, MAP_MIN + MAP_SIZE
        if np.any(point-radius <= lower) or np.any(point+radius >= upper):
            return False
        col0 = max(0, math.floor((point[0]-radius-lower)/self.step)-1)
        col1 = min(self.n, math.floor((point[0]+radius-lower)/self.step)+2)
        row0 = max(0, math.floor((upper-point[1]-radius)/self.step)-1)
        row1 = min(self.n, math.floor((upper-point[1]+radius)/self.step)+2)
        for row in range(row0, row1):
            for col in range(col0, col1):
                if self.blocked[row, col]:
                    lo = np.array((lower+col*self.step, upper-(row+1)*self.step))
                    hi = lo + self.step
                    gap = np.maximum(np.maximum(lo-point, point-hi), 0.)
                    if np.linalg.norm(gap) <= radius + 1e-12:
                        return False
        return True


    def neighbors(self, cell):
        row, col = cell
        for dr, dc in ((-1, 0), (0, 1), (1, 0), (0, -1)):
            next_cell = row + dr, col + dc
            if 0 <= next_cell[0] < self.n and 0 <= next_cell[1] < self.n and not self.blocked[next_cell]:
                yield next_cell

    def potential(self, goal):
        # Wavefront por BFS: destino zero, cada vizinho soma uma célula.
        if not self.free(goal):
            raise ValueError("Objetivo fora do espaço livre.")
        values = np.full((self.n, self.n), np.inf)
        cell = self.cell(goal)
        values[cell] = 0
        queue = deque([cell])
        while queue:
            current = queue.popleft()
            for neighbor in self.neighbors(current):
                if np.isinf(values[neighbor]):
                    values[neighbor] = values[current] + 1
                    queue.append(neighbor)
        return values

    def target(self, position, goal, values):
        current = self.cell(position)
        if current is None or self.blocked[current] or not np.isfinite(values[current]):
            return None
        target = self.world(current)
        for _ in range(8):
            if values[current] == 0:
                return np.asarray(goal) if self.segment_free(position, goal) else target
            choices = [cell for cell in self.neighbors(current) if values[cell] < values[current]]
            if not choices:
                break
            current = min(choices, key=lambda cell: (values[cell], np.linalg.norm(self.world(cell) - position)))
            candidate = self.world(current)
            if np.linalg.norm(candidate - position) > .6 or not self.segment_free(position, candidate):
                break
            target = candidate
        return target

    def residual(self, points):
        result = []
        height, width = self.raw.shape
        reach = math.ceil(.06 * max(height, width) / MAP_SIZE)
        for point in points:
            x, y = point
            col = math.floor((x - MAP_MIN) * width / MAP_SIZE)
            row = math.floor((MAP_MIN + MAP_SIZE - y) * height / MAP_SIZE)
            if not (0 <= row < height and 0 <= col < width):
                continue
            patch = self.raw[max(0, row-reach):row+reach+1, max(0, col-reach):col+reach+1]
            if not patch.any():
                result.append(point)
        return np.asarray(result).reshape(-1, 2)

# Grafo com cantos convexos e ligações por segmentos livres.
class VisibilityGraph:
    def __init__(self, mapa):
        self.map = mapa
        vertices = []
        rectangles = []
        for row, occupied in enumerate(mapa.blocked):
            changes = np.diff(np.r_[False, occupied, False].astype(int))
            starts, ends = np.flatnonzero(changes == 1), np.flatnonzero(changes == -1)
            for start, end in zip(starts, ends):
                center = mapa.world((row, 0))
                rectangles.append((center[0]-mapa.step/2+start*mapa.step,
                                   center[1]-mapa.step/2,
                                   center[0]-mapa.step/2+end*mapa.step,
                                   center[1]+mapa.step/2))
        self.rectangles = np.asarray(rectangles).reshape(-1, 4)
        # Um único quadrante ocupado identifica canto convexo da união.
        epsilon = .025
        for row in range(1, mapa.n):
            for col in range(1, mapa.n):
                patch = mapa.blocked[row-1:row+1, col-1:col+1]
                if np.count_nonzero(patch) != 1:
                    continue
                dr, dc = np.argwhere(patch)[0]
                vertex = np.array((mapa.world((row, col))[0] - mapa.step/2,
                                   mapa.world((row, col))[1] + mapa.step/2))
                point = vertex + epsilon*np.array((1 if dc == 0 else -1,
                                                   -1 if dr == 0 else 1))
                if mapa.free(point):
                    vertices.append(point)
        self.vertices = np.asarray(vertices).reshape(-1, 2)
        self.edges = [[] for _ in vertices]
        for i in range(len(vertices)):
            for j in range(i):
                if self.visible(vertices[i], vertices[j]):
                    distance = float(np.linalg.norm(vertices[i]-vertices[j]))
                    self.edges[i].append((j, distance))
                    self.edges[j].append((i, distance))

    def visible(self, start, end):
        start, end = np.asarray(start), np.asarray(end)
        if not self.map.free(start) or not self.map.free(end):
            return False
        # Recorta o segmento nos intervalos x e y de cada retângulo ocupado.
        delta = end-start
        enter = np.zeros(len(self.rectangles))
        leave = np.ones(len(self.rectangles))
        for axis in (0, 1):
            lower = self.rectangles[:, axis] - 1e-9
            upper = self.rectangles[:, axis+2] + 1e-9
            if abs(delta[axis]) < 1e-15:
                outside = (start[axis] < lower) | (start[axis] > upper)
                leave[outside] = -1.
            else:
                first = (lower-start[axis])/delta[axis]
                last = (upper-start[axis])/delta[axis]
                enter = np.maximum(enter, np.minimum(first, last))
                leave = np.minimum(leave, np.maximum(first, last))
        return not bool(np.any(enter <= leave))

    def route(self, start, goal, excluded=()):
        start, goal = np.asarray(start), np.asarray(goal)
        if not self.map.free(start) or not self.map.free(goal):
            return None
        if self.visible(start, goal):
            return np.array((start, goal))
        points = np.vstack((self.vertices, start, goal))
        source, destination = len(points)-2, len(points)-1
        excluded = set(excluded)
        edges = [[(j, weight) for j, weight in neighbors if j not in excluded]
                 if i not in excluded else [] for i, neighbors in enumerate(self.edges)] + [[], []]
        for endpoint in (source, destination):
            for index in range(len(self.vertices)):
                if index not in excluded and self.visible(points[endpoint], points[index]):
                    distance = float(np.linalg.norm(points[endpoint]-points[index]))
                    edges[endpoint].append((index, distance))
                    edges[index].append((endpoint, distance))
        # Dijkstra soma o comprimento das arestas para escolher a menor rota.
        costs = {source: 0.}
        previous = {}
        queue = [(0., source)]
        while queue:
            cost, current = heapq.heappop(queue)
            if cost != costs[current]:
                continue
            if current == destination:
                path = [current]
                while current != source:
                    current = previous[current]
                    path.append(current)
                return points[path[::-1]]
            for neighbor, weight in edges[current]:
                candidate = cost + weight
                if candidate < costs.get(neighbor, math.inf):
                    costs[neighbor] = candidate
                    previous[neighbor] = current
                    heapq.heappush(queue, (candidate, neighbor))
        return None

# Preserva o avanço e prefere a direita em uma frente simétrica.
def combine_fields(attraction, dynamic):
    length = np.linalg.norm(attraction)
    if length < 1e-12:
        return np.zeros(2)
    direction = attraction / length
    lateral = dynamic - np.dot(dynamic, direction) * direction
    limit = .6 * length
    if np.dot(dynamic, direction) < -.01 and np.linalg.norm(lateral) < .05 * length:
        lateral = limit * np.array((direction[1], -direction[0]))
    lateral *= min(1., limit / max(np.linalg.norm(lateral), 1e-12))
    return attraction + lateral

def repulsion(points, reach=.9):
    force = np.zeros(2)
    for point in points:
        distance = np.linalg.norm(point)
        clearance = max(.05, distance - RADIUS - OTHER_EXTENSION)
        if clearance < reach:
            force -= .015 * (1 / clearance - 1 / reach) * point / (distance * clearance**2 + 1e-9)
    length = np.linalg.norm(force)
    return force / max(1., length / .6)


class HokuyoSensorSim:
    def __init__(self, sim, robotname, robot):
        self.sim, self.robot = sim, robot
        self.handles = [sim.getObject('/' + robotname + '/fastHokuyo/sensor' + str(i)) for i in (1, 2)]

    def getSensorData(self):
        points = []
        for handle in self.handles:
            result, _, packet = self.sim.readVisionSensor(handle)
            if result < 0 or not packet or len(packet) < 2:
                raise ValueError("Laser indisponível.")
            matrix = np.asarray(self.sim.getObjectMatrix(handle, self.robot)).reshape(3, 4)
            count = int(packet[0]) * int(packet[1])
            if count <= 0 or len(packet) != 2 + 4 * count:
                raise ValueError("Leitura incompleta do laser.")
            far = self.sim.getObjectFloatParam(handle, self.sim.visionfloatparam_far_clipping)
            for index in range(count):
                sample = packet[2+4*index:6+4*index]
                if not np.all(np.isfinite(sample)):
                    raise ValueError("Laser não finito.")
                if 0 < sample[3] < far - .01:
                    points.append((matrix[:, :3] @ sample[:3] + matrix[:, 3])[:2])
        return np.asarray(points).reshape(-1, 2)




# Amostra o movimento da origem, que está atrás do eixo das rodas.
def motion_free(mapa, pose, command, points, residual, horizon=.5):
    v, w = command
    times = np.linspace(0., horizon, 9)
    theta = w * times
    if abs(w) < 1e-12:
        local = np.column_stack((v * times, np.zeros(9)))
    else:
        local = np.column_stack((v/w*np.sin(theta) + AXLE_OFFSET*(1-np.cos(theta)),
                                 v/w*(1-np.cos(theta)) - AXLE_OFFSET*np.sin(theta)))
    # A folga entre amostras cobre a curva contínua.
    padding = (abs(v) + abs(AXLE_OFFSET*w)) * horizon / 16
    yaw = pose[2]
    rotation = np.array(((math.cos(yaw), -math.sin(yaw)),
                         (math.sin(yaw), math.cos(yaw))))
    for point in local:
        if not mapa.disk_free(pose[:2] + rotation @ point, padding):
            return False
        for cloud, radius in ((points, RADIUS+MARGIN),
                              (residual, RADIUS+MARGIN+OTHER_EXTENSION)):
            if len(cloud) and np.any(np.linalg.norm(cloud-point, axis=1) <= radius+padding):
                return False
    return True

# Corredor à frente do alvo, com a extensão conservadora do outro robô.
def probe_free(direction, residual, distance=1.2, extension=OTHER_EXTENSION):
    length = float(np.linalg.norm(direction))
    if length < 1e-12:
        return False
    endpoint = distance * direction / length
    if not len(residual):
        return True
    fractions = np.clip(residual @ endpoint / np.dot(endpoint, endpoint), 0., 1.)
    closest = fractions[:, None] * endpoint
    return bool(np.all(np.linalg.norm(residual-closest, axis=1) >
                       RADIUS+MARGIN+extension))

# Agente de navegação.
class Agent:
    def __init__(self, id_robo):
        self.id = id_robo
        self.robotname = f'PioneerP3DX[{self.id - 1}]'
        self.L = 0.381  # Metros
        self.r = 0.0975 # Metros

    @property
    def info(self):
        return getattr(self, 'diagnostics', {})

    def stop(self, sim):
        failure = None
        for handle in self.wheels:
            try:
                sim.setJointTargetVelocity(handle, 0.)
            except Exception as error:
                failure = error
        if failure is not None:
            raise failure

    def reset_contour(self):
        self.following, self.contour_ready = False, False
        self.side, self.hit_potential = 1, None

    def contour(self, pose, target, points, residual, command, linear, angular):
        yaw = pose[2]
        rotation = np.array(((math.cos(yaw), -math.sin(yaw)),
                             (math.sin(yaw), math.cos(yaw))))
        attraction = rotation.T @ (target-pose[:2])
        value = self.values[self.map.cell(pose[:2])]
        corridor = probe_free(attraction, residual)
        if not self.following and not corridor:
            self.following = True
            self.side = 1
            self.hit_potential = value
            self.contour_ready = False
        if self.following and (not len(residual) or
                               (value < self.hit_potential and corridor)):
            self.reset_contour()
        if not self.following:
            return command if motion_free(self.map, pose, command, points, residual) else (0., 0.)
        # Antes de mudar o rumo, aguarda a parada medida.
        if not self.contour_ready:
            if np.linalg.norm(linear[:2]) > .03 or abs(angular[2]) > .08:
                return (0., 0.)
            self.contour_ready = True
        # Segue o objeto pela direita e procura manter distância de 1,15 m.
        obstacle = residual[np.argmin(np.linalg.norm(residual, axis=1))]
        distance = float(np.linalg.norm(obstacle))
        if distance <= RADIUS+MARGIN+OTHER_EXTENSION:
            return (0., 0.)
        normal = obstacle / distance
        for side in (self.side, -self.side):
            tangent = side * np.array((normal[1], -normal[0]))
            direction = tangent + 2*(distance-1.15)*normal
            error = math.atan2(direction[1], direction[0])
            v = .10 * max(0., math.cos(error)) if abs(error) < .5 else 0.
            candidate = (v, float(np.clip(1.2*error, -.5, .5)))
            if motion_free(self.map, pose, candidate, points, residual):
                if side != self.side and (np.linalg.norm(linear[:2]) > .03 or abs(angular[2]) > .08):
                    self.contour_ready = False
                    return (0., 0.)
                self.side = side
                return candidate
        return (0., 0.)


    def route_target(self, position, rotation, residual):
        if self.route is None:
            return None
        # Avança somente para pontos futuros ligados por um segmento livre.
        while self.route_index < len(self.route)-1:
            following = self.route[self.route_index+1]
            if (np.linalg.norm(self.route[self.route_index]-position) >= .15
                    or not self.map.segment_free(position, following)
                    or not probe_free(rotation.T @ (following-position), residual)):
                break
            self.route_index += 1
        point = self.route[self.route_index]
        delta = point-position
        return position + delta*min(1., .6/max(float(np.linalg.norm(delta)), 1e-12))

    def guidance(self, position, rotation, residual, wave_target):
        target = self.route_target(position, rotation, residual)
        if target is None:
            self.rejoining = True
            return wave_target, 'wavefront'
        # A distância é medida somente aos trechos ainda não percorridos.
        best_distance, best_segment = math.inf, self.route_index-1
        for index in range(self.route_index-1, len(self.route)-1):
            start, end = self.route[index:index+2]
            delta = end-start
            fraction = np.clip(np.dot(position-start, delta)/max(np.dot(delta, delta), 1e-12), 0., 1.)
            distance = float(np.linalg.norm(position-(start+fraction*delta)))
            if distance < best_distance:
                best_distance, best_segment = distance, index
        corridor = probe_free(rotation.T @ (target-position), residual)
        if self.following or best_distance > .35 or not corridor or not self.map.segment_free(position, target):
            self.rejoining = True
        if self.rejoining and not self.following and best_distance < .20:
            next_index = max(self.route_index, best_segment+1)
            next_point = self.route[next_index]
            if (self.map.segment_free(position, next_point)
                    and probe_free(rotation.T @ (next_point-position), residual)):
                self.route_index, self.rejoining = next_index, False
                target = self.route_target(position, rotation, residual)
        return (wave_target, 'wavefront') if self.rejoining else (target, 'visibility')

    def command_to(self, position, yaw, target, dynamic, distance):
        attraction = target-position
        force = combine_fields(attraction, dynamic)
        if np.linalg.norm(force) < 1e-12:
            return (0., 0.), attraction, force
        error = angle(math.atan2(force[1], force[0])-yaw)
        v = min(MAX_V, .8*distance, .8*np.linalg.norm(attraction))*max(0., math.cos(error))
        if abs(error) > .4:
            v = 0.
        w = float(np.clip(2*error, -MAX_W, MAX_W))
        return (v, w), attraction, force

    def reset_speed_monitor(self):
        self.speed_intervals = deque()
        self.previous_speed_time, self.speed_monitor_start = None, None
        self.previous_speed, self.mean_linear_speed = 0., None
        self.last_replan_time = -math.inf
        self.excluded_vertices, self.slow_replan_count = set(), 0

    # Integra velocidade medida no tempo simulado, sem mudar a meta.
    def update_mean_speed(self, now, speed):
        if self.previous_speed_time is None:
            self.previous_speed_time = self.speed_monitor_start = now
            self.previous_speed = speed
            return None
        # A velocidade anterior representa o intervalo até a leitura atual.
        if now > self.previous_speed_time:
            self.speed_intervals.append((self.previous_speed_time, now, self.previous_speed))
        self.previous_speed_time, self.previous_speed = now, speed
        cutoff = now-SPEED_WINDOW
        while self.speed_intervals and self.speed_intervals[0][1] <= cutoff:
            self.speed_intervals.popleft()
        if self.speed_intervals and self.speed_intervals[0][0] < cutoff:
            _, end, held_speed = self.speed_intervals[0]
            self.speed_intervals[0] = (cutoff, end, held_speed)
        duration = sum(end-start for start, end, _ in self.speed_intervals)
        if now-self.speed_monitor_start <= SPEED_WINDOW or duration < SPEED_WINDOW-1e-8:
            self.mean_linear_speed = None
            return None
        self.mean_linear_speed = sum((end-start)*value for start, end, value in self.speed_intervals)/duration
        return self.mean_linear_speed

    def replan_if_slow(self, now, position, linear):
        mean = self.update_mean_speed(now, float(np.linalg.norm(linear[:2])))
        if mean is None or mean >= MIN_AVERAGE_SPEED or now-self.last_replan_time < SPEED_WINDOW:
            return
        # Exclui somente cantos do grafo. A pose e a meta continuam disponíveis.
        distances = np.linalg.norm(self.graph.vertices-position, axis=1)
        self.excluded_vertices.update(np.flatnonzero(distances <= EXCLUDED_VERTEX_RADIUS).tolist())
        self.route = self.graph.route(position, self.goal, self.excluded_vertices)
        self.route_index, self.rejoining = 1, self.route is None
        self.last_replan_time = now
        self.slow_replan_count += 1

    def movement(self, sim, img, goal_list):
        try:
            now = float(sim.getSimulationTime())
            if not math.isfinite(now):
                raise ValueError('Relógio inválido.')
            if not getattr(self, 'initialized', False) or self.sim is not sim or now < self.last_time:
                self.initialized = False
                self.sim = sim
                self.robot = sim.getObject('/' + self.robotname)
                self.wheels = []
                for side in ('left', 'right'):
                    self.wheels.append(sim.getObject('/' + self.robotname + '/' + side + 'Motor'))
                self.sensor = HokuyoSensorSim(sim, self.robotname, self.robot)
                self.map = PotentialMap(img)
                self.goal = None
                self.completed = False
                self.assignment = None
                self.route, self.route_index, self.rejoining = None, 1, False
                self.reset_contour()
                self.reset_speed_monitor()
                self.initialized = True
            self.last_time = now
            self.diagnostics = {'status': 'stopped'}
            if len(goal_list) == 0:
                self.assignment, self.completed = None, False
                self.reset_contour()
                self.reset_speed_monitor()
                self.stop(sim)
                return False
            assignment = tuple(tuple(point) for point in goal_list)
            goal = np.asarray(goal_list[0], dtype=float)
            if goal.shape != (2,) or not np.all(np.isfinite(goal)):
                raise ValueError("Objetivo inválido.")
            position = np.asarray(sim.getObjectPosition(self.robot, sim.handle_world)[:2])
            yaw = float(sim.getObjectOrientation(self.robot, sim.handle_world)[2])
            linear, angular = sim.getObjectVelocity(self.robot)
            if not np.all(np.isfinite([*position, yaw, *linear, *angular])):
                raise ValueError("Pose ou velocidade inválida.")
            points = self.sensor.getSensorData()
            if assignment != self.assignment:
                self.stop(sim)
                self.values = self.map.potential(goal)
                # Um novo objetivo reconstrói o grafo e calcula sua menor rota.
                self.graph = VisibilityGraph(self.map)
                self.route = self.graph.route(position, goal)
                self.route_index, self.rejoining = 1, self.route is None
                self.goal, self.completed, self.assignment = goal.copy(), False, assignment
                self.reset_contour()
                self.reset_speed_monitor()
            distance = float(np.linalg.norm(goal - position))
            if self.completed:
                self.reset_contour()
                self.reset_speed_monitor()
                self.stop(sim)
                return False
            if distance < .06:
                self.reset_contour()
                self.reset_speed_monitor()
                self.stop(sim)
                if np.linalg.norm(linear[:2]) < .03 and abs(angular[2]) < .08:
                    self.completed = True
                    self.diagnostics = {'status': 'reached'}
                    return True
                return False
            wave_target = self.map.target(position, goal, self.values)
            if wave_target is None:
                raise ValueError("Não há direção livre até o objetivo.")
            rotation = np.array(((math.cos(yaw), -math.sin(yaw)), (math.sin(yaw), math.cos(yaw))))
            # Paredes conhecidas já estão no wavefront. O laser trata os demais objetos.
            world_points = points @ rotation.T + position
            residual = self.map.residual(world_points)
            local = (residual - position) @ rotation
            # O grafo guia a rota. Após desvio, o wavefront conduz o retorno.
            self.replan_if_slow(now, position, linear)
            target, guide = self.guidance(position, rotation, local, wave_target)
            dynamic = rotation @ repulsion(local)
            command, attraction, force = self.command_to(position, yaw, target, dynamic, distance)
            pose = np.array((*position, yaw))
            # Uma curva apertada da rota também pode exigir retorno pela grade.
            if guide == 'visibility' and not motion_free(self.map, pose, command, points, local):
                self.rejoining = True
                target, guide = wave_target, 'wavefront'
                command, attraction, force = self.command_to(position, yaw, target, dynamic, distance)
            v, w = command
            # Contorno substitui a espera por proximidade quando há manobra livre.
            pose = np.array((*position, yaw))
            v, w = self.contour(pose, target, points, local, (v, w), linear, angular)
            # Movimento medido também reserva espaço durante a reação à parada.
            body_velocity = rotation.T @ np.asarray(linear[:2])
            measured_command = (float(body_velocity[0]), float(angular[2]))
            if not motion_free(self.map, pose, measured_command, points, local):
                v, w = 0., 0.
            drift = .5 * body_velocity
            if np.linalg.norm(drift) > 1e-12:
                if (not self.map.segment_free(position, position + rotation @ drift)
                        or not probe_free(drift, local, distance=float(np.linalg.norm(drift)))
                        or not probe_free(drift, points, distance=float(np.linalg.norm(drift)), extension=0.)):
                    v, w = 0., 0.
            # Distância crítica usa todos os retornos, mesmo os associados ao mapa.
            if len(points) and np.any(np.linalg.norm(points, axis=1) < RADIUS + .09):
                v, w = 0., 0.
            # Distância entre motores medida na cena.
            left, right = (v - .331*w/2)/self.r, (v + .331*w/2)/self.r
            sim.setJointTargetVelocity(self.wheels[0], float(left))
            sim.setJointTargetVelocity(self.wheels[1], float(right))
            status = 'moving' if v else ('turning' if w else 'waiting')
            self.diagnostics = {'status': status, 'target': target.tolist(),
                                'attraction': attraction.tolist(), 'dynamic': dynamic.tolist(), 'force': force.tolist(), 'command': [float(v), w],
                                'residual_returns': len(residual), 'goal_distance': distance,
                                'mode': 'contour' if self.following else guide,
                                'mean_linear_speed': self.mean_linear_speed,
                                'excluded_vertices': len(self.excluded_vertices),
                                'slow_replan_count': self.slow_replan_count,
                                'guidance': guide, 'route_index': self.route_index,
                                'returning': self.rejoining,
                                'contour_side': 'right' if self.side == 1 else 'left'}
            return False
        except Exception as error:
            self.reset_contour()
            self.reset_speed_monitor()
            self.diagnostics = {'status': 'fault', 'reason': str(error)}
            if hasattr(self, 'wheels'):
                try:
                    self.stop(sim)
                except Exception as stop_error:
                    self.diagnostics['reason'] += '; parada: ' + str(stop_error)
            return False

