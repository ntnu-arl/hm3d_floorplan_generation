# HFLEX-EQA floorplans and reference paths

This repository contains the topological floorplans and manually annotated reference paths used to evaluate HFLEX-EQA. You can open the saved maps or read the JSON with a standard Python installation. The generator and plotting tools run on CPU, independently of ROS and Habitat-Sim.

| Evaluation subset | HM3D split | Scenes | Floorplans | Annotated episodes |
| --- | --- | ---: | ---: | ---: |
| OpenEQA | val | 11 | 11 | 108 |
| HM-EQA | train | 59 | 78 | 114 |

Episodes on the same scene and floor share a graph. Each floorplan folder contains the original `topological_graph.json` and a spatial preview, `stitched_map.png`. The JSON lists room instances in `nodes` and undirected room connections in `edges`. The number following a room label distinguishes rooms of the same type on that floorplan. [Example floorplan](data/train/00006-HkseAnWCgqk/hm-eqa_regions_0/stitched_map.png)

## Look up an episode

Run this from the repository root. HM-EQA uses the dataset key `hm-eqa` in the annotation file.

```python
import json
from pathlib import Path

data = Path("data")
episodes = json.loads((data / "optimal_paths.json").read_text())["annotations"]
episode = episodes["hm-eqa:hm-eqa_000003"]
graph = json.loads((data / episode["floorplan_path"]).read_text())
print(graph["nodes"], graph["edges"])
print(episode["path_length_m"], episode["has_fallback"])
```

The annotator chose a goal for each question. The reference connects the episode start to that goal on the Habitat navigation mesh. A robot may be able to answer from another viewpoint. Use `path_length_m` for the recorded reference length, `trajectory` for the sampled 3D route, and `goal_positions` for the snapped goals. Coordinates are in meters in Habitat's Y-up frame. Four HM-EQA paths include straight bridges between disconnected navmesh components. Those records have `has_fallback: true` and identify each unverified bridge in `segments`. HM-EQA question IDs retain their six-digit number under the `hm-eqa_` prefix. Question text, answer choices and answers are available from the original benchmarks. [OpenEQA](https://github.com/facebookresearch/open-eqa/tree/main/data) · [HM-EQA](https://github.com/Stanford-ILIAD/explore-eqa)

## Visualize

Open any `stitched_map.png` to see the original room layout. To export an editable schematic of a graph or a top-down view of an annotated route:

```sh
docker build -t hflex-floorplans .
mkdir -p output
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/output:/out" hflex-floorplans \
  view data/val/00802-wcojb4TFT35/regions/topological_graph.json --out /out/graph.svg
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/output:/out" hflex-floorplans \
  path hm-eqa:hm-eqa_000003 --out /out/path.svg
```

The graph schematic shows connectivity using a layout computed from the edges. The route plot uses Habitat coordinates and marks the start, selected goal and any bridge segments.

## Generate a floorplan

Download the HM3DSem v0.2 semantic annotations for the relevant split and the weighted room votes from the statistics archive. The example assumes `DATASET` contains `hm3d/{train,val}/<scene>/` and `statistics/Per_Scene_Region_Weighted_Votes.csv`. Each input scene needs its `*.semantic.glb` and `*.semantic.txt`. [HM3D downloads](https://github.com/matterport/habitat-matterport-3dresearch) · [HM3DSem statistics archive](https://github.com/matterport/habitat-matterport-3dresearch/tree/main/statistics)

```sh
DATASET=/absolute/path/to/hm3d-0.2
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$DATASET:/dataset:ro" -v "$PWD/output:/out" hflex-floorplans \
  generate /dataset/hm3d/val/00802-wcojb4TFT35 \
  --votes /dataset/statistics/Per_Scene_Region_Weighted_Votes.csv --out /out/open-floor
```

For HM-EQA, use a training scene and pass its floor index, e.g. `generate /dataset/hm3d/train/00006-HkseAnWCgqk --floor 0` with the same `--votes` and a new `--out` directory. For another annotated HM3D scene or floor, supply an episode start height with `--height Y` in Habitat meters. The generator writes the graph JSON and a stitched map PNG. Use the shipped graphs for exact paper inputs. Resampling the mesh can change room boundaries and edges.

The generator samples two million surface points by default, groups them by annotated room and keeps rooms overlapping the selected height(s). It projects wall-like points around their mean height onto a 5 cm grid. For each pair of rooms it tests up to 20 nearby pairs of boundary points less than 1 m apart. A connection is accepted if at most 25% of the cells along any tested segment are walls.

Labels come from HM3DSem's weighted room proposals. For the released floors, `data/floors.json` stores the floor-selection heights and the archived labels used where a proposal was missing or unknown. This makes offline generation possible for both benchmarks. For other scenes, an unresolved label remains unknown. To infer fresh labels from room object categories, set `OPENAI_API_KEY`, add `-e OPENAI_API_KEY` to the Docker invocation and pass `--llm-model gpt-4o` to `generate`. Only regions with unresolved proposals use the API. Mesh sampling is repeatable with `--seed` (default 0). The connectivity code was also checked against the archived room masks and reproduced all 89 original graphs.

For a native install, use Python 3.11 in a virtual environment, run `python -m pip install -r requirements.txt`, and use `python floorplans.py` with the same subcommands and host paths.