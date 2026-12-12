"""Témoin du minimax : le duel Moyen–Difficile rejoué avec l'ia.py d'avant b3caffd.

La version parente (échantillonnage Monte Carlo en dernière donne, sans
solveur exact) est enregistrée sous le niveau « difficile-sans-minimax »,
joue la même série v2 et les mêmes indices que le duel de référence, puis la
comparaison appariée est imprimée. L'ancien module ne lit que des
informations publiques, comme le niveau courant.

Usage :
    python3 scripts/witness_minimax.py --rounds 250 --seed 20 \
        --reference docs/benchmarks/data/serie-20-reference.json \
        --json docs/benchmarks/data/serie-20-temoin-minimax.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from chkobba import ai
from chkobba.championship import (
    _format_comparison,
    compare_duels,
    duel_stats,
    run_championship,
)

from _pre_minimax import load_pre_minimax_ai


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, required=True, help="paires par duel")
    parser.add_argument(
        "--seed", type=int, required=True, help="série v2, identique à la référence"
    )
    parser.add_argument(
        "--reference",
        type=Path,
        required=True,
        help="rapport JSON v2 contenant le duel moyen–difficile courant",
    )
    parser.add_argument("--json", type=Path, help="écrit le rapport du témoin ici")
    args = parser.parse_args(argv)

    old = load_pre_minimax_ai()
    ai.LEVELS["difficile-sans-minimax"] = old.HardAI
    report = run_championship(
        rounds=args.rounds,
        seed=args.seed,
        levels=("moyen", "difficile-sans-minimax"),
        protocol="v2",
    )

    reference = json.loads(args.reference.read_text(encoding="utf-8"))
    ref_duel = next(
        duel
        for duel in reference["duels"]
        if set(duel["levels"]) == {"moyen", "difficile"}
    )
    comparison = compare_duels(ref_duel, report["duels"][0])
    stats = duel_stats(report["duels"][0])

    first, second = stats["levels"]
    print(
        f"Témoin sans minimax — série {args.seed}, {args.rounds} paires "
        f"({stats['games']} parties)"
    )
    print(
        f"victoires : {first} {100 * stats['win_rate'][first]:.1f} % · "
        f"{second} {100 * stats['win_rate'][second]:.1f} %"
    )
    print()
    print(_format_comparison(comparison))

    if args.json:
        args.json.write_text(
            json.dumps(
                {"witness": report, "comparison": comparison},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
