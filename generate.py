"""Generate a topological floorplan from one HM3DSem scene and floor."""
import csv
import json
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import trimesh
from scipy.spatial import cKDTree

from topology import Room, connect_rooms, wall_map
from visualize import plot_floorplan

# Spellings follow the paper implementation's HM3DSem category list.
WALL_CATEGORIES = {"wall", "blinds", "window", "garage door", "window frame",
                   "painting", "whine shelf", "door", "closet mirror wall", "curtain"}


def read_instances(path):
    regions = defaultdict(dict)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if next(stream).strip() != "HM3D Semantic Annotations":
            raise ValueError(f"Unexpected semantic annotation header in {path}")
        for _, color, category, room in csv.reader(stream, skipinitialspace=True):
            regions[int(room)][int(color, 16)] = category.strip()
    return regions


def sample_mesh(path, count, seed):
    scene = trimesh.load(path, force="scene")
    chunks = list(scene.geometry.values())
    if not chunks or count < len(chunks):
        raise ValueError("Point budget must allow at least one sample per mesh chunk.")
    rng = np.random.default_rng(seed)
    positions, colors = [], []
    for mesh in chunks:
        points, faces = trimesh.sample.sample_surface(mesh, count // len(chunks), seed=rng)
        visual = mesh.visual
        rgb = visual.to_color().vertex_colors if visual.kind == "texture" else visual.vertex_colors
        rgb = rgb[mesh.faces[faces, 0], :3].astype(np.int32)
        positions.append(points)
        colors.append((rgb[:, 0] << 16) | (rgb[:, 1] << 8) | rgb[:, 2])
    return np.concatenate(positions), np.concatenate(colors)


def filter_points(points):
    """Statistical outlier filter used in the generator, with 20 neighbors and 2 SD."""
    tree = cKDTree(points)
    averages = np.empty(len(points))
    # Limit the temporary distance and index arrays for large rooms.
    for first in range(0, len(points), 32768):
        chunk = points[first:first + 32768]
        distances, _ = tree.query(chunk, k=min(20, len(points)), workers=-1)
        averages[first:first + len(chunk)] = distances.mean(axis=1)
    mean = averages.mean()
    positive = averages > 0
    sd = np.sqrt(np.sum((averages[positive] - mean)**2) / (len(points) - 1))
    return positive & (averages < mean + 2 * sd)


def room_maps(scene, votes, heights, fallback_labels, count, seed, model):
    stem = scene.name.split("-", 1)[-1]
    regions = read_instances(scene / f"{stem}.semantic.txt")
    points, colors = sample_mesh(scene / f"{stem}.semantic.glb", count, seed)
    with votes.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"Scene Name", "Region #", "Weighted Room Proposal"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"{votes} must contain {', '.join(sorted(required))}")
        proposals = {int(r["Region #"]): r["Weighted Room Proposal"].strip().lower()
                     for r in reader if r["Scene Name"].strip() == scene.name}
    if model:
        from openai import OpenAI
        client = OpenAI()

    rooms = []
    # Archived room directories are traversed in lexicographic region-ID order.
    for region_id in sorted(regions, key=str):
        objects = regions[region_id]
        wall_colors = [color for color, category in objects.items() if category in WALL_CATEGORIES]
        if not wall_colors:
            continue
        mask = np.isin(colors, list(objects), kind="sort")
        local = points[mask]
        if len(local) < 50:
            continue
        keep = filter_points(local)
        local = local[keep]
        if not len(local) or not np.any((local[:, 2].min() <= heights) & (heights <= local[:, 2].max())):
            continue
        wall = local[np.isin(colors[mask][keep], wall_colors, kind="sort")]
        if len(wall) < 50:
            continue
        band = wall[np.abs(wall[:, 2] - wall[:, 2].mean()) <= 0.25, :2]
        if not len(band):
            continue
        label = proposals.get(region_id) or "unknown room"
        if model and "unknown" in label:
            response = client.responses.create(
                model=model,
                instructions=("Infer a room type from the observed object categories. "
                              "Return a JSON object with a single string field named label."),
                input=", ".join(sorted(set(objects.values()))),
                text={"format": {"type": "json_object"}},
            )
            label = json.loads(response.output_text)["label"].strip().lower() or label
        elif "unknown" in label:
            label = fallback_labels.get(str(region_id), label)
        rooms.append(Room(label, *wall_map(band)))
    return rooms


def generate(args):
    region_dir = "regions" if args.floor is None else f"hm-eqa_regions_{args.floor}"
    key = f"{args.scene.parent.name}/{args.scene.name}/{region_dir}"
    floors = json.loads((Path(__file__).parent / "data/floors.json").read_text())
    settings = floors.get(key, {}) if args.height is None else {}
    heights = args.height if args.height is not None else settings.get("heights")
    if heights is None:
        raise ValueError(f"No recorded heights for {key}. Choose --floor or supply --height in meters.")
    if not np.isfinite(heights).all():
        raise ValueError("Floor heights must be finite.")
    if args.out.exists():
        raise ValueError(f"Output already exists: {args.out}. Choose a new directory.")
    rooms = room_maps(args.scene, args.votes, np.asarray(heights), settings.get("fallback_labels", {}),
                      args.points, args.seed, args.llm_model)
    graph, walls, outlines, centers = connect_rooms(rooms)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.out.parent) as temp:
        result = Path(temp) / "floorplan"
        result.mkdir()
        (result / "topological_graph.json").write_text(json.dumps(graph, indent=2) + "\n")
        plot_floorplan(graph, walls, outlines, centers, result / "stitched_map.png")
        result.rename(args.out)
    print(f"{len(rooms)} rooms, {len(graph['edges'])} connections: {args.out}")
