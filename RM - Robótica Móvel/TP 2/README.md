# TP 2 - Path planning

Mobile Robotics (DCC042), UFMG, 2026/2. Team: Vinicius Trindade Dias Abel and Gustavo Ferreira Dias.

`Agente1.py` turns the map of `MapaTP2.ttt` into an occupancy grid inflated by the robot radius, computes wavefront distances to the goal and a graph of the free space, and drives the robot with a potential field. It replans when the robot gets stuck. `executar.py` runs one robot and `executar_8_robos.py` runs eight robots in the same scene.

## How to run

1. Open `MapaTP2.ttt` in CoppeliaSim and leave the simulation stopped.
2. Run:

```bash
pip install -r requirements.txt
python executar.py          # one robot
python executar_8_robos.py  # eight robots
```

Each run saves the trajectory, the wavefront, the graph and a summary in `resultados/`. The report is `TP2_Relatorio.pdf` (in Portuguese).
