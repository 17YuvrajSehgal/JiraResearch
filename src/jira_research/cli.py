from __future__ import annotations

import argparse
import json

from .config import load_config
from .ingest import export_tawos_tickets
from .pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the Jira-to-runtime research prototype.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run the end-to-end research pipeline.")
    run_parser.add_argument("--config", required=True, help="Path to the TOML experiment config.")

    inventory_parser = subparsers.add_parser(
        "inventory",
        help="Run the pipeline and print the inventory section only.",
    )
    inventory_parser.add_argument("--config", required=True, help="Path to the TOML experiment config.")

    tawos_parser = subparsers.add_parser(
        "export-tawos",
        help="Extract canonical ticket JSON from a live TAWOS MySQL database.",
    )
    tawos_parser.add_argument("--config", required=True, help="Path to the TOML experiment config.")
    tawos_parser.add_argument("--output", required=True, help="Destination JSON file.")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    config = load_config(args.config)
    if args.command == "export-tawos":
        output = export_tawos_tickets(config.tawos, args.output)
        print(json.dumps({"output": str(output)}, indent=2, sort_keys=True))
        return 0
    payload = run_pipeline(config)
    if args.command == "inventory":
        print(json.dumps(payload["inventory"], indent=2, sort_keys=True))
    else:
        print(
            json.dumps(
                {
                    "artifacts_dir": str(config.paths.artifacts_dir),
                    "mode": payload["mode"],
                    "alignment_metrics": payload["alignment_metrics"],
                    "downstream_metrics": payload["downstream_metrics"],
                },
                indent=2,
                sort_keys=True,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
