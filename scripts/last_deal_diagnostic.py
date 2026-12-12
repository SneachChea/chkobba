"""Diagnostic hors jeu : les décisions de dernière donne de Difficile au solveur exact.

Rejoue chaque partie du duel Moyen–Difficile de référence ; à chaque décision
de dernière donne avec plusieurs coups légaux, on compare :

- le coup réellement joué par Difficile (minimax exact depuis b3caffd) ;
- le coup qu'aurait joué la version d'avant (échantillonnage Monte Carlo) ;
- le meilleur coup selon le solveur exact (`_endgame_values`).

Les valeurs sont (issue de partie, écart de points de manche), comparées dans
l'ordre lexicographique du solveur : une décision « sous-optimale » perd
d'abord l'issue, ensuite des points. Les pertes de points ne sont moyennées
que sur les décisions à issue égale. Les cartes cachées ne servent qu'à cette
analyse hors ligne : chaque IA ne lit que ce qu'elle peut déduire.

Usage :
    python3 scripts/last_deal_diagnostic.py \
        --reference docs/benchmarks/data/serie-20-reference.json \
        --json docs/benchmarks/data/serie-20-diagnostic-derniere-donnee.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from chkobba.ai import HardAI, _endgame_values, _legal_moves, make_ai
from chkobba.engine import Game

from _pre_minimax import load_pre_minimax_ai


def replay_game(record: dict, make_old_ai) -> tuple[list[dict], bool]:
    """Rejoue une partie du duel et collecte ses décisions de dernière donne."""
    seed = record["seed"]
    level0, level1 = record["levels"]
    game = Game(seed)
    ais = [
        make_ai(level0, seed=seed + 1_000_003),
        make_ai(level1, seed=seed + 2_000_006),
    ]
    hard_seat = record["levels"].index("difficile")
    decisions: list[dict] = []

    while game.phase != "game_over":
        if game.phase == "round_over":
            game.new_round()
        starter = game.starter
        while True:
            keep = ais[starter].keep_cut(game.cut_card)
            if game.choose_cut(keep):
                break
        while game.phase == "playing":
            player = game.turn
            if player == hard_seat and game.is_last_deal and not game.deck:
                moves = _legal_moves(game, player)
                unseen = HardAI._unseen_cards(game, player)
                if len(moves) > 1 and len(unseen) == len(game.hands[1 - player]):
                    values = _endgame_values(game, player, unseen, moves)
                    optimal = max(values, key=values.__getitem__)
                    played = ais[player].choose(game, player)
                    old_choice = make_old_ai(seed, game.round_number).choose(
                        game, player
                    )
                    decisions.append(
                        {
                            "seed": seed,
                            "round": game.round_number,
                            "optimal_value": list(values[optimal]),
                            "played_value": list(values[played]),
                            "old_value": list(values[old_choice]),
                        }
                    )
                    game.play(player, *played)
                    continue
            card, capture = ais[player].choose(game, player)
            game.play(player, card, capture)

    matches = (
        [level0, level1][game.round_result.winner] == record["winner"]
        and list(game.scores) == record["scores"]
    )
    return decisions, matches


def summarize(decisions: list[dict]) -> dict:
    """Bilan : sous-optimalités et pertes, pour le coup joué et l'ancien choix."""
    played_bad = [
        d for d in decisions if d["played_value"] != d["optimal_value"]
    ]
    old_bad = [d for d in decisions if d["old_value"] != d["optimal_value"]]
    old_lost = [
        d["optimal_value"][1] - d["old_value"][1]
        for d in old_bad
        if d["old_value"][0] == d["optimal_value"][0]
    ]
    count = len(decisions)
    return {
        "decisions": count,
        "played_suboptimal": len(played_bad),
        "played_outcome_worse": sum(
            1 for d in played_bad if d["played_value"][0] < d["optimal_value"][0]
        ),
        "old_suboptimal": len(old_bad),
        "old_disagreement_rate": len(old_bad) / count if count else 0.0,
        "old_outcome_worse": sum(
            1 for d in old_bad if d["old_value"][0] < d["optimal_value"][0]
        ),
        "old_points_lost_mean": (
            sum(old_lost) / len(old_lost) if old_lost else 0.0
        ),
        "old_points_lost_max": max(old_lost, default=0),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reference",
        type=Path,
        required=True,
        help="rapport JSON v2 contenant le duel moyen–difficile",
    )
    parser.add_argument("--json", type=Path, help="écrit le diagnostic ici")
    args = parser.parse_args(argv)

    old = load_pre_minimax_ai()

    def make_old_ai(seed: int, round_number: int):
        return old.HardAI(seed=seed * 1_003 + round_number)

    reference = json.loads(args.reference.read_text(encoding="utf-8"))
    duel = next(
        d for d in reference["duels"] if set(d["levels"]) == {"moyen", "difficile"}
    )
    decisions: list[dict] = []
    mismatches: list[int] = []
    for record in duel["games"]:
        found, matches = replay_game(record, make_old_ai)
        decisions.extend(found)
        if not matches:
            mismatches.append(record["seed"])
    if mismatches:
        raise SystemExit(
            f"rejeu divergent du rapport de référence (graines {mismatches[:5]}…)"
        )

    summary = summarize(decisions)
    print(
        f"Diagnostic dernière donne — {len(duel['games'])} parties rejouées, "
        f"{summary['decisions']} décisions analysées"
    )
    print(
        f"  coups joués sous-optimaux (minimax) : {summary['played_suboptimal']} "
        f"({summary['played_outcome_worse']} perdaient l'issue de partie)"
    )
    print(
        f"  choix de l'ancienne version sous-optimaux : {summary['old_suboptimal']} "
        f"({100 * summary['old_disagreement_rate']:.1f} % des décisions, "
        f"{summary['old_outcome_worse']} perdaient l'issue)"
    )
    print(
        f"  points de manche perdus par l'ancienne version (issue égale) : "
        f"{summary['old_points_lost_mean']:.2f} en moyenne, "
        f"{summary['old_points_lost_max']} au pire"
    )
    if args.json:
        args.json.write_text(
            json.dumps(
                {"summary": summary, "decisions": decisions},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
