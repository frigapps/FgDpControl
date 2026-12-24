"""Static hardware constants, KD-87A key layout, lighting modes, and code tables."""
from __future__ import annotations

from dataclasses import dataclass

VID = 0x0C45
PIDS = (0x8009, 0x800A)
NUMPAD_PIDS = (0x8006,)

USAGE_PAGE_CONTROL = 0xFF13
USAGE_PAGE_TFT = 0xFF68
USAGE_PAGE_TFT_FALLBACK = 0xFF67

TFT_WIDTH = 240
TFT_HEIGHT = 135
TFT_HEADER_LEN = 256
TFT_MAX_FRAMES = 69
TFT_SLOTS = 2
TFT_CHUNK_SIZE = 4096
TFT_FRAME_BYTES = TFT_WIDTH * TFT_HEIGHT * 2

LED_COUNT = 144
CMD_DELAY_MS = 35
READ_DELAY_MS = 50


@dataclass(frozen=True)
class KeyDef:
    code: int
    name: str
    key_index: int
    light_index: int
    x: int
    y: int
    w: int
    h: int


@dataclass(frozen=True)
class DeviceSpec:
    id: str
    name: str
    vid: int
    pids: tuple[int, ...]
    keys: tuple[KeyDef, ...]
    src_bounds: tuple[int, int, int, int]
    has_tft: bool
    has_clock: bool

    def keys_by_light_index(self) -> dict[int, KeyDef]:
        return {k.light_index: k for k in self.keys}

    def keys_by_code(self) -> dict[int, KeyDef]:
        return {k.code: k for k in self.keys}


# Copied verbatim from KD87tw-keyboard.xml (84 keys).
KD87A_KEYS: tuple[KeyDef, ...] = (
    # Row 0 (13 keys)
    KeyDef(0x29, "Esc", 1, 1, 41, 27, 30, 30),
    KeyDef(0x3A, "F1", 2, 2, 121, 27, 30, 30),
    KeyDef(0x3B, "F2", 3, 3, 161, 27, 30, 30),
    KeyDef(0x3C, "F3", 4, 4, 200, 27, 30, 30),
    KeyDef(0x3D, "F4", 5, 5, 239, 27, 30, 30),
    KeyDef(0x3E, "F5", 6, 6, 298, 27, 30, 30),
    KeyDef(0x3F, "F6", 7, 7, 338, 27, 30, 30),
    KeyDef(0x40, "F7", 8, 8, 377, 27, 30, 30),
    KeyDef(0x41, "F8", 9, 9, 417, 27, 30, 30),
    KeyDef(0x42, "F9", 10, 10, 475, 27, 30, 30),
    KeyDef(0x43, "F10", 11, 11, 514, 27, 30, 30),
    KeyDef(0x44, "F11", 12, 12, 554, 27, 30, 30),
    KeyDef(0x45, "F12", 13, 13, 593, 27, 30, 30),
    # Row 1 (17 keys)
    KeyDef(0x35, "~`", 19, 19, 41, 81, 30, 30),
    KeyDef(0x1E, "!1", 20, 20, 82, 81, 30, 30),
    KeyDef(0x1F, "@2", 21, 21, 121, 81, 30, 30),
    KeyDef(0x20, "#3", 22, 22, 161, 81, 30, 30),
    KeyDef(0x21, "$4", 23, 23, 200, 81, 30, 30),
    KeyDef(0x22, "%5", 24, 24, 239, 81, 30, 30),
    KeyDef(0x23, "^6", 25, 25, 279, 81, 30, 30),
    KeyDef(0x24, "&7", 26, 26, 318, 81, 30, 30),
    KeyDef(0x25, "*8", 27, 27, 357, 81, 30, 30),
    KeyDef(0x26, "(9", 28, 28, 397, 81, 30, 30),
    KeyDef(0x27, ")0", 29, 29, 436, 81, 30, 30),
    KeyDef(0x2D, "_-", 30, 30, 475, 81, 30, 30),
    KeyDef(0x2E, "+=", 31, 31, 514, 81, 30, 30),
    KeyDef(0x2A, "Backspace", 103, 103, 553, 81, 70, 30),
    KeyDef(0x49, "Ins", 116, 116, 646, 81, 30, 30),
    KeyDef(0x4A, "Home", 117, 117, 686, 81, 30, 30),
    KeyDef(0x4B, "PgUp", 118, 118, 726, 81, 30, 30),
    # Row 2 (17 keys)
    KeyDef(0x2B, "Tab", 37, 37, 41, 117, 52, 30),
    KeyDef(0x14, "Q", 38, 38, 102, 117, 30, 30),
    KeyDef(0x1A, "W", 39, 39, 141, 117, 30, 30),
    KeyDef(0x08, "E", 40, 40, 180, 117, 30, 30),
    KeyDef(0x15, "R", 41, 41, 220, 117, 30, 30),
    KeyDef(0x17, "T", 42, 42, 259, 117, 30, 30),
    KeyDef(0x1C, "Y", 43, 43, 298, 117, 30, 30),
    KeyDef(0x18, "U", 44, 44, 337, 117, 30, 30),
    KeyDef(0x0C, "I", 45, 45, 377, 117, 30, 30),
    KeyDef(0x12, "O", 46, 46, 416, 117, 30, 30),
    KeyDef(0x13, "P", 47, 47, 455, 117, 30, 30),
    KeyDef(0x2F, "{[", 48, 48, 494, 117, 30, 30),
    KeyDef(0x30, "}]", 49, 49, 534, 117, 30, 30),
    KeyDef(0x31, "|\\", 67, 67, 573, 117, 50, 30),
    KeyDef(0x4C, "Del", 119, 119, 646, 117, 30, 30),
    KeyDef(0x4D, "End", 120, 120, 686, 117, 30, 30),
    KeyDef(0x4E, "PgDn", 121, 121, 726, 117, 30, 30),
    # Row 3 (13 keys)
    KeyDef(0x39, "Caps", 55, 55, 41, 154, 62, 30),
    KeyDef(0x04, "A", 56, 56, 112, 154, 30, 30),
    KeyDef(0x16, "S", 57, 57, 151, 154, 30, 30),
    KeyDef(0x07, "D", 58, 58, 190, 154, 30, 30),
    KeyDef(0x09, "F", 59, 59, 229, 154, 30, 30),
    KeyDef(0x0A, "G", 60, 60, 269, 154, 30, 30),
    KeyDef(0x0B, "H", 61, 61, 308, 154, 30, 30),
    KeyDef(0x0D, "J", 62, 62, 348, 154, 30, 30),
    KeyDef(0x0E, "K", 63, 63, 387, 154, 30, 30),
    KeyDef(0x0F, "L", 64, 64, 426, 154, 30, 30),
    KeyDef(0x33, ":;", 65, 65, 465, 154, 30, 30),
    KeyDef(0x34, "\"'", 66, 66, 505, 154, 30, 30),
    KeyDef(0x28, "Enter", 85, 85, 544, 154, 79, 30),
    # Row 4 (13 keys)
    KeyDef(0xE1, "Shift_L", 73, 73, 41, 191, 81, 30),
    KeyDef(0x1D, "Z", 74, 74, 131, 191, 30, 30),
    KeyDef(0x1B, "X", 75, 75, 170, 191, 30, 30),
    KeyDef(0x06, "C", 76, 76, 209, 191, 30, 30),
    KeyDef(0x19, "V", 77, 77, 249, 191, 30, 30),
    KeyDef(0x05, "B", 78, 78, 288, 191, 30, 30),
    KeyDef(0x11, "N", 79, 79, 327, 191, 30, 30),
    KeyDef(0x10, "M", 80, 80, 367, 191, 30, 30),
    KeyDef(0x36, ",<", 81, 81, 406, 191, 30, 30),
    KeyDef(0x37, ".>", 82, 82, 446, 191, 30, 30),
    KeyDef(0x38, "/?", 83, 83, 485, 191, 30, 30),
    KeyDef(0xE5, "Shift_R", 84, 84, 524, 191, 99, 30),
    KeyDef(0x52, "↑", 101, 101, 686, 191, 30, 30),
    # Row 5 (11 keys)
    KeyDef(0xE0, "Ctrl_L", 91, 91, 41, 227, 42, 30),
    KeyDef(0xE3, "Win_L", 92, 92, 90, 227, 42, 30),
    KeyDef(0xE2, "Alt_L", 93, 93, 139, 227, 42, 30),
    KeyDef(0x2C, "Space", 94, 94, 188, 227, 238, 30),
    KeyDef(0xE6, "Alt_R", 95, 95, 435, 227, 42, 30),
    KeyDef(0xAF, "Fn", 96, 96, 484, 227, 42, 30),
    KeyDef(0x65, "Menu", 97, 97, 533, 227, 42, 30),
    KeyDef(0xE4, "Ctrl_R", 98, 98, 581, 227, 42, 30),
    KeyDef(0x50, "←", 99, 99, 646, 227, 30, 30),
    KeyDef(0x51, "↓", 100, 100, 686, 227, 30, 30),
    KeyDef(0x4F, "→", 102, 102, 726, 227, 30, 30),
)

KEYS_BY_LIGHT_INDEX: dict[int, KeyDef] = {k.light_index: k for k in KD87A_KEYS}

# Copied verbatim from KD21B-keyboard.xml (21 keys; identical codes/indices to KD21A-keyboard.xml).
NUMPAD_KEYS: tuple[KeyDef, ...] = (
    # Row 0 (4 keys)
    KeyDef(0x4C, "Del", 119, 119, 325, 28, 30, 28),
    KeyDef(0x4A, "Home", 117, 117, 364, 28, 30, 28),
    KeyDef(0x4B, "PgUp", 118, 118, 404, 28, 30, 28),
    KeyDef(0x4E, "PgDn", 121, 121, 443, 28, 30, 28),
    # Row 1 (4 keys)
    KeyDef(0x53, "Num", 32, 32, 325, 81, 30, 28),
    KeyDef(0x54, "/", 33, 33, 364, 81, 30, 28),
    KeyDef(0x55, "*", 34, 34, 404, 81, 30, 28),
    KeyDef(0x56, "-", 122, 122, 443, 81, 30, 28),
    # Row 2 (4 keys)
    KeyDef(0x5F, "7", 50, 50, 325, 117, 30, 28),
    KeyDef(0x60, "8", 51, 51, 364, 117, 30, 28),
    KeyDef(0x61, "9", 52, 52, 404, 117, 30, 28),
    KeyDef(0x57, "+", 123, 123, 443, 117, 30, 63),
    # Row 3 (3 keys)
    KeyDef(0x5C, "4", 68, 68, 325, 153, 30, 28),
    KeyDef(0x5D, "5", 69, 69, 364, 153, 30, 28),
    KeyDef(0x5E, "6", 70, 70, 404, 153, 30, 28),
    # Row 4 (4 keys)
    KeyDef(0x59, "1", 86, 86, 325, 189, 30, 28),
    KeyDef(0x5A, "2", 87, 87, 364, 189, 30, 28),
    KeyDef(0x5B, "3", 88, 88, 404, 189, 30, 28),
    KeyDef(0x58, "Enter", 106, 106, 443, 189, 30, 64),
    # Row 5 (2 keys)
    KeyDef(0x62, "0", 104, 104, 325, 225, 69, 28),
    KeyDef(0x63, ".", 105, 105, 404, 225, 30, 28),
)

KD87A_SPEC = DeviceSpec(
    id="kd87a",
    name="KD-87A",
    vid=VID,
    pids=PIDS,
    keys=KD87A_KEYS,
    src_bounds=(26, 14, 746, 260),
    has_tft=True,
    has_clock=True,
)

NUMPAD_SPEC = DeviceSpec(
    id="numpad",
    name="Numpad",
    vid=VID,
    pids=NUMPAD_PIDS,
    keys=NUMPAD_KEYS,
    src_bounds=(311, 14, 176, 253),
    has_tft=False,
    has_clock=False,
)

DEVICE_SPECS: dict[str, DeviceSpec] = {
    "kd87a": KD87A_SPEC,
    "numpad": NUMPAD_SPEC,
}

# (mode_id, ru_name, supports_color, supports_speed, supports_direction)
LIGHTING_MODES: tuple[tuple[int, str, bool, bool, bool], ...] = (
    (0x01, "Статичный", True, False, False),
    (0x02, "Отклик", True, True, False),
    (0x03, "Затухание", True, True, False),
    (0x04, "Звёзды", True, True, False),
    (0x05, "Дождь", True, True, False),
    (0x06, "Все цвета", False, True, False),
    (0x07, "Дыхание", True, True, False),
    (0x08, "Спектр", False, True, False),
    (0x09, "Рябь от центра", True, True, False),
    (0x0A, "Вертикальная волна", True, True, True),
    (0x0B, "Горизонтальная волна", True, True, True),
    (0x0C, "Радар", True, True, True),
    (0x0D, "Сияние", True, True, False),
    (0x0E, "Вспышка", True, True, False),
    (0x0F, "Круги", True, True, False),
    (0x10, "Поток", True, True, True),
    (0x11, "Волна", True, True, True),
    (0x12, "Диагональ", True, True, True),
    (0x13, "Мерцание", True, True, True),
    (0x80, "Своя подсветка", False, False, False),
    (0x00, "Выключить", False, False, False),
)

LIGHTING_MODES_MAP: dict[int, tuple[str, bool, bool, bool]] = {
    m[0]: (m[1], m[2], m[3], m[4]) for m in LIGHTING_MODES
}

# (label, hid_usage_code)
HID_KEYCODES: tuple[tuple[str, int], ...] = (
    *( (chr(ord("A") + i), 0x04 + i) for i in range(26) ),
    ("1", 0x1E), ("2", 0x1F), ("3", 0x20), ("4", 0x21), ("5", 0x22),
    ("6", 0x23), ("7", 0x24), ("8", 0x25), ("9", 0x26), ("0", 0x27),
    ("Enter", 0x28), ("Esc", 0x29), ("Backspace", 0x2A), ("Tab", 0x2B),
    ("Space", 0x2C), ("-", 0x2D), ("=", 0x2E), ("[", 0x2F), ("]", 0x30),
    ("\\", 0x31), (";", 0x33), ("'", 0x34), ("`", 0x35), (",", 0x36),
    (".", 0x37), ("/", 0x38), ("Caps Lock", 0x39),
    *( (f"F{i}", 0x39 + i) for i in range(1, 13) ),
    ("Print Screen", 0x46), ("Scroll Lock", 0x47), ("Pause", 0x48),
    ("Insert", 0x49), ("Home", 0x4A), ("Page Up", 0x4B),
    ("Delete", 0x4C), ("End", 0x4D), ("Page Down", 0x4E),
    ("→", 0x4F), ("←", 0x50), ("↓", 0x51), ("↑", 0x52),
    ("Num Lock", 0x53),
    ("Num /", 0x54), ("Num *", 0x55), ("Num -", 0x56), ("Num +", 0x57), ("Num Enter", 0x58),
    ("Num 1", 0x59), ("Num 2", 0x5A), ("Num 3", 0x5B), ("Num 4", 0x5C), ("Num 5", 0x5D),
    ("Num 6", 0x5E), ("Num 7", 0x5F), ("Num 8", 0x60), ("Num 9", 0x61), ("Num 0", 0x62),
    ("Num .", 0x63),
    ("Menu / App", 0x65),
    ("Ctrl (лев.)", 0xE0), ("Shift (лев.)", 0xE1), ("Alt (лев.)", 0xE2), ("Win (лев.)", 0xE3),
    ("Ctrl (прав.)", 0xE4), ("Shift (прав.)", 0xE5), ("Alt (прав.)", 0xE6), ("Win (прав.)", 0xE7),
)

HID_KEYCODES_MAP: dict[int, str] = {code: name for name, code in HID_KEYCODES}

HID_KEYCODE_SHORT: dict[int, str] = {
    0x28: "Ent",
    0x2A: "BkSp",
    0x2C: "Spc",
    0x39: "Caps",
    0x46: "PrtSc",
    0x47: "ScrLk",
    0x48: "Pause",
    0x49: "Ins",
    0x4A: "Home",
    0x4B: "PgUp",
    0x4C: "Del",
    0x4D: "End",
    0x4E: "PgDn",
    0x53: "NumLk",
    0x54: "Num/",
    0x55: "Num*",
    0x56: "Num-",
    0x57: "Num+",
    0x58: "NEnt",
    0x59: "Num1",
    0x5A: "Num2",
    0x5B: "Num3",
    0x5C: "Num4",
    0x5D: "Num5",
    0x5E: "Num6",
    0x5F: "Num7",
    0x60: "Num8",
    0x61: "Num9",
    0x62: "Num0",
    0x63: "Num.",
    0x65: "Menu",
    0xE0: "LCtrl",
    0xE1: "LShft",
    0xE2: "LAlt",
    0xE3: "LWin",
    0xE4: "RCtrl",
    0xE5: "RShft",
    0xE6: "RAlt",
    0xE7: "RWin",
}

MODIFIER_CODE_TO_BIT: dict[int, int] = {
    0xE0: 0x01,  # LCtrl
    0xE1: 0x02,  # LShift
    0xE2: 0x04,  # LAlt
    0xE3: 0x08,  # LWin
    0xE4: 0x10,  # RCtrl
    0xE5: 0x20,  # RShift
    0xE6: 0x40,  # RAlt
    0xE7: 0x80,  # RWin
}

# Consumer / multimedia codes (1-byte codes matching stock firmware page 0x03)
MULTIMEDIA_CODES: tuple[tuple[str, int], ...] = (
    ("Воспр. / Пауза", 0xCD),
    ("Стоп", 0xB7),
    ("Предыдущий трек", 0xB6),
    ("Следующий трек", 0xB5),
    ("Громкость +", 0xE9),
    ("Громкость -", 0xEA),
    ("Без звука", 0xE2),
    ("Калькулятор", 0x92),
    ("Браузер (Домой)", 0x23),
    ("Поиск", 0x21),
    ("Почта", 0x8A),
)

MULTIMEDIA_CODES_MAP: dict[int, str] = {code: name for name, code in MULTIMEDIA_CODES}

# (label, p1_sub_action, p2_button)
MOUSE_ACTIONS: tuple[tuple[str, int, int], ...] = (
    ("Левая кнопка (ЛКМ)", 0x01, 0x01),
    ("Правая кнопка (ПКМ)", 0x01, 0x02),
    ("Средняя кнопка (СКМ)", 0x01, 0x04),
    ("Назад (Mouse 4)", 0x01, 0x08),
    ("Вперёд (Mouse 5)", 0x01, 0x10),
    ("Скролл вверх", 0x02, 0x01),
    ("Скролл вниз", 0x02, 0xFF),
)


def format_action_short(action: list[int] | tuple[int, ...]) -> str:
    """Short label for a remapped keycap."""
    if not action or len(action) < 4:
        return ""
    page, p1, p2, _p3 = action[:4]
    if page == 0x00:
        return ""
    if page == 0x05 and p1 == 0x03:
        return "OFF"
    if page == 0x02:
        parts = []
        if p1 & 0x11:
            parts.append("C")
        if p1 & 0x22:
            parts.append("S")
        if p1 & 0x44:
            parts.append("A")
        if p1 & 0x88:
            parts.append("W")
        kshort = HID_KEYCODE_SHORT.get(p2) or HID_KEYCODES_MAP.get(p2, "")[:5]
        if p2 == 0 and p1 in MODIFIER_CODE_TO_BIT.values():
            for code, bit in MODIFIER_CODE_TO_BIT.items():
                if bit == p1:
                    return HID_KEYCODE_SHORT.get(code, "MOD")
        if parts and kshort:
            return "+".join(parts) + "+" + kshort[:4]
        if kshort:
            return kshort
        return "+".join(parts) or "KEY"
    if page == 0x03:
        short = {
            0xCD: "⏯", 0xB7: "■", 0xB6: "⏮", 0xB5: "⏭",
            0xE9: "V+", 0xEA: "V-", 0xE2: "MUTE", 0x92: "CALC",
            0x23: "WEB", 0x21: "FIND", 0x8A: "MAIL",
        }
        return short.get(p1, "MED")
    if page == 0x01:
        if p1 == 0x02:
            return "↑WHL" if p2 == 0x01 else "↓WHL"
        return {0x01: "LMB", 0x02: "RMB", 0x04: "MMB", 0x08: "M4", 0x10: "M5"}.get(p2, "MS")
    return "MAP"


def format_action_full(action: list[int] | tuple[int, ...]) -> str:
    """Human-readable label for tooltips and editor status."""
    if not action or len(action) < 4:
        return "По умолчанию"
    page, p1, p2, _p3 = action[:4]
    if page == 0x00:
        return "По умолчанию"
    if page == 0x05 and p1 == 0x03:
        return "Отключена"
    if page == 0x02:
        if p2 == 0 and p1 in MODIFIER_CODE_TO_BIT.values():
            for code, bit in MODIFIER_CODE_TO_BIT.items():
                if bit == p1:
                    return HID_KEYCODES_MAP.get(code, "Модификатор")
        parts = []
        if p1 & 0x11:
            parts.append("Ctrl")
        if p1 & 0x22:
            parts.append("Shift")
        if p1 & 0x44:
            parts.append("Alt")
        if p1 & 0x88:
            parts.append("Win")
        kname = HID_KEYCODES_MAP.get(p2, "")
        if kname:
            parts.append(kname)
        return " + ".join(parts) if parts else "Клавиша"
    if page == 0x03:
        return MULTIMEDIA_CODES_MAP.get(p1, f"Мультимедиа (0x{p1:02X})")
    if page == 0x01:
        for label, mp1, mp2 in MOUSE_ACTIONS:
            if mp1 == p1 and mp2 == p2:
                return label
        return "Действие мыши"
    return f"Переназначено (0x{page:02X})"
