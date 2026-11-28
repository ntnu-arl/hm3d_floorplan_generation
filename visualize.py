"""Render a spatial floorplan, a graph alone, or a reference path."""
import json

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np


def save(fig, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=160, bbox_inches="tight")
    plt.close(fig)


def draw_graph(ax, graph, positions):
    network = nx.Graph()
    network.add_nodes_from(graph["nodes"])
    network.add_edges_from(graph["edges"])
    nx.draw_networkx_edges(network, positions, ax=ax, edge_color="#36665c", width=1.8)
    nx.draw_networkx_nodes(network, positions, ax=ax, node_color="#287769", node_size=45)
    for node, xy in positions.items():
        ax.annotate(node, xy, xytext=(4, 5), textcoords="offset points", fontsize=8,
                    bbox=dict(facecolor="white", edgecolor="none", alpha=0.82, pad=1))
    ax.set_axis_off()


def plot_floorplan(graph, walls, outlines, centers, out):
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.imshow(walls, cmap="Greys", origin="upper", interpolation="nearest", vmin=0, vmax=1)
    for boundary in outlines.values():
        ax.scatter(*boundary.T, s=0.8, linewidths=0, alpha=0.6)
    draw_graph(ax, graph, centers)
    ax.set_aspect("equal")
    save(fig, out)


def plot_graph(args):
    graph = json.loads(args.graph.read_text())
    network = nx.Graph()
    network.add_nodes_from(graph["nodes"])
    network.add_edges_from(graph["edges"])
    fig, ax = plt.subplots(figsize=(9, 6))
    draw_graph(ax, graph, nx.spring_layout(network, seed=2))
    ax.margins(0.18)
    save(fig, args.out)


def plot_path(args):
    annotations = json.loads(args.annotations.read_text())["annotations"]
    if args.key not in annotations:
        raise ValueError(f"Unknown episode key: {args.key}")
    episode = annotations[args.key]
    fig, ax = plt.subplots(figsize=(7, 6))
    for segment in episode["segments"]:
        if "trajectory_start_index" in segment and "trajectory_end_index" in segment:
            points = episode["trajectory"][segment["trajectory_start_index"]:segment["trajectory_end_index"]+1]
        else:
            points = segment["path_points"]
        points = np.asarray(points)
        bridge = segment["kind"] == "straight_bridge"
        ax.plot(points[:, 0], points[:, 2], "--" if bridge else "-",
                color="#ab4923" if bridge else "#376b9a",
                label="Unverified bridge" if bridge else "Navmesh")
    for label, points, marker, color in (
        ("Start", [episode["start_position"]], "o", "#287769"),
        ("Selected goal", episode["goal_positions"], "*", "#a83246"),
    ):
        xyz = np.asarray(points)
        ax.scatter(xyz[:, 0], xyz[:, 2], s=85, marker=marker, color=color, label=label, zorder=3)
    handles, labels = ax.get_legend_handles_labels()
    unique = dict(zip(labels, handles))
    ax.legend(unique.values(), unique.keys())
    ax.set(xlabel="Habitat x (m)", ylabel="Habitat z (m)", aspect="equal",
           title=f"{episode['scene_id']}   |   {episode['path_length_m']:.1f} m")
    save(fig, args.out)
