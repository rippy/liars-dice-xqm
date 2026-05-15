import json
import math
import os
import sys


DEFAULT_POLICY = {
    "challenge_threshold": 0.45,
    "min_bid_probability": 0.35,
    "aggression": 0.20,
}


def log(s):
    if os.getenv("BOT_LOG_LOCAL") != "1":
        return
    with open("input.txt", "a") as file:
        file.write(json.dumps(s))
        file.write("\n\n")


def effective_count(face, dice):
    ones = sum(1 for d in dice if d == 1)
    if face == 1:
        return ones
    return ones + sum(1 for d in dice if d == face)


def per_die_hit_probability(face):
    if face == 1:
        return 1.0 / 6.0
    return 2.0 / 6.0


def probability_bid_true(quantity, face, my_dice, opp_dice=5):
    my_hits = effective_count(face, my_dice)
    needed_from_opp = quantity - my_hits
    if needed_from_opp <= 0:
        return 1.0
    if needed_from_opp > opp_dice:
        return 0.0

    p = per_die_hit_probability(face)
    prob = 0.0
    for k in range(needed_from_opp, opp_dice + 1):
        prob += math.comb(opp_dice, k) * (p**k) * ((1 - p) ** (opp_dice - k))
    return prob


def get_last_bid(history):
    for entry in reversed(history):
        move = entry.get("move", {})
        if move.get("action") == "bid":
            return move
    return None


def legal_bids_after(last_bid):
    if not last_bid:
        return [
            {"action": "bid", "quantity": q, "face": f}
            for q in range(1, 11)
            for f in range(1, 7)
        ]

    lq = last_bid["quantity"]
    lf = last_bid["face"]
    bids = []
    for q in range(1, 11):
        for f in range(1, 7):
            if q > lq or (q == lq and f > lf):
                bids.append({"action": "bid", "quantity": q, "face": f})
    return bids


def opening_bid(my_dice):
    # Prefer the face with strongest support from our dice + wilds.
    opening_faces = [2, 3, 4, 5, 6]
    best_face = opening_faces[0]
    best_support = -1
    for face in opening_faces:
        support = effective_count(face, my_dice)
        if support > best_support:
            best_support = support
            best_face = face

    quantity = max(1, min(10, best_support))
    return {"action": "bid", "quantity": quantity, "face": best_face}


def choose_move(game_input, policy=None):
    effective_policy = dict(DEFAULT_POLICY)
    if policy:
        effective_policy.update(policy)

    my_dice = game_input["my-dice"]
    history = game_input.get("history", [])
    last_bid = get_last_bid(history)

    if not last_bid:
        return opening_bid(my_dice)

    last_prob = probability_bid_true(last_bid["quantity"], last_bid["face"], my_dice)
    if last_prob < effective_policy["challenge_threshold"]:
        return {"action": "challenge"}

    candidates = legal_bids_after(last_bid)
    if not candidates:
        return {"action": "challenge"}

    scored = []
    for bid in candidates:
        p = probability_bid_true(bid["quantity"], bid["face"], my_dice)
        score = p + (effective_policy["aggression"] * (bid["quantity"] / 10.0))
        scored.append((score, p, -bid["quantity"], bid["face"], bid))

    scored.sort(reverse=True)
    best = scored[0]
    best_p = best[1]
    best_bid = best[4]

    if best_p < effective_policy["min_bid_probability"]:
        return {"action": "challenge"}
    return best_bid


def main():
    data = sys.stdin.read()
    game_input = json.loads(data)
    log(game_input)

    if "ping" in game_input:
        ping_id = game_input["ping"]
        print(json.dumps({"pong": ping_id}))
        return

    print(json.dumps(choose_move(game_input)))


if __name__ == "__main__":
    main()
