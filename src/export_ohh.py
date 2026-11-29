import itertools
import json
import re
from collections import Counter

import pandas as pd

SEAT_ORDER = [
    "Lucas Jumalon", "Lauri Saaskilahti", "Michael Gagliano", "Mario Boos",
    "Greg Mueller", "Jamie Shaevel", "Han Feng", "Rami Hammoud", "Evagoras Evagorou",
]
START_STACKS = {
    "Lucas Jumalon": 194_000_000, "Rami Hammoud": 79_000_000,
    "Jamie Shaevel": 56_000_000, "Greg Mueller": 48_500_000,
    "Michael Gagliano": 46_500_000, "Mario Boos": 44_000_000,
    "Lauri Saaskilahti": 37_500_000, "Han Feng": 25_000_000,
    "Evagoras Evagorou": 22_500_000,
}
FIRST_BUTTON = "Han Feng"
DEFAULT_LEVELS = [
    (1, 1_000_000, 1_500_000, 1_500_000),
    (22, 1_000_000, 2_000_000, 2_000_000),
    (64, 1_000_000, 2_500_000, 2_500_000),
    (113, 1_500_000, 3_000_000, 3_000_000),
    (153, 2_000_000, 4_000_000, 4_000_000),
]
CHECKPOINTS = {
    109: {"Lucas Jumalon": 212_000_000, "Han Feng": 106_500_000,
          "Lauri Saaskilahti": 84_500_000, "Rami Hammoud": 45_500_000,
          "Michael Gagliano": 42_000_000, "Jamie Shaevel": 33_000_000,
          "Greg Mueller": 29_500_000},
    153: {"Lucas Jumalon": 328_000_000, "Lauri Saaskilahti": 225_000_000},
}
MANUAL_STACKS = {
    141: {"Lauri Saaskilahti": 59_500_000},
}
DAY_START_UTC = {1: "2026-08-04T02:00:00", 109: "2026-08-05T02:00:00",
                 153: "2026-08-06T02:00:00"}


def start_time(hand_no):
    from datetime import datetime, timedelta
    first = max(k for k in DAY_START_UTC if k <= hand_no)
    t = datetime.fromisoformat(DAY_START_UTC[first]) + timedelta(minutes=3 * (hand_no - first))
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")
TABLE_NAME = "WSOP Main Event Final Table"

STREETS = ["preflop", "flop", "turn", "river"]
GAME_ACTIONS = {"fold", "check", "call", "bet", "raise", "allin", "walk", "cover"}
RANKS = "23456789TJQKA"

def eval5(cards):
    rs = sorted((RANKS.index(c[0]) for c in cards), reverse=True)
    flush = len({c[1] for c in cards}) == 1
    uniq = sorted(set(rs), reverse=True)
    straight = None
    if len(uniq) == 5:
        if uniq[0] - uniq[4] == 4:
            straight = uniq[0]
        elif uniq == [12, 3, 2, 1, 0]:
            straight = 3
    groups = sorted(Counter(rs).items(), key=lambda kv: (-kv[1], -kv[0]))
    shape = [g[1] for g in groups]
    order = [g[0] for g in groups]
    if straight is not None and flush:
        return (8, straight)
    if shape == [4, 1]:
        return (7, *order)
    if shape == [3, 2]:
        return (6, *order)
    if flush:
        return (5, *rs)
    if straight is not None:
        return (4, straight)
    if shape == [3, 1, 1]:
        return (3, *order)
    if shape == [2, 2, 1]:
        return (2, *order)
    if shape == [2, 1, 1, 1]:
        return (1, *order)
    return (0, *rs)


def best_hand(cards):
    return max(eval5(c) for c in itertools.combinations(cards, 5))

def position_ok(text_pos, idx, bi, n):
    d = (bi - idx) % n
    sb = (bi + 1) % n if n > 2 else bi
    bb = (bi + 2) % n if n > 2 else (bi + 1) % n
    if text_pos == "small blind":
        return idx == sb
    if text_pos == "big blind":
        return idx == bb
    if text_pos == "button":
        return idx == bi
    if text_pos == "cutoff":
        return d == 1
    if text_pos == "hijack":
        return d == 2
    if text_pos == "under the gun":
        return d == n - 3
    if text_pos in ("early position", "middle position"):
        return idx not in (sb, bb) and d != 0
    return True

def simulate(hand_no, rows, hole, positions, level, act, bi, stacks):
    sb_amt, bb_amt, bba = level
    n = len(act)
    flags, out = [], []
    start = {p: stacks[p] for p in act}
    rem, put, cm = dict(start), {p: 0 for p in act}, {p: 0 for p in act}
    folded, allin = set(), set()
    state = {"cur": 0, "street": "preflop"}

    def rec(p, kind, amount=None):
        d = {"player": p, "actionType": kind, "street": state["street"]}
        if amount is not None:
            d["amount"] = int(amount)
        out.append(d)

    def commit(p, chips, to_street=True):
        chips = min(chips, rem[p])
        rem[p] -= chips
        put[p] += chips
        if to_street:
            cm[p] += chips
        if rem[p] == 0:
            allin.add(p)
        return chips

    if n < 2:
        return None, ["fewer than two players left"]
    sb_p = act[bi] if n == 2 else act[(bi + 1) % n]
    bb_p = act[(bi + 1) % n] if n == 2 else act[(bi + 2) % n]

    for p, tp in positions.items():
        if p in act and tp and not position_ok(tp, act.index(p), bi, n):
            flags.append(f"position mismatch: text says {p} was '{tp}'")

    ante_paid = {p: 0 for p in act}
    if bba:
        a = commit(bb_p, bba, to_street=False)
        ante_paid[bb_p] += a
        rec(bb_p, "postAnte", a)
    rec(sb_p, "postSB", commit(sb_p, sb_amt))
    rec(bb_p, "postBB", commit(bb_p, bb_amt))
    state["cur"] = max(cm.values())

    def order_from(i):
        return [act[(i + k) % n] for k in range(n)]

    listed = [r for r in rows if r["action"] in GAME_ACTIONS]
    by_street = {s: [r for r in listed if r["street"] == s] for s in STREETS}
    board_str = max((r["board"] for r in rows), key=lambda b: len(b.split()), default="")
    board = board_str.split()
    last_listed_street = max((i for i, s in enumerate(STREETS) if by_street[s]), default=0)
    walked = False

    for si, s in enumerate(STREETS):
        live = [p for p in act if p not in folded]
        if len(live) <= 1 or walked:
            break
        state["street"] = s
        if s != "preflop":
            for p in act:
                cm[p] = 0
            state["cur"] = 0
        first = (bi if n == 2 else (bi + 3) % n) if s == "preflop" else (bi + 1) % n
        pending = [p for p in order_from(first) if p not in folded and p not in allin]
        if s != "preflop" and len(pending) < 2:
            continue

        queue = list(by_street[s])
        while queue:
            r = queue.pop(0)
            if "[group]" in str(r.get("note", "")):
                grp = [r]
                while queue and "[group]" in str(queue[0].get("note", "")) \
                        and queue[0]["action"] == r["action"]:
                    grp.append(queue.pop(0))
                order = {q: i for i, q in enumerate(pending)}
                grp.sort(key=lambda x: order.get(x["player"], 99))
                for g in grp:
                    g["note"] = str(g["note"]).replace("[group]", "")
                queue = grp + queue
                r = queue.pop(0)
            if r["player"] == "(both)":
                queue = [dict(r, player=q) for q in pending] + queue
                continue
            p, a, amt = r["player"], r["action"], r["amount"]
            amt = None if pd.isna(amt) else int(amt)
            if p not in act:
                return None, [f"{p} is not at the table (busted or unknown) in a '{a}'"]
            if a == "fold" and (p in folded or p in allin or p not in pending):
                continue
            if p in folded or p in allin or p not in pending:
                return None, [f"out of turn: {p} '{a}' on {s}"]
            i = pending.index(p)
            for q in pending[:i]:
                if cm[q] < state["cur"]:
                    folded.add(q)
                    rec(q, "fold")
                else:
                    rec(q, "check")
            pending = pending[i + 1:]
            need = state["cur"] - cm[p]

            if a == "walk":
                for q in act:
                    if q != p:
                        folded.add(q)
                walked = True
                break
            if a == "fold":
                folded.add(p)
                rec(p, "fold")
            elif a == "check":
                if need > 0:
                    flags.append(f"{p} 'checked' facing a bet of {need}")
                    return None, flags
                rec(p, "check")
            elif a == "call":
                c = min(need, rem[p])
                if need == 0:
                    flags.append(f"{p} 'called' with nothing to call, treated as check")
                    rec(p, "check")
                else:
                    if amt and amt != c and c != rem[p]:
                        flags.append(f"call amount: text {amt}, computed {c} ({p})")
                    commit(p, c)
                    rec(p, "call", c)
            else:
                if a == "cover":
                    others = [cm[q] + rem[q] for q in act if q != p and q not in folded]
                    total = min(max(others), cm[p] + rem[p])
                    kind = "bet" if state["cur"] == 0 else "raise"
                elif a == "allin":
                    total = cm[p] + rem[p]
                    if amt and amt != total + ante_paid[p] and amt != total:
                        flags.append(f"{p} all-in: text says {amt}, tracked stack gives "
                                     f"{total + ante_paid[p]}")
                    kind = "call" if total <= state["cur"] else ("bet" if state["cur"] == 0 else "raise")
                else:
                    if amt is None:
                        pot = sum(put.values())
                        amt = cm[p] + max(state["cur"] - cm[p], 0) + pot // 2
                        flags.append(f"{p} '{a}' size not stated; used half pot ({amt:,})")
                    total = amt
                    kind = "bet" if (a == "bet" and state["cur"] == 0) else "raise"
                    if a == "bet" and state["cur"] > 0 and s != "preflop":
                        flags.append(f"{p} 'bet' facing a bet, treated as raise to {amt}")
                    if total - cm[p] > rem[p]:
                        flags.append(f"{p} {a} {total} exceeds stack, capped")
                        total = cm[p] + rem[p]
                chips = commit(p, total - cm[p])
                if kind == "call":
                    rec(p, "call", chips)
                elif kind == "bet":
                    rec(p, "bet", chips)
                else:
                    rec(p, "raise", cm[p])
                if cm[p] > state["cur"]:
                    state["cur"] = cm[p]
                    after = order_from((act.index(p) + 1) % n)
                    pending = [q for q in after if q != p and q not in folded and q not in allin]

        if walked:
            break
        for q in pending:
            if q in folded or q in allin:
                continue
            if cm[q] < state["cur"]:
                folded.add(q)
                rec(q, "fold")
            elif len([p for p in act if p not in folded]) > 1:
                rec(q, "check")

    live = [p for p in act if p not in folded]
    live_put = {p: put[p] - ante_paid[p] for p in act}
    ante_total = sum(ante_paid.values())

    vals = sorted(live_put.values())
    if len(vals) >= 2 and vals[-1] > vals[-2]:
        top = [p for p in act if live_put[p] == vals[-1]][0]
        refund = vals[-1] - vals[-2]
        state["street"] = STREETS[min(last_listed_street, 3)]
        rec(top, "uncalled", refund)
        live_put[top] -= refund
        put[top] -= refund
        rem[top] += refund

    won = {p: 0 for p in act}
    levels_ = sorted({v for v in live_put.values() if v > 0})
    prev = 0
    for k, lv in enumerate(levels_):
        layer = sum(min(v, lv) - min(v, prev) for v in live_put.values())
        if k == 0:
            layer += ante_total
        elig = [p for p in live if live_put[p] >= lv]
        prev = lv
        if layer == 0:
            continue
        if not elig:
            flags.append("pot layer with no eligible player")
            return None, flags
        if len(elig) == 1:
            won[elig[0]] += layer
            continue
        if len(board) < 5 or any(p not in hole for p in elig):
            flags.append("showdown winner can't be decided (board or cards missing)")
            return None, flags
        scores = {p: best_hand(hole[p].split() + board) for p in elig}
        top_score = max(scores.values())
        winners = [p for p in elig if scores[p] == top_score]
        share, odd = divmod(layer, len(winners))
        for j, w in enumerate(winners):
            won[w] += share + (odd if j == 0 else 0)
    state["street"] = "showdown"
    for p in act:
        if won[p]:
            rec(p, "collect", won[p])

    after = {p: rem[p] + won[p] for p in act}
    if sum(after.values()) != sum(start.values()):
        flags.append(f"chips not conserved: {sum(start.values())} -> {sum(after.values())}")
    return {
        "start": start, "after": after, "actions": out, "board": board,
        "sb": sb_p, "bb": bb_p, "won": {p: v for p, v in won.items() if v},
    }, flags

def level_for(hand_no, levels):
    cur = levels[0]
    for lv in levels:
        if lv[0] <= hand_no:
            cur = lv
    return cur[1:]


def levels_from_df(levels_df):
    lv = list(DEFAULT_LEVELS)
    if levels_df is not None and len(levels_df):
        for _, r in levels_df.sort_values("hand").iterrows():
            lv.append((int(r["hand"]), int(r["small_blind"]), int(r["big_blind"]),
                       int(r["ante"]) if "ante" in r and not pd.isna(r["ante"]) else 0))
    return lv


def run(actions_df, players_df, levels_df=None, hands=None):
    levels = levels_from_df(levels_df)
    stacks = dict(START_STACKS)
    btn_player = FIRST_BUTTON
    results, report = {}, []
    if hands is None:
        nums = actions_df["hand"].unique()
        all_hands = list(range(int(min(nums)), int(max(nums)) + 1))
    else:
        all_hands = hands
    for h in all_hands:
        checkpoint = ""
        if h in CHECKPOINTS:
            cp = CHECKPOINTS[h]
            drift = {p: stacks.get(p, 0) - cp.get(p, 0) for p in SEAT_ORDER
                     if stacks.get(p, 0) != cp.get(p, 0)}
            checkpoint = "official counts applied; tracked drift: " + (", ".join(
                f"{p.split()[-1]} {d / 1e6:+.1f}M" for p, d in drift.items()) or "none")
            stacks = {p: cp.get(p, 0) for p in SEAT_ORDER}
        rows = actions_df[actions_df["hand"] == h].sort_values("step").to_dict("records")
        pl = players_df[players_df["hand"] == h] if len(players_df) else players_df
        hole = {r["player"]: r["hole_cards"] for _, r in pl.iterrows() if r["hole_cards"]}
        positions = {r["player"]: r["position"] for _, r in pl.iterrows() if r["position"]}
        act = [p for p in SEAT_ORDER if stacks.get(p, 0) > 0]
        if btn_player not in act:
            ring = SEAT_ORDER
            k = ring.index(btn_player)
            for step in range(1, 10):
                cand = ring[(k + step) % 9]
                if cand in act:
                    btn_player = cand
                    break
        bi = act.index(btn_player) if btn_player in act else 0
        n = len(act)
        votes = Counter()
        for p, tp in positions.items():
            off = {"button": 0, "small blind": 1, "big blind": 2}.get(tp)
            if p not in act or off is None:
                continue
            if n == 2:
                off = 0 if off == 1 else (1 if off == 2 else 0)
            votes[(act.index(p) - off) % n] += 1
        resync = ""
        if votes:
            best, cnt = votes.most_common(1)[0]
            if cnt == sum(votes.values()) and best != bi:
                resync = f"{act[bi]} -> {act[best]}"
                bi = best
        stack_fix = []
        for p, st in MANUAL_STACKS.get(h, {}).items():
            delta = st - stacks[p]
            others = [q for q in act if q != p]
            big = max(others, key=lambda q: stacks[q])
            stacks[p] += delta
            stacks[big] -= delta
            stack_fix.append(f"{p} {delta:+,} (manual), {big} {-delta:+,}")
        for r in rows:
            p = r["player"]
            if r["street"] != "preflop" or p not in act:
                continue
            sm_ = re.search(r"stack=(\d+)", str(r.get("note", "")))
            if sm_ or (r["action"] == "allin" and not pd.isna(r["amount"])):
                stated = int(sm_.group(1)) if sm_ else int(r["amount"])
                delta = stated - stacks[p]
                if delta and stated > 0:
                    others = [q for q in act if q != p]
                    big = max(others, key=lambda q: stacks[q])
                    if stacks[big] - delta > 0:
                        stacks[p] += delta
                        stacks[big] -= delta
                        stack_fix.append(f"{p} {delta:+,} (text all-in), {big} {-delta:+,}")
        if not rows:
            report.append({"hand": h, "status": "skipped", "players": len(act),
                           "button": act[bi], "button_resync": resync,
                           "stack_resync": checkpoint,
                           "notes": "no actions (not shown?); stacks unchanged, button moved"})
            alive = [p for p in SEAT_ORDER if stacks.get(p, 0) > 0]
            k = SEAT_ORDER.index(act[bi])
            for step in range(1, 10):
                cand = SEAT_ORDER[(k + step) % 9]
                if cand in alive:
                    btn_player = cand
                    break
            continue
        res, flags = simulate(h, rows, hole, positions, level_for(h, levels), act, bi, stacks)
        status = "ok" if res and not flags else ("flagged" if res else "FAILED")
        report.append({"hand": h, "status": status, "players": len(act),
                       "button": act[bi], "button_resync": resync,
                       "stack_resync": "; ".join(([checkpoint] if checkpoint else []) + stack_fix),
                       "notes": "; ".join(flags)})
        if res:
            results[h] = {"res": res, "act": act, "bi": bi, "hole": hole,
                          "level": level_for(h, levels)}
            stacks.update(res["after"])
        alive = [p for p in SEAT_ORDER if stacks.get(p, 0) > 0]
        k = SEAT_ORDER.index(act[bi])
        for step in range(1, 10):
            cand = SEAT_ORDER[(k + step) % 9]
            if cand in alive:
                btn_player = cand
                break
    return results, pd.DataFrame(report), stacks


def _converter_actions(res, act, bba):
    """Actions for pokernow2gw: add isAllIn flags and the showdown.

    pokernow2gw adds the ante to an all-in raise's amount, so all-in raises are
    written with the ante taken off (the printed "raises to" then comes out right).
    """
    stack = dict(res["start"])
    out, folded = [], set()
    for x in res["actions"]:
        a = dict(x)
        p, kind = a["player"], a["actionType"]
        if kind == "fold":
            folded.add(p)
        if kind == "uncalled":
            stack[p] += a["amount"]
        elif kind in ("postAnte", "postSB", "postBB", "call", "bet"):
            stack[p] -= a["amount"]
            if kind in ("call", "bet") and stack[p] == 0:
                a["isAllIn"] = True
        elif kind == "raise":
            street_put = sum(y["amount"] for y in out
                             if y["player"] == p and y["street"] == a["street"]
                             and y["actionType"] in ("postSB", "postBB", "call", "bet"))
            prev_raise = [y for y in out if y["player"] == p and y["street"] == a["street"]
                          and y["actionType"] == "raise"]
            if prev_raise:
                street_put = prev_raise[-1]["_total"]
            stack[p] -= a["amount"] - street_put
            a["_total"] = a["amount"]
            if stack[p] == 0:
                a["isAllIn"] = True
                a["amount"] = a["amount"] - bba
        if kind != "collect":
            out.append(a)
    live = [p for p in act if p not in folded]
    return out, live


def to_records(results):
    """One record per (hand, hero) for every player whose two hole cards are known.

    Seats are numbered 1..N in table order for the players still in, because
    pokernow2gw renumbers seats that way and looks the button up afterwards.
    """
    per_hero = {}
    for h, r in results.items():
        res, act = r["res"], r["act"]
        sb, bb, bba = r["level"]
        board = res["board"]
        b = {}
        if len(board) >= 3:
            b["flop"] = board[:3]
        if len(board) >= 4:
            b["turn"] = board[3]
        if len(board) >= 5:
            b["river"] = board[4]
        seat = {p: i + 1 for i, p in enumerate(act)}
        actions, live = _converter_actions(res, act, bba)
        hole = {p: c.split() for p, c in r["hole"].items() if p in act and len(c.split()) == 2}
        winners = [{"player": p, "amount": int(v)} for p, v in res["won"].items()]
        if len(live) >= 2:
            shown = [p for p in live if p in hole]
            for p in shown:
                actions.append({"player": p, "actionType": "show", "street": "showdown"})
            for w in winners:
                if w["player"] in hole:
                    w["handCards"] = hole[w["player"]]
            winners += [{"player": p, "amount": 0, "handCards": hole[p]}
                        for p in shown if p not in res["won"]]
        for a in actions:
            a.pop("_total", None)
        for hero, cards in hole.items():
            per_hero.setdefault(hero, []).append({
                "handId": f"2026{int(h):03d}{seat[hero]}",
                "handNumber": str(int(h)),
                "gameType": "No Limit Texas Hold'em",
                "tableName": TABLE_NAME,
                "startTime": start_time(int(h)),
                "blinds": {"smallBlind": sb, "bigBlind": bb},
                "ante": bba,
                "players": [{"seatNumber": seat[p], "name": p,
                             "stack": int(res["start"][p])} for p in act],
                "dealer": {"seatNumber": r["bi"] + 1},
                "heroCards": cards,
                "board": b,
                "actions": [dict(a) for a in actions],
                "winners": [dict(w) for w in winners],
            })
    return per_hero
