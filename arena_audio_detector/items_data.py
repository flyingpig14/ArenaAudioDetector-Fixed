"""Map ABiBuilder sounds to candidate items, rarities and inventory dimensions."""

from arena_audio_detector.merchant_odds import NON_RED_SOUNDS

RED, GOLD, PURPLE, BLUE = "red", "gold", "purple", "blue"
RARITIES = (RED, GOLD, PURPLE, BLUE)
DEFAULT_RARITIES = (RED, GOLD, PURPLE)

ITEM_MAP = {
    32: {"kind": "single", "item": "teapot", "color": RED},
    30: {"kind": "group", "items": [
        ("vase", RED),
        ("northern_stars_drink", RED),
    ]},
    33: {"kind": "group", "items": [("necklace", RED), ("star_of_kamona", RED)]},
    28: {"kind": "single", "item": "lion", "color": RED},

    10: {"kind": "group", "items": [
        ("thermal_module", RED),
        ("target_locator", RED),
        ("antenna", GOLD),
        ("artillery_scope", GOLD),
        ("oscilloscope", PURPLE),
        ("game_console", GOLD),
        ("floppy_drive", BLUE),
        ("vga_cable", BLUE),
        ("wave_filter", BLUE),
        ("receiver", BLUE),
        ("signal_jammer", BLUE),
        ("dvd", BLUE),
    ]},

    18: {"kind": "group", "slot_hints": {6: "vertical_six_red"}, "items": [
        ("gyroscope", RED),
        ("hemera_menu", RED),
        ("lens_array", RED),
        ("capsule_tv", RED),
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
        ("gold_block", GOLD),
        ("satellite_model", GOLD),
        ("raw_diamond", GOLD),
        ("hydraulic_wrench", GOLD),
        ("pipe_wrench", BLUE),
        ("silver_badge", BLUE),
        ("spur", BLUE),
    ]},

    6: {"kind": "group", "items": [
        ("destiny_tablet", RED),
        ("steel_pipe", PURPLE),
        ("car_battery", GOLD),
        ("titanium_plate", GOLD),
    ]},

    22: {"kind": "group", "items": [
        ("golden_mask", RED),
        ("aerospace_navigator", RED),
        ("peacock_feather", RED),
        ("true_matrix", RED),
        ("birdcage", RED),
        ("dawn", RED),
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

    36: {"kind": "group", "items": [
        ("white_snake", RED),
        ("photoelectric_model", RED),
        ("feast_statue", RED),
        ("plaster_statue", PURPLE),
        ("cipher_x7l", GOLD),
        ("military_canteen", BLUE),
    ]},

    14: {"kind": "group", "items": [
        ("double_neck_lute", RED),
        ("ice_sea_warship", RED),
        ("movable_type_set", RED),
        ("nuo_mask", RED),
        ("studio_monitor", GOLD),
    ]},
}

# Inventory dimensions are metadata, not a property inferred from the sound.
# Only Arena Breakout: Infinite (PC) sources were used. These community tables
# were checked on 2026-12-20; they do not publish a pinned game-build version.
# Missing dimensions are unknown, never zero slots.
ITEM_SIZE_EDITION = "Arena Breakout: Infinite (PC)"
ITEM_SIZE_CHECKED_ON = "2026-12-21"
ITEM_SIZE_REFERENCES = {
    "abibuilder": {
        "url": "https://abibuilder.com/merchant",
        "title": "ABI Builder: Field Merchant Guide & Items",
        "note": "SSR catalog v1.0.0.151.10, source snapshot 2026-09-22; soundId, rarity and size fields checked 2026-12-21. Merchant catalog is not the full game inventory.",
    },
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
    "dvd": (2, 1),
    "signal_jammer": (1, 2),
    "receiver": (1, 2),
    "military_canteen": (2, 1),
    "wave_filter": (1, 1),
    "spur": (2, 1),
    "silver_badge": (1, 1),
    "pipe_wrench": (2, 1),
    "vga_cable": (2, 1),
    "floppy_drive": (2, 1),
    "northern_stars_drink": (2, 2),
    "amber_heart": (2, 3),
    "mrid_laptop": (2, 2),
    "civilization_record": (2, 2),
    "eeg": (2, 2),
    "phaethon_clock": (2, 2),
    "double_neck_lute": (2, 3),
    "studio_monitor": (2, 2),
    "necklace": (2, 2),
    "star_of_kamona": (2, 2),
    "gold_block": (2, 1),
    "satellite_model": (2, 1),
    "raw_diamond": (1, 2),
    "hemera_menu": (2, 2),
    "lens_array": (1, 2),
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
ITEM_SIZE_EVIDENCE = {
    "dvd": ("abibuilder", "DVD; id 408140005; sound 10"),
    "signal_jammer": ("abibuilder", "Signal Jammer; id 408120012; sound 10"),
    "receiver": ("abibuilder", "Receiver; id 408120011; sound 10"),
    "military_canteen": ("abibuilder", "Military Canteen; id 408120005; sound 36"),
    "wave_filter": ("abibuilder", "Wave Filter; id 408100005; sound 10"),
    "spur": ("abibuilder", "Spur; id 408080022; sound 18"),
    "silver_badge": ("abibuilder", "Silver Badge; id 408080011; sound 18"),
    "pipe_wrench": ("abibuilder", "Pipe Wrench; id 408050011; sound 18"),
    "vga_cable": ("abibuilder", "VGA Display Cable; id 408030024; sound 10"),
    "floppy_drive": ("abibuilder", "Floppy Drive; id 408030023; sound 10"),
    "northern_stars_drink": ("abibuilder", "Northern Stars Amber Drink; id 498060005; sound 30"),
    "amber_heart": ("abibuilder", "Amber Heart of Heaven; id 498080016; sound 18"),
    "mrid_laptop": ("abibuilder", "MRID Clamshell Laptop; id 498140005; sound 18"),
    "civilization_record": ("abibuilder", "Voice of Civilization Gold Record; id 498060004; sound 22"),
    "eeg": ("abibuilder", "EEG; id 498070002; sound 22"),
    "phaethon_clock": ("abibuilder", "Phaethon's Clock; id 498080002; sound 22"),
    "double_neck_lute": ("abibuilder", "Double-Neck Lute; id 498080025; sound 14"),
    "studio_monitor": ("abibuilder", "Studio Monitor; id 408030026; sound 14; rarity 5 (gold)"),
    "necklace": ("abibuilder", "Gem Necklace"),
    "star_of_kamona": ("abibuilder", "Star of Kamona Pendant"),
    "gold_block": ("abibuilder", "Gold Block"),
    "satellite_model": ("abibuilder", "Sergey 1 Satellite Model"),
    "raw_diamond": ("abibuilder", "Raw Diamond Ore"),
    "hemera_menu": ("abi_helper", "Hefra Egg"),
    "lens_array": ("abi_helper", "Skyhook Synchronized Array Mirror"),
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

# Player observations specify occupied slots without confirming the orientation.
OBSERVED_SLOTS = {"ice_sea_warship": 6, "movable_type_set": 6, "nuo_mask": 4}

# Sound 14 has no individual weights for these observations. This is the
# chance of red given the slot count, not the chance of each named item.
LUTE_RED_CHANCE = {6: 100, 4: None}
LUTE_RED_ITEMS = {key for key, color in ITEM_MAP[14]["items"] if color == RED}

ITEM_SIZE_UNKNOWN_REASONS = {}



def item_slots(item_key):
    """Return the occupied slots, or None when unknown."""
    size = ITEM_SIZES.get(item_key)
    return size[0] * size[1] if size is not None else OBSERVED_SLOTS.get(item_key)


def group_items_by_size(items):
    """Group (item_key, color) pairs by slot count, descending; unknown last.

    Preserve the original order and every candidate within each size group.
    Size metadata must never silently eliminate possible same-sound items.
    """
    groups = {}
    for item in items:
        groups.setdefault(item_slots(item[0]), []).append(item)
    return [(slots, groups[slots]) for slots in
            sorted(groups, key=lambda slots: (slots is None, -(slots or 0)))]


def entry_for_sound(sound_id):
    if sound_id in NON_RED_SOUNDS:
        return {"kind": "non_red"}
    return ITEM_MAP.get(sound_id)

def visible_candidates(entry, rarities):
    if entry["kind"] == "non_red":
        return []
    if entry["kind"] == "single":
        candidates = [(entry["item"], entry["color"])]
    else:
        candidates = entry["items"]
    selected = (item for item in candidates if item[1] in rarities)
    return [item for _, group in group_items_by_size(selected) for item in group]
