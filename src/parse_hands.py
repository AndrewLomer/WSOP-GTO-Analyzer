import re
import pandas as pd

PLAYERS = {
    "Jumalon": "Lucas Jumalon",
    "Saaskilahti": "Lauri Saaskilahti",
    "Mueller": "Greg Mueller",
    "Feng": "Han Feng",
    "Hammoud": "Rami Hammoud",
    "Gagliano": "Michael Gagliano",
    "Boos": "Mario Boos",
    "Evagorou": "Evagoras Evagorou",
    "Shaevel": "Jamie Shaevel",
}
NAME = "|".join(PLAYERS)
NAME_RE = re.compile(rf"\b({NAME})\b")

CARD_RE = re.compile(r"(?<![A-Za-z0-9])(10|[2-9TJQKA])\s*([♠♥♦♣])")
SUITS = {"♠": "s", "♥": "h", "♦": "d", "♣": "c"}
TOKEN_RE = re.compile(r"<([2-9TJQKA][shdc])>")
STREET_RE = re.compile(r"\b(flop|turn|river)\b", re.I)
POS_RE = re.compile(
    r"(under the gun|early position|middle position|hijack|cutoff|button|small blind|big blind)(?!s)"
)
AMOUNT_RE = re.compile(r"\d{1,3}(?:,\d{3})+|\d{4,}")
IMPLIED_RE = re.compile(
    r"(?<!-)\b(?:it |the action |action )?folded (?:around )?to\b"
    r"|\bthe (?:rest of the|entire|whole) table folded\b"
    r"|\beveryone (?:else )?folded\b|\beverybody folded\b"
    r"|(?<!-)\bfolded around\b",
    re.I,
)
OTHERS_FOLD_RE = re.compile(
    r"\bthe (?:rest of the|entire|whole) table folded\b|\beveryone (?:else )?folded\b|\beverybody folded\b",
    re.I,
)

VERBS = [
    ("walk", r"\b(?:received|receiving|got|gets?|getting) an? walk\b"),
    ("cover", r"\basked for (?:all|the rest)(?: of)? (?:his|her|their|\w+'s?)? ?(?:remaining )?chips\b"
              r"|\b(?:bet|bets|shoved|moved|pushed|fired) enough to put\b"),
    ("checkfold", r"\bcheck-?fold(?:ed|s)?\b"),
    ("checkcall", r"\bcheck-?call(?:ed|s)?\b"),
    ("checkraise", r"\bcheck-?rais(?:ed|es|e)\b"),
    ("negcall", r"\b(?:didn't|did not|declined to|chose not to|elected not to|opted not to|"
                r"wouldn't|would not|decided against|not to)\s+(?:\w+\s+){0,2}?"
                r"(?:call|continue|defend|put|look)"),
    ("raise", r"\b(?:(?:three|four|five|six|3|4|5|6)-bet(?:s|ting)?|raised|raising|raises?|"
              r"re-raised|reraised|opened|opens|min-raised|isolated|squeezed|made it|makes it|making it)\b"),
    ("allin", r"\b(?:jammed|shoved|shoving|moved all[- ]in|all[- ]in|shoves|jams|"
              r"moved in|pushed all|put in (?:his|her|the) remaining chips|"
              r"put (?:his|her) (?:remaining )?chips in|committed (?:his|her|the) (?:remaining|last))\b"),
    ("bet", r"\b(?:continued (?:for|with|on|to bet|betting)|bet|bets|betting|fired|fires|barreled|barrelled|led (?:out|into|for|with)|leads (?:out|for|with)|"
            r"c-bet|stabbed|potted|(?:tossed|slid|threw|placed|put) (?:in )?[\d,]{7,})"),
    ("call", r"\b(?:called|calls|call|calling|caller|obliged|obliges|snap-called|snapped it off|paid (?:him |her )?off|defended|limped|flatted)\b"),
    ("check", r"\b(?:checked|checks|check|checking)\b"),
    ("fold", r"\b(?:folded|folds|fold|mucked|laid down|gave up|got out of the way|released|laid (?:it|his hand|her hand) down)\b|\blet (?:<[^>]+>\s*)+go\b|\blet (?:his|her|the) hand go\b"),
]
VERBS = [(n, re.compile(p, re.I)) for n, p in VERBS]
NOT_ACTION_RE = re.compile(
    r"\bgot (?:his|her|the|a|their) (?!walk\b)\w+(?: \w+)? (?:through|in)\b"
    r"|\b(?:bet|raise|shove|jam|open|steal) got through\b|\bgot no (?:callers|action)\b"
    r"|\b(?:no one|nobody|no-one|none of \w+)\b.*"
    r"|\b(?:took|takes|raked|scooped|won|collected|dragged) (?:down )?(?:the|a|it|his)\b.*"
    r"|\b(?:leaving|with|had|left) (?:(?:just|only|about) )?[\d,]+ (?:chips )?behind\b"
    r"|\b(?:was|is|were|being|now) all[- ]in\b"
    r"|\bpot of [\d,]+|\binto (?:a|the) pot\b.*",
    re.I,
)
GROUP_FOLD_RE = re.compile(
    r"\b(?:both|the|all|remaining|two|three) (?:opponents|blinds|players|others|callers)\b.*\bfold",
    re.I,
)
BOARD_WORD_RE = re.compile(
    r"\b(?:board|came|fell|landed|completed|peeled|brought|ran out|run-?out|dealt|arrived)\b", re.I)


def norm_cards(text):
    def sub(m):
        rank = "T" if m.group(1) == "10" else m.group(1)
        return f"<{rank}{SUITS[m.group(2)]}>"
    return CARD_RE.sub(sub, text)


TYPOS = {
    "10,5000,000": "10,500,000",
    "Boost ": "Boos ",
    "riased": "raised",
}


NICKNAMES = {
    r"\bthe Finn(?:ish player)?\b": "Saaskilahti",
    r"\bthe Frenchman\b": "Boos",
    r"\bthe Cypriot(?: player)?\b": "Evagorou",
    r"\bthe Canadian\b": "Mueller",
    r"\b(?:the )?(?:runaway )?chip ?leader\b": "Jumalon",
}


def clean(text):
    for bad, good in TYPOS.items():
        text = text.replace(bad, good)
    for pat, name in NICKNAMES.items():
        text = re.sub(pat, name, text, flags=re.I)
    text = re.split(r"\bTags:", text)[0]
    text = re.sub(r'[“"][^”"]*[”"]', " ", text)
    text = re.sub(r"\[[^\]]*\]", " ", text)
    text = norm_cards(text)
    text = re.sub(r"(<\w\w>)\s+(The|A|An|It)\b", r"\1. \2", text)
    return text


def parse_hand(hand_no, text):
    text = clean(str(text))
    actions, hole, pos, notes = [], {}, {}, []
    info, pending = {}, []
    if re.search(r"not shown on (?:the )?broadcast", text, re.I):
        return actions, hole, pos, ["hand not shown on broadcast"], info
    lm = re.search(r"blinds? (?:went|moved|have gone|increased) up.*?to ([\d,]+)\s*/\s*([\d,]+)",
                   text, re.I)
    if lm:
        info["small_blind"] = int(lm.group(1).strip(",").replace(",", ""))
        info["big_blind"] = int(lm.group(2).strip(",").replace(",", ""))
        am = re.search(r"([\d,]{5,})\s+(?:big blind )?ante", text, re.I)
        if am:
            info["ante"] = int(am.group(1).strip(",").replace(",", ""))
    street, board = "preflop", []
    last_player = None
    last_aggressor = None

    def add(player, action, amount=None, note=""):
        if (actions and actions[-1]["player"] == player and actions[-1]["action"] == action
                and actions[-1]["street"] == street and pd.isna(actions[-1]["amount"])
                and amount is not None and action in ("raise", "bet")):
            actions[-1]["amount"] = amount
            return
        actions.append({
            "hand": hand_no, "step": len(actions) + 1, "street": street,
            "player": player, "action": action, "amount": amount,
            "board": " ".join(board), "note": note,
        })
        if player is None:
            pending.append(len(actions) - 1)

    for m in re.finditer(rf"\b({NAME}):\s*((?:<[^>]+>\s*){{2}})", text):
        hole[PLAYERS[m.group(1)]] = " ".join(TOKEN_RE.findall(m.group(2)))
    text = re.sub(rf"(?:\b(?:\w+ )?({NAME}):\s*(?:<[^>]+>\s*){{2}})+", ". ", text)

    def set_board(cards, named_street=None):
        nonlocal street, board
        if named_street == "flop" or (not named_street and not board):
            board = cards[:5]
        else:
            board = (board + cards)[:5]
        if named_street:
            street = named_street
        else:
            street = {3: "flop", 4: "turn", 5: "river"}.get(len(board), street)

    for sent in re.split(r"(?<=[.!?])\s+", text):
        sent = re.sub(rf"^((?:\w+ )?)({NAME}) and (?:\w+ )?({NAME})\b", r"\1\2 & \3", sent)
        sent = re.sub(rf"\b({NAME}) and (?:\w+ )?({NAME})(?=\s+(?:both|each|all)\b)",
                      r"\1 & \2", sent)
        sent_start = len(actions)
        for clause in re.split(r",\s+(?=[A-Za-z<])|\s+and\s+|\s+before\s+|\s+but\s+|\s+as\s+"
                               r"|;\s+", sent):
            clause = clause.strip(" .")
            if not clause:
                continue

            cards = TOKEN_RE.findall(clause)
            sm = STREET_RE.search(clause)
            had_names = bool(NAME_RE.search(clause))
            old_street, old_board = street, list(board)
            if sm and cards:
                st = sm.group(1).lower()
                need = 3 if st == "flop" else 1
                after = TOKEN_RE.findall(clause[sm.end():])
                before_c = TOKEN_RE.findall(clause[:sm.start()])
                if st == "flop" and len(after) >= 3:
                    use = after[:3]
                elif st != "flop" and after and not before_c:
                    use = after[:1]
                else:
                    use = before_c[-need:] if len(before_c) >= need else cards[:need]
                set_board(use, st)
            elif cards and (not had_names and BOARD_WORD_RE.search(clause)
                            or re.search(r"(?:<[^>]+>\s*){3,}board\b", clause)):
                set_board(cards)
            elif len(cards) == 3 and not board and not POS_RE.search(clause):
                set_board(cards)
            elif len(cards) == 1 and len(board) in (3, 4) and (
                    not had_names or re.match(r"(?:and |but )?the <\w\w>", clause, re.I)):
                set_board(cards)
            board_clause = street != old_street
            if board_clause and re.search(r"\bto see\b|\bbringing\b", clause):
                new_street, new_board = street, board
                street, board = old_street, old_board
            else:
                new_street = None
            if board_clause and re.search(r"\bon (?:the|a|an)\b", clause) and any(
                    p.search(clause) for _, p in VERBS):
                for x in actions[sent_start:]:
                    if x["street"] == old_street and x["action"] in ("check", "bet"):
                        x["street"] = street
                        x["board"] = " ".join(board)

            implied = IMPLIED_RE.search(clause)
            body = IMPLIED_RE.sub(" ", clause) if implied else clause
            wa = re.search(r"\b(?:was|is) (?:now )?all[- ]in for ([\d,]{7,})", body)
            if wa and last_player:
                for x in reversed(actions):
                    if x["player"] == last_player:
                        if x["action"] == "call":
                            x["action"] = "allin"
                            x["amount"] = int(wa.group(1).replace(",", ""))
                        break
            if re.search(r"^(?:was|is) (?:now )?all[- ]in\b", body.strip(), re.I) and actions \
                    and actions[-1]["player"] == last_player and actions[-1]["action"] == "raise":
                actions[-1]["action"] = "allin"
            body = NOT_ACTION_RE.sub(" ", body)

            verb, vm = None, None
            for n, p in VERBS:
                vm = p.search(body)
                if vm:
                    verb = n
                    break

            found = [(m.start(), PLAYERS[m.group(1)]) for m in NAME_RE.finditer(body)]
            names = list(dict.fromkeys(n for _, n in found))
            by = re.search(rf"\b(?:by|from)\s+(?:\w+\s+){{0,2}}({NAME})\b", body)
            if by and re.search(r"\bcall\w*\s+(?:a|the|his|her)\s+\S+\s+from\b", body):
                by = None
            passive = re.search(rf"\b(?:was|were|been|got|get|is)\s+(?:\w+\s+){{1,2}}by\s+({NAME})\b", body)
            before = [n for i, n in found if vm and i < vm.start()]
            if names and re.search(r"\bboth\b|&", body, re.I):
                actors = names
            elif passive:
                actors = [PLAYERS[passive.group(1)]]
            elif before:
                actors = [before[-1]]
            elif by:
                actors = [PLAYERS[by.group(1)]]
            elif names and not vm:
                actors = [names[0]]
            elif re.search(r"\bboth players\b|\btwo (?:quick |more )?checks\b"
                           r"|\bchecked (?:it )?(?:down|through)\b", body, re.I):
                actors = ["(both)"]
            elif names and not last_player:
                actors = [names[0]]
            elif not names and last_aggressor and re.search(
                    r"\b(?:the )?call (?:was|is) made\b|\b(?:was|got) called\b", body, re.I):
                others = [x["player"] for x in actions
                          if x["player"] not in (None, "(both)", last_aggressor)]
                actors = [others[-1]] if others else []
            else:
                actors = [last_player] if last_player else []
            subject = actors[0] if actors and actors[0] != "(both)" else None
            if not vm and names:
                subject = names[0]
            elif names and not before and not by:
                subject = subject or names[0]

            if implied:
                if OTHERS_FOLD_RE.search(clause):
                    add(last_player, "all_others_fold",
                        note="everyone else folded (implied; needs seat order)")
                else:
                    target = names[0] if names else last_player
                    add(target, "folds_to",
                        note="players before this one folded (implied; needs seat order)")

            who = names[0] if names and len(names) == 1 else subject
            if who:
                pm = POS_RE.search(body)
                if pm:
                    pos.setdefault(who, pm.group(1))
                if cards and not board_clause and (len(cards) >= 2 or who not in hole):
                    hole[who] = " ".join(cards[:2])

            cr = re.search(rf"\bcall\w*\s+(?:a|the|his|her)\s+(?:\S+\s+)?(?:raise|re-raise|three-bet|"
                           rf"3-bet|four-bet|4-bet|shove|jam|bet)\s+(?:from|by)\s+(?:\w+\s+)?({NAME})\b",
                           body)
            if cr and actors:
                raiser = PLAYERS[cr.group(1)]
                caller = actors[0] if actors[0] != raiser else last_player
                add(raiser, "cover", None, "raise size unknown; sized to put the caller all in"
                    if re.search(r"\blast\b|all[- ]in|remaining", body) else
                    "raise size unknown; sized to the caller's stack")
                add(caller, "call")
                notes.append("raise inferred from 'called a raise from X'")
                last_aggressor = raiser
                verb = None
                subject = caller

            if verb == "fold" and not names and GROUP_FOLD_RE.search(body):
                verb = None
            if verb:
                amt = AMOUNT_RE.search(body)
                amount = int(amt.group().replace(",", "")) if amt else None
                if verb == "raise" and re.search(
                        r"\ball[- ]in\b|\bshov(?:e|ed|es|ing)\b|\bjam(?:s|med|ming)?\b", body, re.I):
                    verb = "allin"
                if not actors:
                    notes.append(f"no actor for: {clause}")
                for a in actors:
                    already_checked = any(
                        x["player"] == a and x["street"] == street and x["action"] == "check"
                        for x in actions)
                    bet_exists = any(
                        x["player"] != a and x["street"] == street
                        and x["action"] in ("bet", "raise", "allin", "cover") for x in actions)
                    if verb in ("checkfold", "checkcall", "checkraise") and bet_exists:
                        add(a, {"checkfold": "fold", "checkcall": "call",
                                "checkraise": "raise"}[verb],
                            amount if verb == "checkraise" else None)
                        if verb == "checkraise":
                            last_aggressor = a
                        verb = None
                    elif verb in ("checkfold", "checkcall") and not already_checked:
                        add(a, "check")
                    if verb == "checkfold":
                        if last_aggressor and last_aggressor != a:
                            add(last_aggressor, "bet", amount,
                                "inferred from 'check-folded to another bet'")
                        add(a, "fold")
                        notes.append("check-fold: opponent bet inferred")
                    elif verb == "checkcall":
                        if last_aggressor and last_aggressor != a:
                            add(last_aggressor, "bet", amount,
                                "inferred from 'check-called'")
                        add(a, "call")
                    elif verb == "checkraise":
                        add(a, "check")
                        notes.append("check-raise: opponent bet amount unknown")
                        add(a, "raise", amount)
                        last_aggressor = a
                    elif verb == "negcall":
                        add(a, "fold")
                    elif verb:
                        note = ""
                        if a == "(both)":
                            note = "both remaining players; expand using seat order"
                            notes.append("'both players' action needs expanding")
                        elif verb == "allin" and amount is None:
                            note = "all-in amount not stated; use starting stack"
                            notes.append("all-in without amount")
                        if len(actors) > 1:
                            note = (note + " [group]").strip()
                        add(a, verb, amount, note)
                        if verb in ("raise", "bet", "allin", "cover"):
                            last_aggressor = a

            lb = re.search(r"\b(?:leaving|with) (?:himself |herself )?(?:just |only )?([\d,]{7,}) behind",
                           clause)
            if lb and actions and actions[-1]["action"] in ("raise", "allin", "bet") \
                    and actions[-1]["amount"] is not None and actions[-1]["street"] == "preflop":
                total = actions[-1]["amount"] + int(lb.group(1).replace(",", ""))
                actions[-1]["note"] = (actions[-1]["note"] + f" stack={total}").strip()
            if new_street:
                street, board = new_street, new_board

            if subject:
                last_player = subject
                for i in pending:
                    actions[i]["player"] = last_player
                    actions[i]["note"] += " [player taken from next mention]"
                pending.clear()

    if actions and len(board) > len(actions[-1]["board"].split()):
        actions[-1]["board"] = " ".join(board)
    return actions, hole, pos, notes, info


def parse_all(df):
    acts, players, flags, levels = [], [], [], []
    for _, row in df.iterrows():
        h = int(row["hand"])
        a, hole, pos, notes, info = parse_hand(h, row["description"])
        acts += a
        if info:
            levels.append({"hand": h, **info})
        for p in dict.fromkeys(list(hole) + list(pos)):
            players.append({"hand": h, "player": p,
                            "hole_cards": hole.get(p, ""), "position": pos.get(p, "")})
        if notes or not a:
            flags.append({"hand": h, "notes": "; ".join(notes) or "no actions parsed"})
    actions_df = pd.DataFrame(acts)
    actions_df["amount"] = actions_df["amount"].astype("Int64")
    return actions_df, pd.DataFrame(players), pd.DataFrame(flags), pd.DataFrame(levels)