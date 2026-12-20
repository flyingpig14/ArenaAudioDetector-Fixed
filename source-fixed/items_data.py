# -*- coding: utf-8 -*-
"""
items_data.py —— 物品逻辑树（与界面语言无关）
================================================================
以 wav 模板文件为键，描述命中后应显示的结构：
  single : 单个候选结果
  group  : 共用音效的候选列表，items 为 (物品key, 颜色)
颜色 color ∈ {"red","gold","purple"}（红 / 金 / 紫，依据最新 Name_list）。
物品的多语言名称由 i18n.ITEMS 提供；本文件负责结构、颜色及已核对的占格。
该数据同时驱动：识别浮窗、主页面“大金清单”表格、匹配器模板加载。
"""

RED, GOLD, PURPLE = "red", "gold", "purple"

ITEM_MAP = {
    # —— 第一组：5 段独立音效，可单件识别（均为红色收藏品） ——
    "g1_01.wav": {"kind": "single", "item": "teapot", "color": RED},
    "g1_02.wav": {"kind": "group", "group": 1, "items": [
        ("vase", RED),
        ("northern_stars_drink", RED),
    ]},
    "g1_03.wav": {"kind": "single", "item": "necklace", "color": RED},
    "g1_04.wav": {"kind": "single", "item": "necklace", "color": RED},
    "g1_05.wav": {"kind": "single", "item": "lion", "color": RED},

    # —— 第二组：红(机密/热成像/定位) · 金(天线/炮队镜) · 紫(示波器/游戏机) ——
    "g2_common.wav": {"kind": "group", "group": 2, "items": [
        ("classified_docs", RED),
        ("thermal_module", RED),
        ("target_locator", RED),
        ("antenna", GOLD),
        ("artillery_scope", GOLD),
        ("oscilloscope", PURPLE),
        ("game_console", PURPLE),
    ]},

    # —— 第三组：红 9 · 紫 4(钢筋剪/电钻/工具套组/炮弹) · 金(液压扳手) ——
    "g3_common.wav": {"kind": "group", "group": 3, "items": [
        ("gyroscope", RED),
        ("hemera_menu", RED),
        ("lens_array", RED),
        ("capsule_tv", RED),
        ("chaos_matter", RED),
        ("armillary", RED),
        ("quantum2000", RED),
        ("lyre", RED),
        ("prototype_module", RED),
        ("amber_heart", RED),
        ("mrid_laptop", RED),
        ("rebar_cutter", PURPLE),
        ("drill", PURPLE),
        ("tool_kit", PURPLE),
        ("artillery_shell", PURPLE),
        ("hydraulic_wrench", GOLD),
    ]},

    # —— 第四组：红(天命泥板/理想国) · 紫(钢管) · 金(蓄电池/钛合金板) ——
    "g4_common.wav": {"kind": "group", "group": 4, "items": [
        ("destiny_tablet", RED),
        ("utopia", RED),
        ("steel_pipe", PURPLE),
        ("car_battery", GOLD),
        ("titanium_plate", GOLD),
    ]},

    # —— 第五组：红 7 · 金(实验箱/血糖仪/日记) · 紫(行星之子/非线性/军用包) ——
    "g5_common.wav": {"kind": "group", "group": 5, "items": [
        ("golden_mask", RED),
        ("aerospace_navigator", RED),
        ("peacock_feather", RED),
        ("true_matrix", RED),
        ("birdcage", RED),
        ("dawn", RED),
        ("robotic_arm", RED),
        ("civilization_record", RED),
        ("eeg", RED),
        ("phaethon_clock", RED),
        ("aerospace_case", GOLD),
        ("glucose_kit", GOLD),
        ("wiesel_diary", GOLD),
        ("planet_child", PURPLE),
        ("nonlinear_detector", PURPLE),
        ("military_kit", PURPLE),
    ]},

    # —— 第六组：红(白蛇/光电/盛宴) · 紫(石膏像) · 金(X7-L密码机) ——
    "g6_common.wav": {"kind": "group", "group": 6, "items": [
        ("white_snake", RED),
        ("photoelectric_model", RED),
        ("feast_statue", RED),
        ("plaster_statue", PURPLE),
        ("cipher_x7l", GOLD),
    ]},

    # Supplementary merchant sound 14. This is a result key, not a root WAV.
    "g7_common.wav": {"kind": "group", "group": 7, "items": [
        ("double_neck_lute", RED),
        ("studio_monitor", GOLD),
    ]},
}

# Inventory dimensions are metadata, not a property inferred from the sound.
# Only Arena Breakout: Infinite (PC) sources were used. These community tables
# were checked on 2026-12-20; they do not publish a pinned game-build version.
# A missing entry means "not verified", never zero slots. The original item
# existing identities and rarity colors are retained; merchant candidates added below.
ITEM_SIZE_EDITION = "Arena Breakout: Infinite (PC)"
ITEM_SIZE_CHECKED_ON = "2026-12-21"
ITEM_SIZE_REFERENCES = {
    "abibuilder": {
        "url": "https://abibuilder.com/merchant",
        "title": "ABI Builder: Field Merchant Guide & Items",
        "note": "SSR catalog v1.0.0.151.10, source snapshot 2026-09-22; soundId, rarity and size fields checked 2026-12-21. Merchant catalog is not the full game inventory.",
    },
    "distruct_chaos": {"url":"https://distruct.info/en/arena_breakout/wiki/chaotic-matter","title":"Distruct Infinite: Chaotic Matter","note":"Size field 2x2; acquisition text can be outdated."},
    "abi_db_robotic": {"url":"https://arenabreakout-infinite.com/items/quest-items/","title":"ABI Database: T-008 Robotic Arm","note":"Search-indexed item table: Size 1x3. Do not use the displayed price scale."},
    "distruct_detector": {"url":"https://distruct.info/en/arena_breakout/wiki/nonlinear-junction-detector","title":"Distruct Infinite: Non-linear Node Detector","note":"Size field and body both 3x1. Source rarity differs from upstream; only size adopted."},
    "beskor": {
        "url": "https://beskor.net/arenabreakout/items/miscellaneous/",
        "title": "Beskor: Arena Breakout: Infinite miscellaneous items",
        "note": "Independent database; states dimensions are read from game item tables.",
    },
    "abi_helper": {
        "url": "https://abihelper.pro/sounds",
        "title": "ABI Helper: Arena Breakout: Infinite field merchant crate sounds",
        "note": "Independent Infinite table; includes item dimensions alongside sound groups.",
    },
}

# Values are (columns, rows), retaining the orientation printed by the source.
ITEM_SIZES = {
    "northern_stars_drink": (2, 2),
    "amber_heart": (2, 3),
    "mrid_laptop": (2, 2),
    "civilization_record": (2, 2),
    "eeg": (2, 2),
    "phaethon_clock": (2, 2),
    "double_neck_lute": (2, 3),
    "studio_monitor": (2, 2),
    "necklace": (2, 2),
    "hemera_menu": (2, 2),
    "lens_array": (1, 2),
    "chaos_matter": (2, 2),
    "robotic_arm": (1, 3),
    "wiesel_diary": (1, 2),
    "planet_child": (1, 2),
    "nonlinear_detector": (3, 1),
    "white_snake": (2, 2),
    "photoelectric_model": (2, 2),
    "feast_statue": (2, 3),
    "cipher_x7l": (2, 2),
    "teapot": (2, 2),
    "vase": (2, 2),
    "lion": (3, 2),
    "classified_docs": (2, 1),
    "thermal_module": (2, 1),
    "target_locator": (2, 2),
    "antenna": (2, 2),
    "artillery_scope": (1, 3),
    "oscilloscope": (2, 1),
    "game_console": (1, 2),
    "gyroscope": (3, 2),
    "capsule_tv": (2, 3),
    "armillary": (2, 2),
    "quantum2000": (2, 3),
    "lyre": (2, 2),
    "prototype_module": (2, 2),
    "rebar_cutter": (3, 2),
    "drill": (2, 2),
    "tool_kit": (2, 2),
    "artillery_shell": (1, 2),
    "hydraulic_wrench": (2, 1),
    "destiny_tablet": (3, 2),
    "utopia": (3, 2),
    "steel_pipe": (1, 3),
    "car_battery": (3, 2),
    "titanium_plate": (2, 3),
    "golden_mask": (2, 3),
    "aerospace_navigator": (3, 2),
    "peacock_feather": (2, 2),
    "true_matrix": (2, 2),
    "birdcage": (2, 3),
    "dawn": (3, 2),
    "aerospace_case": (3, 2),
    "glucose_kit": (2, 1),
    "military_kit": (2, 1),
    "plaster_statue": (2, 3),
}

# Every filled value has a source plus that source's canonical item label, so
# translations and abbreviated labels can be reviewed without guessing sizes.
# The bundled Name_list.docx additionally says "lion (6 slots)"; it supplies no
# dimensions for the other entries.
ITEM_SIZE_EVIDENCE = {
    "northern_stars_drink": ("abibuilder", "Northern Stars Amber Drink; id 498060005; sound 30"),
    "amber_heart": ("abibuilder", "Amber Heart of Heaven; id 498080016; sound 18"),
    "mrid_laptop": ("abibuilder", "MRID Clamshell Laptop; id 498140005; sound 18"),
    "civilization_record": ("abibuilder", "Voice of Civilization Gold Record; id 498060004; sound 22"),
    "eeg": ("abibuilder", "EEG; id 498070002; sound 22"),
    "phaethon_clock": ("abibuilder", "Phaethon's Clock; id 498080002; sound 22"),
    "double_neck_lute": ("abibuilder", "Double-Neck Lute; id 498080025; sound 14"),
    "studio_monitor": ("abibuilder", "Studio Monitor; id 408030026; sound 14; rarity 5 (gold)"),
    "necklace": ("abi_helper", "Gem Necklace / Star of Kamona Pendant (both 2x2)"),
    "hemera_menu": ("abi_helper", "Hefra Egg"),
    "lens_array": ("abi_helper", "Skyhook Synchronized Array Mirror"),
    "chaos_matter": ("distruct_chaos", "Chaotic Matter"),
    "robotic_arm": ("abi_db_robotic", "T-008 Robotic Arm"),
    "wiesel_diary": ("abi_helper", "Voss' Journal"),
    "planet_child": ("abi_helper", "Space Boy Comic"),
    "nonlinear_detector": ("distruct_detector", "Non-linear Node Detector"),
    "white_snake": ("abi_helper", "Gold Snake"),
    "photoelectric_model": ("abi_helper", "Optoelectronic Hyperspace Model"),
    "feast_statue": ("abi_helper", "Majestic Sculpture"),
    "cipher_x7l": ("abi_helper", "K7-L Cipher Machine"),
    "teapot": ("beskor", "Antique Teapot"),
    "vase": ("beskor", "Vase"),
    "lion": ("beskor", "Gold Lion Statue"),
    "classified_docs": ("beskor", "Secret Document"),
    "thermal_module": ("beskor", "TI Module"),
    "target_locator": ("beskor", "Target Positioning Module"),
    "antenna": ("beskor", "Antenna"),
    "artillery_scope": ("beskor", "Artillery Periscope Binoculars"),
    "oscilloscope": ("abi_helper", "Oscilloscope"),
    "game_console": ("beskor", "Game Console"),
    "gyroscope": ("abi_helper", "Three-Axis Gyro Controller Prototype"),
    "capsule_tv": ("abi_helper", "Capsule TV"),
    "armillary": ("abi_helper", "Heavenly Sphere"),
    "quantum2000": ("abi_helper", "Quantum 2000 Toy Robot"),
    "lyre": ("abi_helper", "Lyre"),
    "prototype_module": ("abi_helper", "Prototype Calculation Module"),
    "rebar_cutter": ("beskor", "Hydraulic Rebar Cutter"),
    "drill": ("beskor", "Electric Drill"),
    "tool_kit": ("beskor", "Toolkit"),
    "artillery_shell": ("beskor", "Cannon Shell"),
    "hydraulic_wrench": ("beskor", "Hydraulic Wrench"),
    "destiny_tablet": ("abi_helper", '"Destiny" Gold Clay Tablet'),
    "utopia": ("beskor", "Utopia Hazmat Case"),
    "steel_pipe": ("beskor", "Steel Pipe"),
    "car_battery": ("beskor", "Car Battery"),
    "titanium_plate": ("beskor", "Titanium Alloy Plate"),
    "golden_mask": ("abi_helper", "Ancient Golden Mask Replica"),
    "aerospace_navigator": ("abi_helper", "Aerospace Navigator"),
    "peacock_feather": ("abi_helper", "Peacock Fan"),
    "true_matrix": ("abi_helper", "Real Matrix"),
    "birdcage": ("abi_helper", "Gilded Cage Music Box"),
    "dawn": ("abi_helper", '"Dawn"'),
    "aerospace_case": ("abi_helper", "Space Lab Toybox"),
    "glucose_kit": ("abi_helper", "Blood Glucose Meter Set"),
    "military_kit": ("abi_helper", "Military Tool Kit"),
    "plaster_statue": ("beskor", "Plaster Sculpture"),
}

# All current candidates have sourced dimensions. Future unknown items still return None.
ITEM_SIZE_UNKNOWN_REASONS = {}



def item_slots(item_key):
    """Return verified occupied slots, or None when dimensions are unknown."""
    size = ITEM_SIZES.get(item_key)
    return size[0] * size[1] if size is not None else None


def group_items_by_size(items):
    """Group (item_key, color) pairs by slot count, ascending; unknown last.

    Preserve the original order and every candidate within each size group.
    Size metadata must never silently eliminate possible same-sound items.
    """
    groups = {}
    for item in items:
        groups.setdefault(item_slots(item[0]), []).append(item)
    return [(slots, groups[slots]) for slots in
            sorted(groups, key=lambda slots: (slots is None, slots or 0))]


# Root templates remain the original ten; supplementary files live in their own
# directory so adding merchant sounds does not change the baseline whitening.
SUPPLEMENTARY_RESULT_WAVS = ("g7_common.wav",)
TEMPLATE_WAVS = [name for name in ITEM_MAP if name not in SUPPLEMENTARY_RESULT_WAVS]


def entry_for_wav(wav_name):
    return ITEM_MAP.get(wav_name)
