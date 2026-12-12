"""Championnat reproductible des IA de Chkobba."""
from __future__ import annotations

import argparse
import json
import math
import platform
import random
import subprocess
import time
from collections.abc import Sequence
from pathlib import Path

from .ai import BENCH_LEVELS, LEVELS, _legal_moves, make_ai
from .engine import Game

START_RATING = 1500.0
PRIOR_SIGMA = 400.0
DEFAULT_ROUNDS = 10
DEFAULT_SEED = 0
DEFAULT_LEVELS = tuple(LEVELS)
PROTOCOLS = ("v1", "v2")

# shortcut: en dessous, un écart apparié n'est affiché « établi » qu'à titre indicatif
MIN_ESTABLISHED_PAIRS = 10

# shortcut: plafond d'indices par série v2, largement au-delà de tout benchmark
_V2_INDEX_SPAN = 1_000_000


def v2_seed(series: int, index: int) -> int:
    """Graine d'une paire (série, indice) : injective et sans lien avec les niveaux."""
    if not 0 <= index < _V2_INDEX_SPAN:
        raise ValueError("l'indice de paire dépasse la plage du protocole v2")
    return series * _V2_INDEX_SPAN + index


CATEGORIES = ("carta", "dinari", "barmila", "saba")


def _round_record(game: Game, starter: int, cut_kept: bool) -> dict:
    """Copie JSON-safe du résultat d'une manche, telle que l'arbitre l'a calculée."""
    result = game.round_result
    return {
        "starter": starter,
        "cut_kept": cut_kept,
        "final_points": dict(result.final_points),
        "chkobbas": list(result.chkobba_counts),
        "points": list(result.points),
        "totals": list(result.totals),
    }


def round_point_components(round_entry: dict) -> dict[str, int]:
    """Décomposition signée (siège 0 moins siège 1) des points d'une manche."""
    leaders = round_entry["final_points"]
    parts = {
        category: 0 if leaders[category] is None else 1 if leaders[category] == 0 else -1
        for category in CATEGORIES
    }
    parts["chkobba"] = round_entry["chkobbas"][0] - round_entry["chkobbas"][1]
    return parts


def _percentile(sorted_values: list[float], fraction: float) -> float:
    """Percentile par rang le plus proche (méthode la plus simple à relire)."""
    rank = max(1, math.ceil(fraction * len(sorted_values)))
    return sorted_values[rank - 1]


def _timing_summary(sorted_ms: list[float]) -> dict:
    return {
        "median_ms": _percentile(sorted_ms, 0.5),
        "p95_ms": _percentile(sorted_ms, 0.95),
        "max_ms": sorted_ms[-1],
    }


def timing_stats(entries: list) -> dict:
    """Temps de décision par niveau : médiane, p95 et max, coups forcés isolés."""
    stats: dict[str, dict] = {}
    by_level: dict[str, list] = {}
    for level, deal, seconds, forced in entries:
        by_level.setdefault(level, []).append((deal, seconds * 1000.0, forced))
    for level, rows in by_level.items():
        values = sorted(seconds for _, seconds, _ in rows)
        free = sorted(seconds for _, seconds, forced in rows if not forced)
        by_deal = {}
        for deal in sorted({deal for deal, _, _ in rows}):
            deal_values = sorted(
                seconds for d, seconds, _ in rows if d == deal
            )
            by_deal[str(deal)] = {"moves": len(deal_values), **_timing_summary(deal_values)}
        stats[level] = {
            "moves": len(rows),
            "forced_moves": len(rows) - len(free),
            **_timing_summary(values),
            "non_forced": {"moves": len(free), **_timing_summary(free)} if free else None,
            "by_deal": by_deal,
        }
    return stats


def _environment() -> dict:
    """Révision du moteur et exécutable, pour archiver un benchmark."""
    try:
        revision = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        revision = "inconnue"
    return {
        "revision": revision,
        "python": platform.python_version(),
        "platform": platform.platform(),
    }


def _ai_parameters(levels: Sequence[str]) -> dict:
    """Classe et budget de simulation de chaque niveau engagé."""
    parameters = {}
    for level in levels:
        entry = {"class": BENCH_LEVELS[level.lower()].__name__}
        simulations = getattr(BENCH_LEVELS[level.lower()], "SIMULATIONS", None)
        if simulations is not None:
            entry["simulations"] = simulations
        parameters[level] = entry
    return parameters


def bootstrap_mean_ci(
    values: Sequence[float],
    draws: int = 10_000,
    seed: int = 0,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """Intervalle bootstrap à 95 % de la moyenne, tirages avec remise."""
    if not values:
        raise ValueError("aucune valeur à rééchantillonner")
    rng = random.Random(seed)
    size = len(values)
    means = []
    for _ in range(draws):
        total = 0.0
        for _ in range(size):
            total += values[rng.randrange(size)]
        means.append(total / size)
    means.sort()
    low = means[max(0, math.ceil(alpha / 2 * draws) - 1)]
    high = means[min(draws - 1, math.ceil((1 - alpha / 2) * draws) - 1)]
    return low, high


def duel_stats(duel: dict) -> dict:
    """Bilan d'un duel : victoires, sièges, points décomposés et chkobbas.

    Tout est signé du point de vue du premier niveau du duel ; les deux
    sièges d'une même paire partagent le même monde (même graine).
    """
    first, second = duel["levels"]
    wins = {first: 0, second: 0}
    seats = {first: {0: 0, 1: 0}, second: {0: 0, 1: 0}}
    made = {first: 0, second: 0}
    pair_wins: list[float] = []
    rounds_total = 0
    parts_total = dict.fromkeys((*CATEGORIES, "chkobba"), 0)

    for forward, backward in _validated_pairs(duel):
        pair_score = 0.0
        for game in (forward, backward):
            winner = game["winner"]
            wins[winner] += 1
            seats[winner][0 if game["levels"][0] == winner else 1] += 1
            if winner == first:
                pair_score += 1
            rounds_total += len(game["rounds"])
            seat_of_first = 0 if game["levels"][0] == first else 1
            for entry in game["rounds"]:
                parts = round_point_components(entry)
                sign = 1 if game["levels"][0] == first else -1
                for key, value in parts.items():
                    parts_total[key] += sign * value
                made[first] += entry["chkobbas"][seat_of_first]
                made[second] += entry["chkobbas"][1 - seat_of_first]
        pair_wins.append(pair_score / 2)

    low, high = bootstrap_mean_ci(pair_wins)
    games_count = 2 * duel["rounds"]
    diff = {
        key: value / rounds_total for key, value in parts_total.items()
    }
    diff["total"] = sum(diff.values())
    return {
        "levels": [first, second],
        "games": games_count,
        "rounds": rounds_total,
        "wins": wins,
        "win_rate": {
            first: wins[first] / games_count,
            second: wins[second] / games_count,
        },
        "ci95": {first: [low, high], second: [1 - high, 1 - low]},
        "seats": seats,
        "rounds_per_game": rounds_total / games_count,
        "point_diff_per_round": diff,
        "chkobba_made_per_game": {
            first: made[first] / games_count,
            second: made[second] / games_count,
        },
    }


def _validated_pairs(duel: dict) -> list[tuple[dict, dict]]:
    """Paires (aller, retour) d'un duel, structure et graines vérifiées.

    Un duel v2 doit contenir exactement 2×rounds parties, chaque paire sur la
    graine attendue v2_seed(série, départ + indice), sièges inversés.
    """
    rounds = duel["rounds"]
    games = duel["games"]
    if len(games) != 2 * rounds:
        raise ValueError(
            f"duel incomplet : {len(games)} parties pour {rounds} paires déclarées"
        )
    levels = list(duel["levels"])
    pairs: list[tuple[dict, dict]] = []
    for index in range(rounds):
        forward, backward = games[2 * index], games[2 * index + 1]
        expected = v2_seed(duel["series"], duel["start"] + index)
        if forward["seed"] != expected or backward["seed"] != expected:
            raise ValueError(
                f"graine inattendue à l'indice {index} : duel non conforme au protocole v2"
            )
        if forward["levels"] != levels or backward["levels"] != list(
            reversed(levels)
        ):
            raise ValueError(f"sièges incohérents à l'indice {index}")
        pairs.append((forward, backward))
    return pairs


def compare_duels(
    duel_a: dict,
    duel_b: dict,
    draws: int = 10_000,
    seed: int = 0,
) -> dict:
    """Comparaison appariée de deux variantes face au même adversaire.

    Les duels doivent partager série, départ, volume et graines ; seul le
    niveau de la variante diffère, au même siège face au même adversaire.
    """
    for key in ("series", "start", "rounds"):
        if duel_a.get(key) != duel_b.get(key):
            raise ValueError(f"les duels n'ont pas le même {key} : non appariés")
    if len(duel_a["games"]) != len(duel_b["games"]):
        raise ValueError("les duels n'ont pas le même nombre de parties")
    common = [level for level in duel_a["levels"] if level in duel_b["levels"]]
    if len(common) != 1:
        raise ValueError("exactement un niveau (la variante) doit différer")
    opponent = common[0]
    slot_a = duel_a["levels"].index(opponent)
    slot_b = duel_b["levels"].index(opponent)
    if slot_a != slot_b:
        raise ValueError("l'adversaire doit occuper le même siège dans les deux duels")
    variant_a = duel_a["levels"][1 - slot_a]
    variant_b = duel_b["levels"][1 - slot_b]
    if variant_a == variant_b:
        raise ValueError("les deux duels opposent les mêmes niveaux")

    # La conformité v2 de chaque fichier suffit : les deux attendent la même
    # graine à chaque indice (même série, départ et volume vérifiés plus haut).
    pairs_a = _validated_pairs(duel_a)
    pairs_b = _validated_pairs(duel_b)

    diffs: list[float] = []
    wins_a = wins_b = 0
    for (forward_a, backward_a), (forward_b, backward_b) in zip(pairs_a, pairs_b):
        pair_score = 0.0
        for game_a, game_b in ((forward_a, forward_b), (backward_a, backward_b)):
            if game_a["winner"] == variant_a:
                pair_score += 1
                wins_a += 1
            if game_b["winner"] == variant_b:
                pair_score -= 1
                wins_b += 1
        diffs.append(pair_score / 2)

    pairs = len(diffs)
    games_count = 2 * pairs
    low, high = bootstrap_mean_ci(diffs, draws=draws, seed=seed)
    return {
        "opponent": opponent,
        "variants": [variant_a, variant_b],
        "pairs": pairs,
        "win_rate": {variant_a: wins_a / games_count, variant_b: wins_b / games_count},
        "mean_diff_per_game": sum(diffs) / pairs,
        "ci95": [low, high],
        "disagreeing_pairs": sum(1 for value in diffs if value != 0),
        # Distribution sans variance observée : l'intervalle affiche une
        # certitude que le lot ne démontre pas.
        "degenerate": all(value == diffs[0] for value in diffs),
    }


def play_game(
    level0: str,
    level1: str,
    seed: int,
    timings: list | None = None,
) -> dict:
    """Joue une partie complète et retourne son résultat.

    `timings` reçoit (niveau, donne, secondes, coup_forcé) pour chaque coup ;
    il ne fait pas partie de l'enregistrement, qui reste reproductible.
    """
    game = Game(seed)
    # Trois flux distincts : le mélange, puis chaque siège.
    ais = [
        make_ai(level0, seed=seed + 1_000_003),
        make_ai(level1, seed=seed + 2_000_006),
    ]
    levels = (level0, level1)
    rounds: list[dict] = []
    while game.phase != "game_over":
        if game.phase == "round_over":
            game.new_round()
        starter = game.starter
        while True:
            cut_kept = ais[starter].keep_cut(game.cut_card)
            if game.choose_cut(cut_kept):
                break
        while game.phase == "playing":
            player = game.turn
            started = time.perf_counter()
            card, capture = ais[player].choose(game, player)
            elapsed = time.perf_counter() - started
            if timings is not None:
                timings.append(
                    (
                        levels[player],
                        game.deal_index,
                        elapsed,
                        len(_legal_moves(game, player)) == 1,
                    )
                )
            game.play(player, card, capture)
        rounds.append(_round_record(game, starter, cut_kept))
    return {
        "seed": seed,
        "levels": [level0, level1],
        "scores": list(game.scores),
        "winner": [level0, level1][game.round_result.winner],
        "rounds": rounds,
    }


def schedule(
    levels: Sequence[str], rounds: int, seed: int
) -> list[tuple[str, str, int]]:
    """Calendrier : chaque paire joue chaque graine dans les deux places."""
    games: list[tuple[str, str, int]] = []
    pairs = [(a, b) for index, a in enumerate(levels) for b in levels[index + 1 :]]
    block = len(pairs) * rounds
    for pair_index, (a, b) in enumerate(pairs):
        for index in range(rounds):
            game_seed = seed * block + pair_index * rounds + index
            games.append((a, b, game_seed))
            games.append((b, a, game_seed))
    return games


def _pairs(levels: Sequence[str]) -> list[tuple[str, str]]:
    return [
        (first, second)
        for index, first in enumerate(levels)
        for second in levels[index + 1 :]
    ]


def schedule_v2(
    levels: Sequence[str],
    rounds: int,
    start: int,
    seed: int,
) -> list[tuple[str, str, int]]:
    """Protocole v2 : chaque duel joue les indices start..start+rounds-1 de la série.

    Les graines ne dépendent que de (série, indice) : ajouter un niveau ou
    découper en tranches ne change aucune partie.
    """
    games: list[tuple[str, str, int]] = []
    for first, second in _pairs(levels):
        for index in range(start, start + rounds):
            game_seed = v2_seed(seed, index)
            games.append((first, second, game_seed))
            games.append((second, first, game_seed))
    return games


def _solve(matrix: Sequence[Sequence[float]], vector: Sequence[float]) -> list[float]:
    """Résout un petit système linéaire par élimination de Gauss."""
    size = len(vector)
    rows = [list(row) + [vector[index]] for index, row in enumerate(matrix)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(rows[row][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        value = rows[column][column]
        for row in range(column + 1, size):
            factor = rows[row][column] / value
            if factor:
                for index in range(column, size + 1):
                    rows[row][index] -= factor * rows[column][index]
    solution = [0.0] * size
    for row in range(size - 1, -1, -1):
        solution[row] = (
            rows[row][size]
            - sum(rows[row][col] * solution[col] for col in range(row + 1, size))
        ) / rows[row][row]
    return solution


def fit_elo(
    levels: Sequence[str],
    results: Sequence[tuple[str, str, str]],
    center: float = START_RATING,
    prior_sigma: float = PRIOR_SIGMA,
) -> dict[str, float]:
    """Cotes Elo par maximum a posteriori, indépendantes de l'ordre des parties."""
    levels = tuple(levels)
    if not levels:
        return {}
    index = {level: position for position, level in enumerate(levels)}
    size = len(levels)
    scale = 400.0
    coefficient = math.log(10) / scale
    values = [center] * size

    for _ in range(100):
        gradient = [-(value - center) / prior_sigma**2 for value in values]
        hessian = [[0.0] * size for _ in range(size)]
        for position in range(size):
            hessian[position][position] = -1.0 / prior_sigma**2
        for seat0, seat1, winner in results:
            first, second = index[seat0], index[seat1]
            p = 1.0 / (1.0 + 10 ** ((values[second] - values[first]) / scale))
            outcome = (1.0 if winner == seat0 else 0.0) - p
            gradient[first] += coefficient * outcome
            gradient[second] -= coefficient * outcome
            weight = coefficient**2 * p * (1.0 - p)
            hessian[first][first] -= weight
            hessian[second][second] -= weight
            hessian[first][second] += weight
            hessian[second][first] += weight

        step = _solve(hessian, [-value for value in gradient])
        values = [value + delta for value, delta in zip(values, step)]
        if max(abs(delta) for delta in step) < 1e-6:
            break
    else:
        raise RuntimeError("l'ajustement Elo n'a pas convergé")

    return {level: values[index[level]] for level in levels}


def run_championship(
    rounds: int = DEFAULT_ROUNDS,
    seed: int = DEFAULT_SEED,
    levels: Sequence[str] | None = None,
    protocol: str = "v1",
    start: int = 0,
) -> dict:
    """Joue le calendrier complet et retourne protocole, parties et cotes."""
    if rounds < 1:
        raise ValueError("le nombre d'allers-retours doit être au moins 1")
    if seed < 0:
        # Python ignore le signe d'une graine entière : une série négative
        # rejouerait les mondes de la série positive correspondante.
        raise ValueError("la graine (série en v2) doit être non négative")
    if start < 0:
        raise ValueError("l'indice de départ doit être positif")
    if protocol not in PROTOCOLS:
        raise ValueError(f"protocole inconnu : {protocol}")
    if protocol == "v1" and start:
        raise ValueError("l'indice de départ n'existe qu'avec le protocole v2")
    levels = tuple(levels or DEFAULT_LEVELS)
    unknown = [level for level in levels if level.lower() not in BENCH_LEVELS]
    if unknown:
        raise ValueError(f"niveaux inconnus : {', '.join(unknown)}")
    if protocol == "v1":
        games = [
            play_game(level0, level1, game_seed)
            for level0, level1, game_seed in schedule(levels, rounds, seed)
        ]
        results = [
            (game["levels"][0], game["levels"][1], game["winner"]) for game in games
        ]
        return {
            "protocol": {
                "version": 1,
                "levels": list(levels),
                "rounds": rounds,
                "seed": seed,
                "elo": {"center": START_RATING, "prior_sigma": PRIOR_SIGMA},
            },
            "games": games,
            "ratings": fit_elo(levels, results),
        }

    flat = schedule_v2(levels, rounds, start, seed)
    step = 2 * rounds
    duels = []
    timings: list = []
    for first, second in _pairs(levels):
        block, flat = flat[:step], flat[step:]
        games = [
            play_game(level0, level1, game_seed, timings)
            for level0, level1, game_seed in block
        ]
        duels.append(
            {
                "levels": [first, second],
                "series": seed,
                "start": start,
                "rounds": rounds,
                "games": games,
            }
        )
    results = [
        (game["levels"][0], game["levels"][1], game["winner"])
        for duel in duels
        for game in duel["games"]
    ]
    return {
        "protocol": {
            "version": 2,
            "levels": list(levels),
            "rounds": rounds,
            "seed": seed,
            "start": start,
            "elo": {"center": START_RATING, "prior_sigma": PRIOR_SIGMA},
        },
        "environment": _environment(),
        "ai": _ai_parameters(levels),
        "duels": duels,
        "ratings": fit_elo(levels, results),
        "timings": timing_stats(timings),
    }


def format_report(report: dict) -> str:
    """Rapport lisible : classement Elo et bilan de chaque duel."""
    protocol = report["protocol"]
    if protocol.get("version", 1) == 2:
        return _format_v2_report(report)
    games = report["games"]
    levels = report["protocol"]["levels"]
    ratings = report["ratings"]
    wins = dict.fromkeys(levels, 0)
    losses = dict.fromkeys(levels, 0)
    for game in games:
        winner = game["winner"]
        loser = game["levels"][1] if winner == game["levels"][0] else game["levels"][0]
        wins[winner] += 1
        losses[loser] += 1

    lines = [
        f"Championnat Chkobba — {len(levels)} niveaux, "
        f"graine {report['protocol']['seed']}, "
        f"{report['protocol']['rounds']} allers-retours par duel "
        f"({len(games)} parties)",
        "",
        "Classement Elo (moyenne 1500)",
    ]
    ranking = sorted(levels, key=lambda level: ratings[level], reverse=True)
    for position, level in enumerate(ranking, 1):
        lines.append(
            f"{position}. {level.capitalize():<10} {ratings[level]:5.0f}  "
            f"({wins[level]} V, {losses[level]} D)"
        )

    lines.extend(("", "Duels"))
    for index, first in enumerate(levels):
        for second in levels[index + 1 :]:
            pair = [game for game in games if set(game["levels"]) == {first, second}]
            first_wins = sum(1 for game in pair if game["winner"] == first)
            lines.append(
                f"{first.capitalize()} — {second.capitalize()} : "
                f"{first_wins}–{len(pair) - first_wins}"
            )
    return "\n".join(lines)


def _format_v2_report(report: dict) -> str:
    """Rapport v2 : Elo résumé, bilan détaillé de chaque duel, temps de décision."""
    protocol = report["protocol"]
    levels = tuple(protocol["levels"])
    ratings = report["ratings"]
    duels = report["duels"]
    wins = dict.fromkeys(levels, 0)
    losses = dict.fromkeys(levels, 0)
    games_count = 0
    for duel in duels:
        for game in duel["games"]:
            winner = game["winner"]
            loser = (
                game["levels"][1] if winner == game["levels"][0] else game["levels"][0]
            )
            wins[winner] += 1
            losses[loser] += 1
            games_count += 1

    lines = [
        f"Benchmark Chkobba v2 — série {protocol['seed']}, "
        f"{protocol['rounds']} paires par duel à partir de l'indice "
        f"{protocol['start']} ({games_count} parties)",
        "",
        "Classement Elo (moyenne 1500)",
    ]
    ranking = sorted(levels, key=lambda level: ratings[level], reverse=True)
    for position, level in enumerate(ranking, 1):
        lines.append(
            f"{position}. {level.capitalize():<10} {ratings[level]:5.0f}  "
            f"({wins[level]} V, {losses[level]} D)"
        )

    lines.extend(("", "Duels"))
    for duel in duels:
        stats = duel_stats(duel)
        first, second = stats["levels"]
        lines.append(
            f"{first.capitalize()} — {second.capitalize()} : "
            f"{stats['games']} parties"
        )
        rates = " · ".join(
            f"{level} {100 * stats['win_rate'][level]:.1f} % "
            f"[{100 * stats['ci95'][level][0]:.1f}–{100 * stats['ci95'][level][1]:.1f}]"
            for level in (first, second)
        )
        if duel["rounds"] < MIN_ESTABLISHED_PAIRS:
            rates += "  (lot réduit, intervalle indicatif)"
        lines.append(f"  victoires : {rates}")
        seats_first = stats["seats"][first]
        seats_second = stats["seats"][second]
        lines.append(
            f"  sièges : {first} {seats_first[0]} V en siège 0 / {seats_first[1]} en siège 1"
            f" · {second} {seats_second[0]} / {seats_second[1]}"
        )
        diff = stats["point_diff_per_round"]
        lines.append(
            f"  écart moyen de points par manche ({first} − {second}) : "
            f"{diff['total']:+.2f}"
        )
        lines.append(
            "    "
            + " · ".join(
                f"{key} {value:+.2f}"
                for key, value in diff.items()
                if key != "total"
            )
        )
        made = stats["chkobba_made_per_game"]
        lines.append(
            f"  chkobbas par partie : {first} {made[first]:.1f} · "
            f"{second} {made[second]:.1f}"
        )
        lines.append(f"  manches par partie : {stats['rounds_per_game']:.1f}")
        lines.append("")

    timings = report.get("timings")
    if timings:
        lines.append("Temps de décision (ms) — coups non forcés")
        lines.append(f"{'niveau':<12} {'coups':>6} {'médiane':>8} {'p95':>7} {'max':>7}")
        for level in levels:
            summary = timings.get(level)
            if not summary:
                continue
            # Repli sur l'ensemble des coups si aucun coup libre n'a été joué.
            free = summary["non_forced"] or summary
            lines.append(
                f"{level:<12} {free['moves']:>6} {free['median_ms']:>8.1f} "
                f"{free['p95_ms']:>7.1f} {free['max_ms']:>7.1f}"
            )
        lines.append("")
    return "\n".join(lines)


def _format_comparison(comparison: dict) -> str:
    """Bloc lisible d'une comparaison appariée entre deux variantes."""
    variant_a, variant_b = comparison["variants"]
    low, high = comparison["ci95"]
    separated = low > 0 or high < 0
    informative = (
        comparison["pairs"] >= MIN_ESTABLISHED_PAIRS and not comparison["degenerate"]
    )
    if separated and informative:
        verdict = "gain établi"
    elif separated and comparison["pairs"] < MIN_ESTABLISHED_PAIRS:
        verdict = "lot trop petit pour affirmer un gain : à confirmer sur un volume plus grand"
    elif separated:
        verdict = "distribution dégénérée : écart sans variance observée, à confirmer"
    else:
        verdict = "gain non établi (l'intervalle contient 0)"
    return "\n".join(
        [
            f"Comparaison appariée — adversaire : {comparison['opponent'].capitalize()}",
            f"{variant_a} contre {variant_b} : {comparison['pairs']} paires "
            f"({2 * comparison['pairs']} parties)",
            f"  victoires : {variant_a} "
            f"{100 * comparison['win_rate'][variant_a]:.1f} % · {variant_b} "
            f"{100 * comparison['win_rate'][variant_b]:.1f} %",
            f"  écart de taux de victoire par partie : "
            f"{100 * comparison['mean_diff_per_game']:+.1f} pts "
            f"([{100 * low:+.1f}, {100 * high:+.1f}] à 95 %)",
            f"  paires divergentes : {comparison['disagreeing_pairs']}/{comparison['pairs']}",
            f"  {verdict}",
        ]
    )


def _run_compare(paths: tuple[Path, Path]) -> None:
    """Compare les duels appariés de deux rapports JSON v2."""
    reports = []
    for path in paths:
        report = json.loads(path.read_text(encoding="utf-8"))
        if report.get("protocol", {}).get("version") != 2:
            raise SystemExit(
                f"{path} : seuls les rapports du protocole v2 peuvent être comparés"
            )
        reports.append(report)
    comparisons = []
    for duel_a in reports[0].get("duels", []):
        for duel_b in reports[1].get("duels", []):
            try:
                comparisons.append(compare_duels(duel_a, duel_b))
            except ValueError:
                continue
    if not comparisons:
        raise SystemExit(
            "aucun duel apparié entre ces rapports "
            "(série, départ, volume ou adversaire distincts)"
        )
    for comparison in comparisons:
        print(_format_comparison(comparison))


def main(argv: list[str] | None = None) -> None:
    """Commande `chkobba-bench` : championnat, rapport et export JSON."""
    parser = argparse.ArgumentParser(
        description="Championnat reproductible des IA de Chkobba."
    )
    parser.add_argument(
        "--rounds",
        type=int,
        default=DEFAULT_ROUNDS,
        help=f"allers-retours par duel ; en v2, paires par duel (défaut : {DEFAULT_ROUNDS})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=f"graine (v1) ou numéro de série (v2) (défaut : {DEFAULT_SEED})",
    )
    parser.add_argument(
        "--protocol",
        choices=PROTOCOLS,
        default="v1",
        help="v1 : calendrier historique ; v2 : paires stables partagées (défaut : v1)",
    )
    parser.add_argument(
        "--levels",
        help="niveaux participants, séparés par des virgules (défaut : tous)",
    )
    parser.add_argument(
        "--start",
        type=int,
        default=0,
        help="indice de la première paire, protocole v2 uniquement (défaut : 0)",
    )
    parser.add_argument(
        "--json",
        type=Path,
        help="écrit le protocole et les résultats dans ce fichier JSON",
    )
    parser.add_argument(
        "--compare",
        nargs=2,
        type=Path,
        metavar=("RAPPORT_A", "RAPPORT_B"),
        help="compare les duels appariés de deux rapports JSON v2, sans jouer",
    )
    args = parser.parse_args(argv)
    if args.compare:
        _run_compare(args.compare)
        return
    levels = (
        [name.strip() for name in args.levels.split(",")] if args.levels else None
    )

    started = time.perf_counter()
    try:
        report = run_championship(
            args.rounds,
            args.seed,
            levels=levels,
            protocol=args.protocol,
            start=args.start,
        )
    except ValueError as error:
        parser.error(str(error))
    elapsed = time.perf_counter() - started
    print(format_report(report))
    print(f"\nDurée : {elapsed:.1f} s")
    if args.json:
        args.json.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
