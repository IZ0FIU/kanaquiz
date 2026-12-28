"""Kana data: groups, romaji, confusable pairs and display helpers."""

# Coppie di romaji notoriamente confondibili (oltre a consonante/vocale comune)
CONFUSABLE_PAIRS = [
    ("shi", "tsu"), ("nu", "me"), ("nu", "wa"), ("ha", "ho"), ("ha", "he"),
    ("ru", "ro"), ("ru", "me"), ("ki", "sa"), ("i", "e"), ("n", "so"),
    ("wa", "ne"), ("ko", "yo"), ("ri", "i"),
]


def _row(hira, kata, romaji):
    return list(zip(hira.split(), kata.split(), romaji.split()))


BASE_GROUPS = [
    {"name": "あ行", "chars": _row("あ い う え お", "ア イ ウ エ オ", "a i u e o")},
    {"name": "か行", "chars": _row("か き く け こ", "カ キ ク ケ コ", "ka ki ku ke ko")},
    {"name": "さ行", "chars": _row("さ し す せ そ", "サ シ ス セ ソ", "sa shi su se so")},
    {"name": "た行", "chars": _row("た ち つ て と", "タ チ ツ テ ト", "ta chi tsu te to")},
    {"name": "な行", "chars": _row("な に ぬ ね の", "ナ ニ ヌ ネ ノ", "na ni nu ne no")},
    {"name": "は行", "chars": _row("は ひ ふ へ ほ", "ハ ヒ フ ヘ ホ", "ha hi fu he ho")},
    {"name": "ま行", "chars": _row("ま み む め も", "マ ミ ム メ モ", "ma mi mu me mo")},
    {"name": "や行", "chars": _row("や ゆ よ", "ヤ ユ ヨ", "ya yu yo")},
    {"name": "ら行", "chars": _row("ら り る れ ろ", "ラ リ ル レ ロ", "ra ri ru re ro")},
    {"name": "わ行", "chars": _row("わ を ん", "ワ ヲ ン", "wa wo n")},
]

VOICED_GROUPS = [
    ("が行", _row("が ぎ ぐ げ ご", "ガ ギ グ ゲ ゴ", "ga gi gu ge go")),
    ("ざ行", _row("ざ じ ず ぜ ぞ", "ザ ジ ズ ゼ ゾ", "za ji zu ze zo")),
    ("だ行", _row("だ ぢ づ で ど", "ダ ヂ ヅ デ ド", "da di du de do")),
    ("ば行", _row("ば び ぶ べ ぼ", "バ ビ ブ ベ ボ", "ba bi bu be bo")),
    ("ぱ行", _row("ぱ ぴ ぷ ぺ ぽ", "パ ピ プ ペ ポ", "pa pi pu pe po")),
]

YOON_GROUPS = [
    ("きゃ行", _row("きゃ きゅ きょ", "キャ キュ キョ", "kya kyu kyo")),
    ("しゃ行", _row("しゃ しゅ しょ", "シャ シュ ショ", "sha shu sho")),
    ("ちゃ行", _row("ちゃ ちゅ ちょ", "チャ チュ チョ", "cha chu cho")),
    ("にゃ行", _row("にゃ にゅ にょ", "ニャ ニュ ニョ", "nya nyu nyo")),
    ("ひゃ行", _row("ひゃ ひゅ ひょ", "ヒャ ヒュ ヒョ", "hya hyu hyo")),
    ("みゃ行", _row("みゃ みゅ みょ", "ミャ ミュ ミョ", "mya myu myo")),
    ("りゃ行", _row("りゃ りゅ りょ", "リャ リュ リョ", "rya ryu ryo")),
    ("ぎゃ行", _row("ぎゃ ぎゅ ぎょ", "ギャ ギュ ギョ", "gya gyu gyo")),
    ("じゃ行", _row("じゃ じゅ じょ", "ジャ ジュ ジョ", "ja ju jo")),
    ("びゃ行", _row("びゃ びゅ びょ", "ビャ ビュ ビョ", "bya byu byo")),
    ("ぴゃ行", _row("ぴゃ ぴゅ ぴょ", "ピャ ピュ ピョ", "pya pyu pyo")),
]

GROUPS = (
    [dict(g, extended=False) for g in BASE_GROUPS]
    + [{"name": n, "chars": c, "extended": True} for n, c in VOICED_GROUPS + YOON_GROUPS]
)

# L'hiragana è la chiave canonica di ogni carattere
HIRA2KATA = {h: k for g in GROUPS for (h, k, _) in g["chars"]}
HIRA2ROM = {h: r for g in GROUPS for (h, _, r) in g["chars"]}
ALL_CANONICAL = list(HIRA2ROM.keys())

# Layout della tabella gojūon (None = cella vuota)
DISPLAY_GRID = [
    ["あ", "い", "う", "え", "お"],
    ["か", "き", "く", "け", "こ"],
    ["さ", "し", "す", "せ", "そ"],
    ["た", "ち", "つ", "て", "と"],
    ["な", "に", "ぬ", "ね", "の"],
    ["は", "ひ", "ふ", "へ", "ほ"],
    ["ま", "み", "む", "め", "も"],
    ["や", None, "ゆ", None, "よ"],
    ["ら", "り", "る", "れ", "ろ"],
    ["わ", None, "を", "ん", None],
]

# ------------------------------ Estetica ----------------------------------

FONT_FALLBACKS = [
    "Noto Sans CJK JP", "Noto Sans JP", "Yu Gothic UI", "Yu Gothic",
    "MS Gothic", "IPAPGothic", "TakaoGothic", "VL PGothic",
    "Droid Sans Fallback", "DejaVu Sans", "Helvetica",
]
QUESTION_FONT_SIZE = 120
FEEDBACK_DELAY_MS = 900
EXAM_SECONDS = 7
LEVEL_MAX = 5
SESSION_WINDOW = 15
SESSION_ACCURACY = 0.85

COLOR_BG = "#F4F1EA"
COLOR_CELL_OFF = "#D8D4CC"
COLOR_L0 = "#E57373"
COLOR_L1 = "#FFB74D"
COLOR_L2 = "#FFF176"
COLOR_L3 = "#AED581"
COLOR_L4 = "#81C784"
COLOR_L5 = "#4CAF50"
CORRECT_GREEN = "#2E7D32"
WRONG_RED = "#C62828"

LEVEL_COLORS = {
    0: COLOR_L0, 1: COLOR_L1, 2: COLOR_L2, 3: COLOR_L3, 4: COLOR_L4, 5: COLOR_L5,
}


def level_color(level):
    return LEVEL_COLORS.get(min(level, LEVEL_MAX), COLOR_CELL_OFF)
