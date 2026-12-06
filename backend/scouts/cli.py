"""CronJob CLI entrypoint for scheduled M4 scouting."""

from __future__ import annotations

import argparse
import asyncio
import json

from backend.scouts.connectors import M5ProxyClient
from backend.scouts.main import ScoutService
from backend.scouts.schemas import ScoutRequestDTO


async def _run_cli(source: str, query: str, limit: int) -> None:
    svc = ScoutService(M5ProxyClient())
    res = await svc.run_scouts(
        ScoutRequestDTO(query=query, sources=[source], limit_per_source=limit)
    )
    print(json.dumps(res, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Greenlight M4 Scheduled Scout Runner")
    parser.add_argument(
        "--source",
        required=True,
        choices=["hn", "github", "reddit", "yc", "producthunt"],
    )
    parser.add_argument("--query", default="")
    parser.add_argument("--limit", type=int, default=25)
    args = parser.parse_args()
    asyncio.run(_run_cli(args.source, args.query, args.limit))


if __name__ == "__main__":
    main()
