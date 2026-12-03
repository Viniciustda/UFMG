# TP 1 - Coordinate frames and transformations

Mobile Robotics (DCC042), UFMG, 2026/2. Team: Vinicius Trindade Dias Abel and Gustavo Ferreira Dias.

`tp1.py` reads the poses of the objects in the CoppeliaSim scene `tp1.ttt` (a Pioneer 3DX, a NAO, two drones and furniture), builds the homogeneous transformations between their frames and plots them. It also places the laser readings of the Pioneer in the world frame.

## How to run

1. Open `tp1.ttt` in CoppeliaSim and leave the simulation stopped.
2. Install the dependencies and run the script:

```bash
pip install numpy matplotlib coppeliasim-zmqremoteapi-client cbor2 pyzmq
python tp1.py
```

The figures are saved in `saidas/`. The report is `TP1_Documentacao.pdf` (in Portuguese).
