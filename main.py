"""Regenerate the final visualization collection from the repository's raw data."""
from pathlib import Path

from analysis.data_processing import build_visualization_data
from analysis.visualize import export_collection


def main():
    root = Path(__file__).resolve().parent
    neighborhoods, buildings = build_visualization_data(root / "data" / "raw")
    export_collection(neighborhoods, buildings, root / "visualizations")


if __name__ == "__main__":
    main()
