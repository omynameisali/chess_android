"""قوانین شطرنج؛ همان کد نسخه‌ی کامپیوتر."""
GAME_PORT, FIND_PORT, SIZE = 50777, 50778, 72
ICONS = dict(zip("kqrbnp", "♚♛♜♝♞♟"))
KNIGHT = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
STRAIGHT = [(1, 0), (-1, 0), (0, 1), (0, -1)]
DIAGONAL = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
DIRS = {"r": STRAIGHT, "b": DIAGONAL, "q": STRAIGHT + DIAGONAL, "n": KNIGHT, "k": STRAIGHT + DIAGONAL}


# ---------- قوانین ----------
# صفحه یک لیست ۶۴ خانه‌ای است. حرف بزرگ = سفید، حرف کوچک = سیاه، نقطه = خالی
def new_state():
    board = list("rnbqkbnr" + "p" * 8 + "." * 32 + "P" * 8 + "RNBQKBNR")
    # castle: حق قلعه‌رفتن، ep: خانه‌ی «آن‌پاسان»، clock: شمارنده‌ی قانون ۵۰ حرکت
    return {"board": board, "white": True, "castle": "KQkq", "ep": None, "clock": 0}


def mine(piece, white):
    return piece != "." and piece.isupper() == white


def targets(board, sq):
    """خانه‌هایی که مهره‌ی sq به آن‌ها حمله می‌کند."""
    piece, (r, c) = board[sq], divmod(sq, 8)
    kind = piece.lower()
    if kind == "p":
        step = -1 if piece.isupper() else 1
        for dc in (-1, 1):
            if 0 <= r + step < 8 and 0 <= c + dc < 8:
                yield (r + step) * 8 + c + dc
        return
    for dr, dc in DIRS[kind]:
        y, x = r + dr, c + dc
        while 0 <= y < 8 and 0 <= x < 8:
            yield y * 8 + x
            if kind in "nk" or board[y * 8 + x] != ".":
                break  # اسب و شاه یک قدم؛ بقیه تا اولین مانع
            y, x = y + dr, x + dc


def attacked(board, sq, by_white):
    return any(mine(p, by_white) and sq in targets(board, i) for i, p in enumerate(board))


def in_check(board, white):
    return attacked(board, board.index("K" if white else "k"), not white)


def candidates(s):
    """همه‌ی حرکت‌ها، قبل از بررسی کیش بودن. هر حرکت: (مبدأ، مقصد، ترفیع)"""
    b, white = s["board"], s["white"]
    for sq, piece in enumerate(b):
        if not mine(piece, white):
            continue
        if piece.lower() != "p":
            for to in targets(b, sq):
                if not mine(b[to], white):
                    yield sq, to, ""
            continue
        step = -8 if white else 8
        moves = [t for t in targets(b, sq) if mine(b[t], not white) or t == s["ep"]]
        if b[sq + step] == ".":
            moves.append(sq + step)
            if sq // 8 == (6 if white else 1) and b[sq + 2 * step] == ".":
                moves.append(sq + 2 * step)
        for to in moves:
            for promo in ("qrbn" if to // 8 in (0, 7) else [""]):
                yield sq, to, promo
    # قلعه: شاه نه کیش باشد، نه از خانه‌ی زیر حمله رد شود
    home = 60 if white else 4
    for flag, empty, path, to in (("K", (1, 2), (0, 1, 2), 2), ("Q", (-1, -2, -3), (0, -1, -2), -2)):
        flag = flag if white else flag.lower()
        if (flag in s["castle"] and all(b[home + d] == "." for d in empty)
                and not any(attacked(b, home + d, not white) for d in path)):
            yield home, home + to, ""


def play(s, move):
    """وضعیت جدید را برمی‌گرداند (وضعیت قبلی دست نمی‌خورد، برای آندو)."""
    frm, to, promo = move
    b, white = s["board"][:], s["white"]
    piece, capture = b[frm], b[to] != "."
    b[to], b[frm] = piece, "."
    if promo:
        b[to] = promo.upper() if white else promo
    if piece.lower() == "p" and to == s["ep"]:
        b[to + (8 if white else -8)] = "."
    if piece.lower() == "k" and abs(to - frm) == 2:  # جابه‌جایی رخ در قلعه
        rook_from, rook_to = (frm + 3, frm + 1) if to > frm else (frm - 4, frm - 1)
        b[rook_to], b[rook_from] = b[rook_from], "."
    castle = s["castle"]
    for square, flags in ((60, "KQ"), (63, "K"), (56, "Q"), (4, "kq"), (7, "k"), (0, "q")):
        if square in (frm, to):
            castle = "".join(f for f in castle if f not in flags)
    pawn = piece.lower() == "p"
    ep = (frm + to) // 2 if pawn and abs(to - frm) == 16 else None
    clock = 0 if pawn or capture else s["clock"] + 1
    return {"board": b, "white": not white, "castle": castle, "ep": ep, "clock": clock}


def legal(s):
    return [m for m in candidates(s) if not in_check(play(s, m)["board"], s["white"])]


def position_key(s):
    """اثر انگشت وضعیت برای قانون تکرار سه‌باره (یک بار حساب و ذخیره می‌شود)."""
    if "key" not in s:
        ep = s["ep"]
        if ep is not None and not any(m[1] == ep and s["board"][m[0]].lower() == "p" for m in legal(s)):
            ep = None
        s["key"] = "".join(s["board"]), s["white"], s["castle"], ep
    return s["key"]


def result(history):
    """متن پایان بازی، یا None اگر بازی ادامه دارد."""
    s = history[-1]
    if not legal(s):
        if in_check(s["board"], s["white"]):
            return "کیش و مات! برنده: " + ("سیاه" if s["white"] else "سفید")
        return "پات! بازی مساوی شد"
    left = [(p.lower(), sum(divmod(i, 8)) % 2) for i, p in enumerate(s["board"]) if p not in ".Kk"]
    if not left or (len(left) == 1 and left[0][0] in "bn") or (
            all(k == "b" for k, _ in left) and len({c for _, c in left}) == 1):
        return "مساوی: مهره‌ی کافی برای مات نیست"
    if s["clock"] >= 100:
        return "مساوی: قانون ۵۰ حرکت"
    key = position_key(s)
    if sum(position_key(old) == key for old in history) >= 3:
        return "مساوی: تکرار سه‌باره"
    return None


