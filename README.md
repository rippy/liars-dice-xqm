# Liars Dice Bot (Session Handoff)

This file is the "start here" for the next session.

## Current Status

- Bot is implemented in Python in `bot.py`.
- Local protocol checks pass via `./cyberleague bot test-local`.
- Unit tests exist in `test_bot.py` and pass.
- Staging pipeline was run successfully via `./cyberleague bot stage`.
- Latest deploy completed successfully via `./deploy`.
- Logging is disabled by default and only enabled locally via env var.

## Key Discoveries (Validated)

- The game context provides `my-dice`; we do not roll our own dice in bot code.
- `./cyberleague bot stage` performs build/test-local/upload/test-remote end to end.
- `test-local` validates handshake (`ping`/`pong`) and a sample move schema.
- The stage command output may say "View it online" without printing a URL in this environment.

## Bot Behavior (As Of This README)

- Ping handling:
  - If input has `ping`, bot returns `{"pong": <id>}`.
- Move logic:
  - Opening bid: chooses best-supported face among `[2, 3, 4, 5, 6]` using own dice plus wild 1s.
  - Mid-game: estimates probability that bids are true using binomial math against unknown opponent dice.
  - Challenges when prior bid is below `challenge_threshold`.
  - Otherwise finds legal higher bids and picks by score:
    - `score = probability + aggression * (quantity / 10)`
  - If best bid probability is below `min_bid_probability`, challenges.

## Current Policy Knobs

`DEFAULT_POLICY` in `bot.py`:

```python
DEFAULT_POLICY = {
    "challenge_threshold": 0.45,
    "min_bid_probability": 0.35,
    "aggression": 0.20,
}
```

Interpretation:

- `challenge_threshold` higher => challenge sooner.
- `min_bid_probability` higher => require safer own bids.
- `aggression` lower/negative => prefer smaller quantity increases (more conservative).

## Historical Policy Snapshot

We keep the previously deployed policy around in the simulator catalog so we do not lose its real Elo history.

```python
LEGACY_DEFAULT_POLICY = {
    "challenge_threshold": 0.55,
    "min_bid_probability": 0.45,
    "aggression": -0.15,
}
```

Known real Elo snapshots:

- `legacy_default_1309`: real Elo `1309`
- `deployed_default`: current live policy, real Elo not yet pinned in the catalog because it is the promoted version

## Logging Behavior

- File logging is gated by env var in `bot.py`:
  - logs only when `BOT_LOG_LOCAL=1`
- Local helper script `t` enables this automatically:

```bash
#!/usr/bin/env bash

rm -f ./input.txt
BOT_LOG_LOCAL=1 ../cyberleague bot test-local
```

This avoids writing `input.txt` in remote/staged runs.

## Commands You Will Actually Use

From this directory:

```bash
# Run unit tests
python3 -m unittest -v

# Run local protocol harness (no logging unless env var set)
./cyberleague bot test-local

# Run local harness with logging to input.txt
./t

# Stage pipeline (build -> local test -> upload -> remote test)
./cyberleague bot stage

# Deploy existing artifact when ready for competition
./cyberleague bot deploy
```

## Lightweight Tuning Workflow

`simulate.py` now does two jobs:

- compares named strategy profiles head-to-head
- runs policy grid search against the current baseline when requested

Named strategies currently tracked:

- `deployed_default`: current live `bot.DEFAULT_POLICY`
- `legacy_default_1309`: preserved historical policy with real Elo `1309`
- `timid_honest`: almost always truthful, only challenges when extremely confident the opponent is lying
- `always_lies`: prefers the least truthful bid path
- `opening_ones`: current live policy, but allows 1s in the opening bid
- `random_policy`: one random policy sampled from the DEFAULT_POLICY-style ranges
- `run_candidate`: the current candidate policy being evaluated for promotion

The simulator prints:

- win rates vs the live baseline
- round-robin head-to-head results
- estimated Elo for each strategy from the simulated pool
- real-vs-sim Elo comparisons for any cataloged config with a recorded real Elo

```bash
# Quick pass
python3 simulate.py --games 100 --seed 11 --skip-grid-search

# More stable pass
python3 simulate.py --games 1000 --seed 7 --print-policy
```

What it prints:

- Top policy candidates by win rate vs baseline.
- A ready-to-paste `DEFAULT_POLICY` block for `bot.py` when grid search is enabled.
- Strategy-by-strategy simulated Elo.
- Real-vs-sim Elo deltas for cataloged policies.

Current useful outcome from the last stable run:

- Candidate policy promoted into `bot.py`:
  - `challenge_threshold = 0.45`
  - `min_bid_probability = 0.35`
  - `aggression = 0.20`
- The preserved `legacy_default_1309` remains in the simulator catalog with its real Elo tracked.

## Test Coverage Today

In `test_bot.py`:

- Wild-1 counting behavior.
- Opening bid chooses expected face/quantity for sample hand.
- Challenge behavior on extreme unlikely bid.
- Returned bid is strictly higher than last bid.

## Suggested Next Session Plan

1. Add future deployed policies to the simulator catalog with their real Elo snapshot when known.
2. Run `python3 simulate.py --games 1000 --seed 7 --print-policy` for the next tuning pass.
3. Compare each candidate against both the live baseline and the historical Elo snapshots.
4. Re-run:
   - `python3 -m unittest -v`
   - `./cyberleague bot test-local`
   - `./cyberleague bot stage`
5. If staging is good, run `./deploy`.

## Reference: Rules and I/O Schema

### Liars Dice Rules

- Each player has 5 dice.
- Bids must strictly increase: higher quantity OR same quantity with higher face.
- Player may challenge instead of bidding.
- On reveal, bidder wins if actual count >= bid; else challenger wins.
- 1s are wild for non-1 face bids.

### Input Schema

```clojure
[:map
 [:my-id :int]
 [:my-dice [:vector {:min 5, :max 5} [:int {:min 1, :max 6}]]]
 [:history
  [:vector
   [:map
    [:player-id :int]
    [:move
     [:or
      [:map
       [:action [:= "bid"]]
       [:quantity [:int {:min 1, :max 10}]]
       [:face [:int {:min 1, :max 6}]]]
      [:map [:action [:= "challenge"]]]]]]]]]
```

### Output Schema

```clojure
[:or
 [:map
  [:action [:= "bid"]]
  [:quantity [:int {:min 1, :max 10}]]
  [:face [:int {:min 1, :max 6}]]]
 [:map [:action [:= "challenge"]]]]
```
