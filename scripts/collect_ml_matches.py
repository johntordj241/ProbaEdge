"""Run a prospective ProbaEdge collection on selected competitions."""

from __future__ import annotations

import argparse
import json
import sqlite3
import time
from pathlib import Path

from utils.ml_collection import DEFAULT_DB, collect, export_finished, resolve_favorites


def _scope(value: str) -> tuple[int, int]:
    try:
        league, season = (int(part) for part in value.split(":"))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Format attendu : ID:Saison, par exemple 61:2026.") from exc
    if league <= 0 or not 1900 <= season <= 2100:
        raise argparse.ArgumentTypeError("Identifiant ou saison invalide.")
    return league, season


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("run", help="Enregistrer les nouveaux matchs et leurs résultats.")
    group = run.add_mutually_exclusive_group(required=True)
    group.add_argument("--favorites", action="store_true", help="Utiliser Profil → Compétitions favorites.")
    group.add_argument("--competition", type=_scope, action="append", help="ID:Saison (option répétable).")
    run.add_argument("--profile", type=Path, default=Path("data/profile.json"))
    run.add_argument("--horizon-hours", type=int, default=24)
    run.add_argument("--interval-minutes", type=int, help="Relancer dans ce processus, minimum 15 minutes.")
    export = sub.add_parser("export", help="Exporter les matchs clôturés vers un nouveau fichier CSV.")
    export.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.action == "export":
        try:
            count = export_finished(args.db, args.destination)
        except (OSError, ValueError, sqlite3.Error) as exc:
            parser.exit(1, f"Export impossible : {exc}\n")
        print(f"{count} matchs exportés vers {args.destination}")
        return
    if args.interval_minutes is not None and args.interval_minutes < 15:
        parser.error("--interval-minutes doit être au moins égal à 15.")
    try:
        scopes = resolve_favorites(args.profile) if args.favorites else args.competition
        print("Périmètre : " + ", ".join(f"{league}:{season}" for league, season in scopes), flush=True)
        intensity_weights = None
        if args.profile.is_file():
            profile = json.loads(args.profile.read_text(encoding="utf-8-sig"))
            from utils.profile import _normalize_intensity_weights
            if isinstance(profile, dict):
                intensity_weights = _normalize_intensity_weights(profile.get("intensity_weights"))
        while True:
            result = collect(
                args.db, scopes, horizon_hours=args.horizon_hours,
                intensity_weights=intensity_weights,
            )
            print(json.dumps(result, ensure_ascii=False), flush=True)
            if args.interval_minutes is None:
                if result["changes"].get("unavailable_fixtures") or result["changes"].get("unavailable_standings"):
                    parser.exit(1, "Collecte incomplète : données API indisponibles.\n")
                break
            time.sleep(args.interval_minutes * 60)
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        parser.exit(1, f"Collecte impossible : {exc}\n")
    except KeyboardInterrupt:
        print("\nCollecte arrêtée.")


if __name__ == "__main__":
    main()
