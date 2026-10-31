#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""COMSOL Mesh Engineering Helper Script.

Calculates boundary layer progressions and generates robust COMSOL MPh/Java
code snippets for boundary layers, regular refinement, and mesh diagnostics.
"""

from __future__ import annotations

import argparse
import sys


def calculate_boundary_layers(
    n_layers: int,
    stretching: float,
    first_height: float | None = None,
    total_thickness: float | None = None,
) -> tuple[float, float, list[dict[str, float]]]:
    """Calculate the layer thickness progression for boundary layer mesh."""
    if first_height is None and total_thickness is None:
        raise ValueError("Either first_height or total_thickness must be specified.")

    if total_thickness is not None and first_height is None:
        if abs(stretching - 1.0) < 1e-6:
            first_height = total_thickness / n_layers
        else:
            first_height = total_thickness * (1.0 - stretching) / (1.0 - (stretching**n_layers))
    elif first_height is not None and total_thickness is None:
        if abs(stretching - 1.0) < 1e-6:
            total_thickness = first_height * n_layers
        else:
            total_thickness = first_height * ((stretching**n_layers) - 1.0) / (stretching - 1.0)

    assert first_height is not None
    assert total_thickness is not None

    layers = []
    cumulative = 0.0
    for i in range(1, n_layers + 1):
        h_i = first_height * (stretching ** (i - 1))
        cumulative += h_i
        layers.append(
            {
                "layer": i,
                "thickness": h_i,
                "cumulative": cumulative,
                "ratio_to_prev": stretching if i > 1 else 1.0,
            }
        )
    return first_height, total_thickness, layers


def generate_code_snippet(
    n_layers: int,
    stretching: float,
    thick_mode: str,
    thickness_val: str,
    corner_mode: str,
    trans_depth: int,
    selection_name: str,
    mesh_tag: str = "mesh1",
    bl_tag: str = "bl1",
) -> str:
    """Generate exact COMSOL MPh / Java code snippet."""
    thick_attr = "totalthickness" if thick_mode == "all" else "firstthickness"
    return f"""# --- COMSOL Mesh Engineering: Boundary Layer Block ---
mesh = model.java.component("comp1").mesh("{mesh_tag}")

# 1. Create BoundaryLayers node
bl = mesh.create("{bl_tag}", "BoundaryLayers")
bl.selection().named("{selection_name}")

# Corner handling: 'nospecial' preserves all-quad structure; 'split' splits corners with triangles
bl.set("cornershandling", "{corner_mode}")

# Transition smoothing depth: 1 or 2 isolates deformation to boundary-adjacent cells
bl.set("transdepth", {trans_depth})

# 2. Configure BoundaryLayerProperties
blp = bl.feature("{bl_tag}p1")
blp.set("nlayers", {n_layers})
blp.set("stretching", {stretching})
blp.set("thicktype", "{thick_mode}")
blp.set("{thick_attr}", "{thickness_val}")

# Build mesh
mesh.run()
# -----------------------------------------------------"""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="COMSOL Mesh Engineering Helper - Boundary Layer & Code Generator"
    )
    subparsers = parser.add_subparsers(dest="command")

    bl_parser = subparsers.add_parser("bl", help="Calculate boundary layer distribution")
    bl_parser.add_argument("--layers", type=int, default=6, help="Number of boundary layers")
    bl_parser.add_argument("--stretching", type=float, default=1.3, help="Stretching factor")
    bl_parser.add_argument("--first-height", type=float, default=None, help="First layer height (m)")
    bl_parser.add_argument("--total-thickness", type=float, default=None, help="Total thickness (m)")
    bl_parser.add_argument(
        "--corner",
        choices=["nospecial", "split", "blunt"],
        default="nospecial",
        help="Corner handling strategy",
    )
    bl_parser.add_argument(
        "--transdepth",
        type=int,
        default=2,
        help="Maximum element depth for interior transition smoothing",
    )
    bl_parser.add_argument(
        "--selection",
        type=str,
        default="geom1_wall_selection",
        help="Named selection for boundary layers",
    )
    bl_parser.add_argument("--code", action="store_true", help="Print COMSOL Python/MPh code")

    args = parser.parse_args()

    if args.command == "bl":
        if args.first_height is None and args.total_thickness is None:
            # Default to 1 mm total thickness
            args.total_thickness = 0.001

        h1, h_total, layers = calculate_boundary_layers(
            args.layers, args.stretching, args.first_height, args.total_thickness
        )

        print("=" * 65)
        print(" COMSOL BOUNDARY LAYER MESH PROGRESSION")
        print("=" * 65)
        print(f"Number of layers  : {args.layers}")
        print(f"Stretching factor : {args.stretching}")
        print(f"First layer height: {h1:.6e} m")
        print(f"Last layer height : {layers[-1]['thickness']:.6e} m")
        print(f"Total thickness   : {h_total:.6e} m")
        print("-" * 65)
        print(f"{'Layer':<6}{'Thickness (m)':<18}{'Cumulative (m)':<18}{'Growth Ratio':<12}")
        print("-" * 65)
        for row in layers:
            print(
                f"{row['layer']:<6}{row['thickness']:<18.6e}{row['cumulative']:<18.6e}{row['ratio_to_prev']:<12.2f}"
            )
        print("=" * 65)

        if args.code:
            thick_mode = "all" if args.first_height is None else "first"
            thick_val = f"{h_total} [m]" if thick_mode == "all" else f"{h1} [m]"
            code = generate_code_snippet(
                args.layers,
                args.stretching,
                thick_mode,
                thick_val,
                args.corner,
                args.transdepth,
                args.selection,
            )
            print("\nGenerated COMSOL Python/MPh Code:")
            print(code)
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
