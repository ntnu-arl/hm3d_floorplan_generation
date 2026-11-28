"""Room adjacency from wall masks aligned on a 5 cm grid."""
from collections import Counter
from dataclasses import dataclass
from itertools import combinations

import cv2
import numpy as np
from scipy.spatial import cKDTree

RESOLUTION = 0.05
KERNEL = np.ones((3, 3), np.uint8)


@dataclass
class Room:
    label: str
    origin: np.ndarray
    walls: np.ndarray


def wall_map(xy):
    origin = xy.min(axis=0)
    width, height = np.ceil((xy.max(axis=0) - origin) / RESOLUTION).astype(int) + 1
    walls = np.zeros((height, width), dtype=np.uint8)
    x, y = ((xy - origin) / RESOLUTION).astype(int).T
    walls[y, x] = 1
    walls = cv2.dilate(walls, KERNEL)
    return origin, cv2.morphologyEx(walls, cv2.MORPH_CLOSE, KERNEL, iterations=2)


def room_interior(walls):
    free = (walls == 0).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(free, connectivity=8)
    if count > 1:
        free = (labels == 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
        free = cv2.morphologyEx(free, cv2.MORPH_CLOSE, KERNEL)
    return free


def open_connection(points, other_points, tree, walls):
    """Try the 20 closest boundary-to-nearest-boundary pairs below one meter."""
    distances, nearest = tree.query(points, distance_upper_bound=1 / RESOLUTION)
    valid = np.flatnonzero(distances < 1 / RESOLUTION)
    for index in valid[np.argsort(distances[valid])[:20]]:
        start, end = points[index], other_points[nearest[index]]
        count = int(np.abs(end - start).max()) + 1
        x, y = np.linspace(start, end, count).round().astype(int).T
        if walls[y, x].mean() <= 0.25:
            return True
    return False


def connect_rooms(rooms):
    if not rooms:
        raise ValueError("No room on the requested floor produced a wall map.")
    origin = np.min([room.origin for room in rooms], axis=0).astype(np.float32)
    offsets = [np.rint((room.origin - origin) / RESOLUTION).astype(int) for room in rooms]
    width, height = np.max([xy + room.walls.shape[::-1] for xy, room in zip(offsets, rooms)], axis=0)
    walls = np.zeros((height, width), dtype=np.uint8)
    names = Counter()
    outlines, centers, boundaries, trees = {}, {}, {}, {}
    for offset, room in zip(offsets, rooms):
        name = f"{room.label} {names[room.label]}"
        names[room.label] += 1
        x, y = offset
        h, w = room.walls.shape
        walls[y:y+h, x:x+w] |= room.walls
        interior = room_interior(room.walls)
        boundary = (interior > 0) & (cv2.erode(interior, KERNEL) == 0)
        points = np.column_stack(np.nonzero(boundary))[:, ::-1] + offset
        outlines[name] = points
        # The original sampler keeps all points when there are at most two.
        boundaries[name] = points[::2] if len(points) > 2 else points
        if len(points):
            trees[name] = cKDTree(boundaries[name])
        yy, xx = np.nonzero(interior)
        centers[name] = offset + ([xx.mean(), yy.mean()] if len(xx) else [(w-1)/2, (h-1)/2])
    edges = []
    for first, second in combinations(boundaries, 2):
        if first in trees and second in trees:
            if open_connection(boundaries[first], boundaries[second], trees[second], walls):
                edges.append([first, second])
    return {"nodes": list(boundaries), "edges": edges}, walls, outlines, centers
