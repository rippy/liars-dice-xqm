import argparse
import math
import random

import bot


RUN_CANDIDATE_POLICY = {
    "challenge_threshold": 0.45,
    "min_bid_probability": 0.35,
    "aggression": 0.20,
}


LEGACY_DEFAULT_POLICY = {
    "challenge_threshold": 0.55,
    "min_bid_probability": 0.45,
    "aggression": -0.15,
}


KNOWN_STRATEGY_CONFIG_SPECS = [
    {
        "name": "deployed_default",
        "label": "deployed_default",
        "type": "policy",
        "policy_source": "bot_default",
        "real_elo": None,
    },
    {
        "name": "legacy_default_1309",
        "label": "legacy_default_1309",
        "type": "policy",
        "policy_source": "legacy_default",
        "real_elo": 1309.0,
    },
    {
        "name": "timid_honest",
        "label": "timid_honest",
        "type": "custom",
        "choose_name": "timid_honest_move",
        "real_elo": None,
    },
    {
        "name": "always_lies",
        "label": "always_lies",
        "type": "custom",
        "choose_name": "always_lies_move",
        "real_elo": None,
    },
    {
        "name": "opening_ones",
        "label": "opening_ones",
        "type": "policy",
        "policy_source": "bot_default",
        "opening_mode": "allow_ones",
        "real_elo": None,
    },
    {
        "name": "random_policy",
        "label": "random_policy",
        "type": "policy",
        "policy": None,
        "real_elo": None,
    },
    {
        "name": "run_candidate",
        "label": "run_candidate",
        "type": "policy",
        "policy_source": "run_candidate",
        "real_elo": None,
    },
]


def roll_dice(rng, count=5):
    return [rng.randint(1, 6) for _ in range(count)]


def resolve_bid(bid, bidder_dice, challenger_dice):
    face = bid["face"]
    quantity = bid["quantity"]

    total = 0
    for d in bidder_dice + challenger_dice:
        if face == 1:
            if d == 1:
                total += 1
        else:
            if d == 1 or d == face:
                total += 1
    return total >= quantity


def choose_with_policy(player_id, my_dice, history, policy):
    game_input = {"my-id": player_id, "my-dice": my_dice, "history": history}
    return bot.choose_move(game_input, policy=policy)


def opening_bid_allow_ones(my_dice):
    opening_faces = [1, 2, 3, 4, 5, 6]
    best_face = opening_faces[0]
    best_support = -1
    for face in opening_faces:
        support = bot.effective_count(face, my_dice)
        if support > best_support:
            best_support = support
            best_face = face

    quantity = max(1, min(10, best_support))
    return {"action": "bid", "quantity": quantity, "face": best_face}


def timid_honest_move(game_input):
    my_dice = game_input["my-dice"]
    history = game_input.get("history", [])
    last_bid = bot.get_last_bid(history)

    if not last_bid:
        opening_faces = [2, 3, 4, 5, 6]
        best_face = opening_faces[0]
        best_support = -1
        for face in opening_faces:
            support = bot.effective_count(face, my_dice)
            if support > best_support:
                best_support = support
                best_face = face
        quantity = max(1, min(10, best_support))
        return {"action": "bid", "quantity": quantity, "face": best_face}

    last_prob = bot.probability_bid_true(
        last_bid["quantity"], last_bid["face"], my_dice
    )
    if last_prob < 0.05:
        return {"action": "challenge"}

    truthful_bids = []
    for bid in bot.legal_bids_after(last_bid):
        if bid["quantity"] <= bot.effective_count(bid["face"], my_dice):
            truthful_bids.append(bid)

    if not truthful_bids:
        return {"action": "challenge"}

    truthful_bids.sort(key=lambda b: (b["quantity"], b["face"]))
    return truthful_bids[0]


def always_lies_move(game_input):
    my_dice = game_input["my-dice"]
    history = game_input.get("history", [])
    last_bid = bot.get_last_bid(history)

    if not last_bid:
        faces = [1, 2, 3, 4, 5, 6]
        supports = sorted((bot.effective_count(face, my_dice), face) for face in faces)
        support, face = supports[0]
        quantity = min(10, support + 1)
        return {"action": "bid", "quantity": quantity, "face": face}

    candidates = bot.legal_bids_after(last_bid)
    if not candidates:
        return {"action": "challenge"}

    scored = []
    for bid in candidates:
        prob_true = bot.probability_bid_true(bid["quantity"], bid["face"], my_dice)
        is_lie_from_my_view = bid["quantity"] > bot.effective_count(
            bid["face"], my_dice
        )
        scored.append(
            (prob_true, not is_lie_from_my_view, bid["quantity"], bid["face"], bid)
        )

    scored.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
    return scored[0][4]


def choose_with_strategy(player_id, my_dice, history, strategy):
    game_input = {"my-id": player_id, "my-dice": my_dice, "history": history}
    strategy_type = strategy["type"]

    if strategy_type == "policy":
        if strategy.get("opening_mode") == "allow_ones" and not bot.get_last_bid(
            history
        ):
            return opening_bid_allow_ones(my_dice)
        return bot.choose_move(game_input, policy=strategy["policy"])

    if strategy_type == "custom":
        return strategy["choose"](game_input)

    raise ValueError(f"Unknown strategy type: {strategy_type}")


def play_game(rng, strategy_a, strategy_b):
    dice_a = roll_dice(rng)
    dice_b = roll_dice(rng)

    # 0 = player A, 1 = player B
    current = rng.randint(0, 1)
    history = []

    for _turn in range(60):
        if current == 0:
            move = choose_with_strategy(0, dice_a, history, strategy_a)
        else:
            move = choose_with_strategy(1, dice_b, history, strategy_b)

        if move["action"] == "challenge":
            if not history:
                # Invalid challenge with no prior bid. Count as immediate loss.
                return 1 - current

            last_bid_entry = history[-1]
            last_bid = last_bid_entry["move"]
            bidder = last_bid_entry["player-id"]
            bid_true = resolve_bid(last_bid, dice_a, dice_b)

            if bid_true:
                return bidder
            return current

        history.append({"player-id": current, "move": move})
        current = 1 - current

    # Safety fallback if no challenge occurs.
    last_bid_entry = history[-1]
    last_bid = last_bid_entry["move"]
    bidder = last_bid_entry["player-id"]
    bid_true = resolve_bid(last_bid, dice_a, dice_b)
    if bid_true:
        return bidder
    return 1 - bidder


def run_match(rng, games, strategy_a, strategy_b):
    wins_a = 0
    for _ in range(games):
        winner = play_game(rng, strategy_a, strategy_b)
        if winner == 0:
            wins_a += 1
    return wins_a / games


def run_symmetric_match(rng, games, strategy_a, strategy_b):
    games_first = games // 2
    games_second = games - games_first

    wins_a_as_first = 0
    for _ in range(games_first):
        if play_game(rng, strategy_a, strategy_b) == 0:
            wins_a_as_first += 1

    wins_a_as_second = 0
    for _ in range(games_second):
        if play_game(rng, strategy_b, strategy_a) == 1:
            wins_a_as_second += 1

    return (wins_a_as_first + wins_a_as_second) / games


def grid_values(start, end, step):
    vals = []
    current = start
    while current <= end + 1e-9:
        vals.append(round(current, 4))
        current += step
    return vals


def format_default_policy_block(policy):
    return (
        "DEFAULT_POLICY = {\n"
        f'    "challenge_threshold": {policy["challenge_threshold"]:.2f},\n'
        f'    "min_bid_probability": {policy["min_bid_probability"]:.2f},\n'
        f'    "aggression": {policy["aggression"]:.2f},\n'
        "}"
    )


def run_policy_grid_search(rng, games, baseline_policy):
    challenge_values = grid_values(0.45, 0.65, 0.05)
    min_bid_values = grid_values(0.30, 0.55, 0.05)
    aggression_values = grid_values(-0.3, 0.2, 0.1)

    candidates = []
    for challenge_threshold in challenge_values:
        for min_bid_probability in min_bid_values:
            for aggression in aggression_values:
                policy = {
                    "challenge_threshold": challenge_threshold,
                    "min_bid_probability": min_bid_probability,
                    "aggression": aggression,
                }
                candidate_strategy = {"type": "policy", "policy": policy}
                baseline_strategy = {"type": "policy", "policy": baseline_policy}
                win_rate = run_symmetric_match(
                    rng,
                    games,
                    candidate_strategy,
                    baseline_strategy,
                )
                candidates.append((win_rate, policy))

    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates


def compute_round_robin_rates(rng, strategies, games_per_matchup):
    names = list(strategies.keys())
    rates = {name: {} for name in names}

    for i, left in enumerate(names):
        for right in names[i + 1 :]:
            rate = run_symmetric_match(
                rng,
                games_per_matchup,
                strategies[left],
                strategies[right],
            )
            rates[left][right] = rate
            rates[right][left] = 1.0 - rate
    return names, rates


def estimate_elo_ratings(
    strategy_names, round_robin_rates, iterations=60, k_factor=24.0
):
    ratings = {name: 1500.0 for name in strategy_names}

    for _ in range(iterations):
        deltas = {name: 0.0 for name in strategy_names}
        for i, left in enumerate(strategy_names):
            for right in strategy_names[i + 1 :]:
                actual_left = round_robin_rates[left][right]
                expected_left = 1.0 / (
                    1.0 + math.pow(10.0, (ratings[right] - ratings[left]) / 400.0)
                )
                delta = k_factor * (actual_left - expected_left)
                deltas[left] += delta
                deltas[right] -= delta
        for name in strategy_names:
            ratings[name] += deltas[name]

    return ratings


def print_real_elo_comparison(strategies, simulated_elos):
    known_configs = [
        (name, strategy)
        for name, strategy in strategies.items()
        if strategy.get("real_elo") is not None
    ]

    if not known_configs:
        return

    print("\nKnown configuration comparisons (real vs simulated Elo):")
    for name, strategy in known_configs:
        real_elo = strategy["real_elo"]
        simulated_elo = simulated_elos.get(name)
        if simulated_elo is None:
            continue
        delta = simulated_elo - real_elo
        print(
            f"- {name:14s} real_elo={real_elo:.1f} "
            f"sim_elo={simulated_elo:.1f} delta={delta:+.1f}"
        )


def build_strategy_from_config(config, random_policy, run_candidate_policy):
    strategy_type = config["type"]
    if strategy_type == "custom":
        strategy = {
            "type": "custom",
            "choose": globals()[config["choose_name"]],
        }
    elif config["name"] == "random_policy":
        strategy = {
            "type": "policy",
            "policy": random_policy,
        }
    else:
        policy_source = config.get("policy_source")
        if policy_source == "bot_default":
            policy = dict(bot.DEFAULT_POLICY)
        elif policy_source == "legacy_default":
            policy = dict(LEGACY_DEFAULT_POLICY)
        elif policy_source == "run_candidate":
            policy = dict(run_candidate_policy)
        else:
            policy = dict(run_candidate_policy)
        strategy = {
            "type": "policy",
            "policy": policy,
        }

    if config.get("opening_mode"):
        strategy["opening_mode"] = config["opening_mode"]
    if config.get("real_elo") is not None:
        strategy["real_elo"] = config["real_elo"]
    return strategy


def main():
    parser = argparse.ArgumentParser(
        description="Lightweight self-play tuning for liars-dice bot policy"
    )
    parser.add_argument(
        "--games", type=int, default=300, help="Games per candidate policy"
    )
    parser.add_argument("--seed", type=int, default=7, help="Random seed")
    parser.add_argument(
        "--print-policy",
        action="store_true",
        help="Print a ready-to-paste DEFAULT_POLICY block from the best candidate",
    )
    parser.add_argument(
        "--skip-grid-search",
        action="store_true",
        help="Only run named strategy simulations and skip policy grid search",
    )
    args = parser.parse_args()

    rng = random.Random(args.seed)
    baseline_policy = dict(bot.DEFAULT_POLICY)

    candidates = []
    run_candidate_policy = dict(RUN_CANDIDATE_POLICY)
    if not args.skip_grid_search:
        candidates = run_policy_grid_search(rng, args.games, baseline_policy)
        run_candidate_policy = dict(candidates[0][1])

    random_policy = {
        "challenge_threshold": round(rng.uniform(0.35, 0.80), 2),
        "min_bid_probability": round(rng.uniform(0.20, 0.65), 2),
        "aggression": round(rng.uniform(-0.40, 0.30), 2),
    }

    strategies = {}
    for config in KNOWN_STRATEGY_CONFIG_SPECS:
        strategies[config["name"]] = build_strategy_from_config(
            config,
            random_policy,
            run_candidate_policy,
        )

    print("Named strategy profiles:")
    for config in KNOWN_STRATEGY_CONFIG_SPECS:
        strategy = strategies[config["name"]]
        if config["name"] == "deployed_default":
            print(f"- {config['label']}: {strategy['policy']} real_elo=unknown")
        elif config["name"] == "legacy_default_1309":
            print(
                f"- legacy_default_1309: {strategy['policy']} "
                f"real_elo={strategy['real_elo']:.1f}"
            )
        elif config["name"] == "timid_honest":
            print("- timid_honest: custom (never lies, rare challenges)")
        elif config["name"] == "always_lies":
            print("- always_lies: custom (prefers lowest-truth bids)")
        elif config["name"] == "opening_ones":
            print("- opening_ones: deployed policy, but allows ones in opening bid")
        elif config["name"] == "random_policy":
            print(f"- random_policy: {strategy['policy']}")
        elif config["name"] == "run_candidate":
            if args.skip_grid_search:
                print(f"- run_candidate: {strategy['policy']} (fallback, grid skipped)")
            else:
                print(
                    f"- run_candidate: {strategy['policy']} (auto from best grid candidate)"
                )

    print("\nWin rates vs deployed_default (symmetric seats):")
    for name, strategy in strategies.items():
        if name == "deployed_default":
            continue
        win_rate = run_symmetric_match(
            rng,
            args.games,
            strategy,
            strategies["deployed_default"],
        )
        print(f"- {name:14s} win_rate={win_rate:.3f}")

    round_robin_games = max(50, args.games // 2)
    strategy_names, round_robin_rates = compute_round_robin_rates(
        rng,
        strategies,
        round_robin_games,
    )

    print("\nRound-robin (row strategy win rate vs column strategy):")
    header = " " * 16 + " ".join(f"{name:>14s}" for name in strategy_names)
    print(header)
    for row_name in strategy_names:
        row_values = []
        for col_name in strategy_names:
            if row_name == col_name:
                row_values.append("      ---      ")
                continue
            rate = round_robin_rates[row_name][col_name]
            row_values.append(f"{rate:14.3f}")
        print(f"{row_name:>16s} " + " ".join(row_values))

    elo_ratings = estimate_elo_ratings(strategy_names, round_robin_rates)
    print(
        "\nEstimated Elo from round-robin "
        f"(normalized simulation pool, {round_robin_games} games/matchup):"
    )
    sorted_ratings = sorted(elo_ratings.items(), key=lambda item: item[1], reverse=True)
    for rank, (name, rating) in enumerate(sorted_ratings, start=1):
        print(f"{rank:2d}. {name:14s} elo={rating:.1f}")

    print_real_elo_comparison(strategies, elo_ratings)

    print("\nKnown config registry:")
    for config in KNOWN_STRATEGY_CONFIG_SPECS:
        real_elo = config.get("real_elo")
        if real_elo is None:
            print(f"- {config['name']:14s} real_elo=unknown")
        else:
            sim_elo = elo_ratings.get(config["name"])
            if sim_elo is None:
                print(f"- {config['name']:14s} real_elo={real_elo:.1f}")
            else:
                print(
                    f"- {config['name']:14s} real_elo={real_elo:.1f} sim_elo={sim_elo:.1f}"
                )

    if args.skip_grid_search:
        return

    print("\nTop 10 policy candidates vs current baseline:")
    for idx, (win_rate, policy) in enumerate(candidates[:10], start=1):
        print(
            f"{idx:2d}. win_rate={win_rate:.3f} "
            f"challenge_threshold={policy['challenge_threshold']:.2f} "
            f"min_bid_probability={policy['min_bid_probability']:.2f} "
            f"aggression={policy['aggression']:.2f}"
        )

    candidate_win_rate = run_symmetric_match(
        rng,
        args.games,
        strategies["run_candidate"],
        strategies["deployed_default"],
    )
    print(f"\nRun candidate vs deployed_default: win_rate={candidate_win_rate:.3f}")

    if args.print_policy:
        best_win_rate, best_policy = candidates[0]
        print("\nRecommended DEFAULT_POLICY block for bot.py:")
        print(f"# best_win_rate_vs_baseline={best_win_rate:.3f}")
        print(format_default_policy_block(best_policy))


if __name__ == "__main__":
    main()
