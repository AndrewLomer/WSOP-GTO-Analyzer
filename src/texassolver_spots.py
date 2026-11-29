import csv
import json
import os
import re

UNIT = 100_000

RANGES = {
    "open_EP":  "77+,ATs+,KTs+,QTs+,JTs,T9s,AJo+,KQo",
    "open_MP":  "55+,A8s+,A5s-A4s,K9s+,Q9s+,J9s+,T9s,98s,ATo+,KJo+,QJo",
    "open_HJ":  "44+,A2s+,K8s+,Q9s+,J9s+,T8s+,98s,87s,ATo+,KJo+,QJo",
    "open_CO":  "22+,A2s+,K6s+,Q8s+,J8s+,T8s+,97s+,86s+,76s,65s,A8o+,KTo+,QTo+,JTo",
    "open_BTN": "22+,A2s+,K2s+,Q5s+,J7s+,T7s+,96s+,85s+,75s+,64s+,54s,A2o+,K8o+,Q9o+,J9o+,T9o",
    "open_SB":  "22+,A2s+,K2s+,Q4s+,J6s+,T6s+,96s+,85s+,75s+,64s+,54s,A2o+,K7o+,Q8o+,J8o+,T8o+,98o",
    "open_HU":  "22+,A2s+,K2s+,Q2s+,J4s+,T6s+,96s+,85s+,74s+,64s+,53s+,A2o+,K5o+,Q7o+,J8o+,T8o+,98o",
    "defend_BB": "22+,A2s+,K2s+,Q4s+,J6s+,T6s+,96s+,85s+,75s+,64s+,54s,A2o+,K8o+,Q9o+,J9o+,T9o,98o",
    "defend_SB": "22-99,A9s-A2s,KTs-K9s,QTs+,J9s+,T9s,98s,87s,ATo-A9o,KJo-KTo,QJo",
    "call_IP":   "22-TT,A9s-A2s,KTs+,QTs+,J9s+,T9s,98s,87s,AQo-AJo,KQo",
    "3bet":      "TT+,AQs+,AKo,A5s:0.5,A4s:0.5,KJs:0.3,QJs:0.3,JTs:0.3,AQo:0.5",
    "call_3bet": "77-JJ,AJs-ATs,KQs,KJs,QJs,JTs,T9s,AQo:0.5",
    "4bet":      "QQ+,AKs,AKo,A5s:0.3",
    "call_4bet": "JJ-TT,AQs,AKo:0.5",
    "limp_SB":   "22+,A2s+,K2s+,Q2s+,J2s+,T5s+,95s+,85s+,74s+,64s+,53s+,A2o+,K2o+,Q5o+,J7o+,T7o+,97o+,87o",
    "check_BB":  "22+,A2s+,K2s+,Q2s+,J2s+,T2s+,92s+,82s+,72s+,62s+,52s+,42s+,32s,A2o+,K2o+,Q2o+,"
                 "J2o+,T2o+,92o+,82o+,72o+,62o+,52o+,42o+,32o",
}

BET_SIZES = {"flop": [33], "turn": [66], "river": [75]}
RAISE_SIZES = [60]
SOLVER_SETTINGS = {
    "set_allin_threshold": "1.5",
    "set_thread_num": "16",
    "set_accuracy": "3",
    "set_max_iteration": "100",
    "set_print_interval": "10",
    "set_use_isomorphism": "1",
    "set_dump_rounds": "2",
}

RANKS = "23456789TJQKA"
STREETS = ["preflop", "flop", "turn", "river"]


def _expand_token(tok):
    w = ""
    if ":" in tok:
        tok, w = tok.split(":")
        w = ":" + w
    out = []
    m = re.fullmatch(r"([2-9TJQKA])\1\+", tok)
    if m:
        out = [r + r for r in RANKS[RANKS.index(m.group(1)):]]
    m = m or None
    if not out:
        m = re.fullmatch(r"([2-9TJQKA])\1-([2-9TJQKA])\2", tok)
        if m:
            lo, hi = sorted([RANKS.index(m.group(1)), RANKS.index(m.group(2))])
            out = [RANKS[i] * 2 for i in range(lo, hi + 1)]
    if not out:
        m = re.fullmatch(r"([2-9TJQKA])([2-9TJQKA])([so])\+", tok)
        if m:
            hi, lo, s = m.groups()
            out = [hi + RANKS[i] + s for i in range(RANKS.index(lo), RANKS.index(hi))]
    if not out:
        m = re.fullmatch(r"([2-9TJQKA])([2-9TJQKA])([so])-([2-9TJQKA])([2-9TJQKA])([so])", tok)
        if m and m.group(1) == m.group(4):
            hi, a, s = m.group(1), m.group(2), m.group(3)
            b = m.group(5)
            lo_i, hi_i = sorted([RANKS.index(a), RANKS.index(b)])
            out = [hi + RANKS[i] + s for i in range(lo_i, hi_i + 1)]
    if not out:
        if not re.fullmatch(r"[2-9TJQKA]{2}[so]?", tok):
            raise ValueError(f"can't read range token {tok!r}")
        out = [tok]
    return [h + w for h in out]


def hand_class(cards):
    a, b = cards.split()
    r1, r2 = sorted([a[0], b[0]], key=RANKS.index, reverse=True)
    if r1 == r2:
        return r1 + r2
    return r1 + r2 + ("s" if a[1] == b[1] else "o")


def with_hand(range_text, cards, weight=0.1):
    names = {h.split(":")[0] for h in range_text.split(",")}
    if not cards or len(cards.split()) != 2:
        return range_text
    c = hand_class(cards)
    return range_text if c in names else f"{range_text},{c}:{weight}"


def expand_range(text):
    seen, out = set(), []
    for tok in text.replace(" ", "").split(","):
        if not tok:
            continue
        for h in _expand_token(tok):
            key = h.split(":")[0]
            if key not in seen:
                seen.add(key)
                out.append(h)
    return ",".join(out)


def _replay(res):
    put = {p: 0 for p in res["start"]}
    street_put = {p: 0 for p in res["start"]}
    folded, cur_street = set(), "preflop"
    state = {"preflop": None}
    line = {s: [] for s in STREETS}
    for a in res["actions"]:
        s, p, kind = a["street"], a["player"], a["actionType"]
        if s in STREETS and s != cur_street:
            for q in street_put:
                street_put[q] = 0
            cur_street = s
        if s in STREETS and s not in state:
            state[s] = {"pot": sum(put.values()),
                        "left": {q: res["start"][q] - put[q] for q in put},
                        "live": [q for q in put if q not in folded]}
        amt = a.get("amount", 0)
        if kind == "postAnte":
            put[p] += amt
        elif kind in ("postSB", "postBB", "call", "bet"):
            put[p] += amt
            street_put[p] += amt
        elif kind == "raise":
            put[p] += amt - street_put[p]
            street_put[p] = amt
        elif kind == "uncalled":
            put[p] -= amt
        elif kind == "fold":
            folded.add(p)
        if s in STREETS and kind in ("fold", "check", "call", "bet", "raise"):
            line[s].append({"player": p, "action": kind,
                            "street_total": street_put.get(p, 0), "amount": amt})
    return state, line


def _preflop_ranges(res, act, bi):
    n = len(act)
    pf = [a for a in res["actions"] if a["street"] == "preflop"
          and a["actionType"] in ("raise", "call", "bet")]
    raises = [a for a in pf if a["actionType"] in ("raise", "bet")]
    sb = act[bi] if n == 2 else act[(bi + 1) % n]
    bb = act[(bi + 1) % n] if n == 2 else act[(bi + 2) % n]

    def pos_name(p):
        if n == 2:
            return "HU"
        if p == sb:
            return "SB"
        d = (bi - act.index(p)) % n
        return {0: "BTN", 1: "CO", 2: "HJ"}.get(d, "MP" if d == 3 else "EP")

    callers = [a["player"] for a in pf if a["actionType"] == "call"]
    if not raises:
        return {sb: "limp_SB", bb: "check_BB"}
    if len(raises) == 1:
        opener = raises[0]["player"]
        names = {opener: f"open_{pos_name(opener)}"}
        for c in callers:
            names[c] = "defend_BB" if c == bb else ("defend_SB" if c == sb else "call_IP")
        return names
    last, prev = raises[-1]["player"], raises[-2]["player"]
    if len(raises) == 2:
        return {last: "3bet", prev: "call_3bet"}
    return {last: "4bet", prev: "call_4bet"}


def _order(p, act, bi):
    n = len(act)
    return (act.index(p) - bi - 1) % n


def _pct(x, pot):
    return max(1, round(100 * x / pot)) if pot else 50


def write_spots(results, out_dir="spots", hands=None):
    os.makedirs(out_dir, exist_ok=True)
    rows, skipped = [], []
    for h in sorted(results):
        if hands is not None and h not in hands:
            continue
        r = results[h]
        res, act, bi = r["res"], r["act"], r["bi"]
        board = res["board"]
        state, line = _replay(res)
        if "flop" not in state or len(board) < 3:
            continue
        live = state["flop"]["live"]
        if len(live) != 2:
            skipped.append((h, f"{len(live)} players saw the flop"))
            continue
        left = state["flop"]["left"]
        if min(left[p] for p in live) <= 0:
            skipped.append((h, "all in before the flop"))
            continue
        oop, ip = sorted(live, key=lambda p: _order(p, act, bi))
        names = _preflop_ranges(res, act, bi)
        rng = {p: names.get(p, "call_IP") for p in live}
        pot = state["flop"]["pot"]
        eff = min(left[p] for p in live)

        extra = {(who, s, kind): set() for who in ("oop", "ip") for s in STREETS[1:]
                 for kind in ("bet", "raise")}
        for s in STREETS[1:]:
            if s not in state:
                continue
            spot_pot = state[s]["pot"]
            facing = 0
            for x in line[s]:
                who = "oop" if x["player"] == oop else "ip"
                if x["action"] == "bet":
                    extra[(who, s, "bet")].add(_pct(x["amount"], spot_pot))
                    spot_pot += x["amount"]
                    facing = x["street_total"]
                elif x["action"] == "raise":
                    call_pot = spot_pot + (facing - 0)
                    extra[(who, s, "raise")].add(_pct(x["street_total"] - facing, call_pot))
                    spot_pot += x["street_total"]
                    facing = x["street_total"]
                elif x["action"] == "call":
                    spot_pot += x["amount"]

        hole = {p: c for p, c in r["hole"].items() if len(str(c).split()) == 2}
        cmds = [f"set_pot {round(pot / UNIT)}",
                f"set_effective_stack {round(eff / UNIT)}",
                "set_board " + ",".join(board[:3]),
                "set_range_oop " + with_hand(expand_range(RANGES[rng[oop]]), hole.get(oop, "")),
                "set_range_ip " + with_hand(expand_range(RANGES[rng[ip]]), hole.get(ip, ""))]
        for s in ("flop", "turn", "river"):
            for who in ("oop", "ip"):
                bets = sorted(set(BET_SIZES[s]) | extra[(who, s, "bet")])
                if s == "flop":
                    bets = [b for b in bets if pot * b / 100 < eff] or [min(bets)]
                raises = sorted(set(RAISE_SIZES) | extra[(who, s, "raise")])
                cmds.append(f"set_bet_sizes {who},{s},bet," + ",".join(map(str, bets)))
                cmds.append(f"set_bet_sizes {who},{s},raise," + ",".join(map(str, raises)))
                cmds.append(f"set_bet_sizes {who},{s},allin")
                if who == "oop" and s != "flop":
                    cmds.append(f"set_bet_sizes oop,{s},donk," + ",".join(map(str, bets)))
        cmds.append(f"set_allin_threshold {SOLVER_SETTINGS['set_allin_threshold']}")
        cmds.append("build_tree")
        for k in ("set_thread_num", "set_accuracy", "set_max_iteration",
                  "set_print_interval", "set_use_isomorphism"):
            cmds.append(f"{k} {SOLVER_SETTINGS[k]}")
        cmds.append("start_solve")
        cmds.append(f"set_dump_rounds {SOLVER_SETTINGS['set_dump_rounds']}")
        cmds.append("dump_result output_result.json")

        folder = os.path.join(out_dir, f"hand_{int(h):03d}")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "input.txt"), "w", newline="\n") as f:
            f.write("\n".join(cmds) + "\n")

        rows.append({
            "hand": int(h), "folder": folder,
            "oop": oop, "ip": ip,
            "oop_cards": hole.get(oop, ""), "ip_cards": hole.get(ip, ""),
            "oop_range": rng[oop], "ip_range": rng[ip],
            "pot": pot, "effective_stack": eff, "board": " ".join(board),
            "line": json.dumps({s: line[s] for s in STREETS[1:] if line[s]}),
        })

    with open(os.path.join(out_dir, "manifest.csv"), "w", newline="") as f:
        if rows:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    folders = [row["folder"] for row in rows]
    with open(os.path.join(out_dir, "run_all.bat"), "w", newline="\r\n") as f:
        f.write("@echo off\nrem usage: run_all.bat path\\to\\console_solver.exe path\\to\\resources\n")
        for fo in folders:
            name = os.path.basename(fo)
            f.write(f'echo {name}\npushd "%~dp0{name}"\n'
                    f'"%~1" -i input.txt -r "%~2" -m holdem\npopd\n')
    with open(os.path.join(out_dir, "run_all.sh"), "w", newline="\n") as f:
        f.write('#!/bin/sh\n# usage: sh run_all.sh /path/to/console_solver /path/to/resources\n'
                'cd "$(dirname "$0")"\n')
        for fo in folders:
            name = os.path.basename(fo)
            f.write(f'echo {name}; (cd {name} && "$1" -i input.txt -r "$2" -m holdem)\n')
    print(f"wrote {len(rows)} spots to {out_dir}/")
    for h, why in skipped:
        print(f"  skipped hand {h}: {why}")
    return rows


def _combo_keys(cards):
    a, b = cards.split()
    return [a + b, b + a]


def _pick_actions(actions, kind, size_units):
    want = {"check": "CHECK", "call": "CALL", "fold": "FOLD"}.get(kind)
    if want:
        return [x for x in actions if x.upper().startswith(want)][:1]
    label = "BET" if kind == "bet" else "RAISE"
    cands = []
    for x in actions:
        m = re.match(rf"({label}|ALLIN|ALL-IN)\s+([\d.]+)", x.upper())
        if m:
            cands.append((abs(float(m.group(2)) - size_units), x))
    if not cands:
        return []
    best = min(d for d, _ in cands)
    picked = [x for d, x in cands if abs(d - best) < 1]
    return sorted(picked, key=lambda x: x.upper().startswith("ALL"))


def compare_spot(folder, row):
    path = os.path.join(folder, "output_result.json")
    if not os.path.exists(path):
        return []
    tree = json.load(open(path))
    line = json.loads(row["line"])
    board = row["board"].split()
    cards = {row["oop"]: row["oop_cards"], row["ip"]: row["ip_cards"]}
    out, node = [], tree
    for si, s in enumerate(("flop", "turn", "river")):
        if s not in line:
            break
        if s != "flop":
            card = board[2 + si] if len(board) > 2 + si else None
            if node is None or node.get("node_type") != "chance_node" or card is None:
                break
            node = node.get("dealcards", {}).get(card)
        for x in line[s]:
            if node is None or node.get("node_type") != "action_node":
                break
            want = 1 if x["player"] == row["oop"] else 0
            if node.get("player") != want:
                out.append({"hand": int(row["hand"]), "street": s, "player": x["player"],
                            "actual": x["action"], "note": "line does not match solver tree"})
                node = None
                break
            acts = node.get("actions", [])
            size = (x["street_total"] if x["action"] == "raise" else x["amount"]) / UNIT
            labels = _pick_actions(acts, x["action"], size)
            label = labels[0] if labels else None
            freq, best, best_freq = None, "", None
            c = cards.get(x["player"], "")
            strat = node.get("strategy", {})
            if c and strat:
                probs = next((strat["strategy"][k] for k in _combo_keys(c)
                              if k in strat.get("strategy", {})), None)
                if probs is not None:
                    if labels:
                        freq = round(sum(probs[strat["actions"].index(l)] for l in labels), 4)
                    i = max(range(len(probs)), key=probs.__getitem__)
                    best, best_freq = strat["actions"][i], round(probs[i], 4)
            out.append({"hand": int(row["hand"]), "street": s, "player": x["player"],
                        "cards": c, "actual": x["action"],
                        "actual_size": round(size, 1) if x["action"] in ("bet", "raise") else "",
                        "solver_action": " / ".join(labels), "solver_freq": freq,
                        "solver_best": best, "solver_best_freq": best_freq,
                        "solver_options": ", ".join(acts), "note": ""})
            node = node.get("childrens", {}).get(label) if label else None
    return out


def compare_all(out_dir="spots"):
    import pandas as pd
    rows = list(csv.DictReader(open(os.path.join(out_dir, "manifest.csv"))))
    found = []
    for row in rows:
        found += compare_spot(row["folder"], row)
    return pd.DataFrame(found)