"""HFLEX-EQA floorplans and annotated reference paths."""
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="build a spatial floorplan and room graph")
    generate.add_argument("scene", type=Path, help="HM3DSem scene directory")
    generate.add_argument("--votes", type=Path, required=True, help="HM3DSem weighted room proposals CSV")
    generate.add_argument("--out", type=Path, required=True, help="new directory for graph JSON and map PNG")
    floor = generate.add_mutually_exclusive_group()
    floor.add_argument("--floor", type=int, help="HM-EQA floor index for a released training scene")
    floor.add_argument("--height", type=float, nargs="+", help="explicit Habitat y height(s) in meters")
    generate.add_argument("--points", type=int, default=2_000_000, help="surface samples per scene (default 2000000)")
    generate.add_argument("--seed", type=int, default=0, help="mesh sampling seed (default 0)")
    generate.add_argument("--llm-model", help="optionally infer unknown room labels with this OpenAI model")
    graph = commands.add_parser("view", help="plot a saved graph with a schematic layout")
    graph.add_argument("graph", type=Path)
    graph.add_argument("--out", type=Path, required=True, help="image file, e.g. graph.svg")
    path = commands.add_parser("path", help="plot an annotated reference path in Habitat coordinates")
    path.add_argument("key", help="full key from optimal_paths.json")
    path.add_argument("--annotations", type=Path, default=Path(__file__).parent / "data/optimal_paths.json")
    path.add_argument("--out", type=Path, required=True, help="image file, e.g. route.svg")
    args = parser.parse_args()
    if args.command == "generate":
        from generate import generate as run
    elif args.command == "view":
        from visualize import plot_graph as run
    else:
        from visualize import plot_path as run
    try:
        run(args)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
