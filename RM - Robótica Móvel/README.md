# RM - Robótica Móvel

**Course:** Mobile Robotics (DCC042)  
**Semester:** 2026/2  
**University:** Universidade Federal de Minas Gerais (UFMG), Department of Computer Science (DCC)

Pair assignments (with Gustavo Ferreira Dias) in the CoppeliaSim simulator, controlled from Python through the ZeroMQ remote API.

## Contents

| Folder | Description | Tech |
|---|---|---|
| [TP 1](TP%201) | Coordinate frames and homogeneous transformations between the objects of a scene, plus laser readings drawn in the world frame. | Python, NumPy, CoppeliaSim |
| [TP 2](TP%202) | Path planning with an inflated occupancy grid, a wavefront potential field and a graph, for one robot and for eight robots at the same time. | Python, NumPy, CoppeliaSim |
| [TP 3](TP%203) | Exploration and occupancy grid mapping with a laser, in static and dynamic scenes, comparing grid resolutions. | Python, NumPy, CoppeliaSim |
| [Projeto Final - uav-map-sharing-3d](Projeto%20Final%20-%20uav-map-sharing-3d) | Cooperative navigation of three drones in an unknown 3D scene. Each drone builds a voxel map with its own LiDAR, receives the maps of the others and plans with A*. Compares four map sharing strategies, including an adaptive safety margin that follows the alignment error of the received maps. Includes the article and the presentation. | Python, CoppeliaSim, pytest, LaTeX |

Code comments and reports are in Portuguese. The assignment statements are not included.

[Back to the main README](../README.md)
