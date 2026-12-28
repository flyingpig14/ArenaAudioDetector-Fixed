"""Use the system language for controls and item names."""

import ctypes

LANGS = (
    ("zh", "中文"),
    ("en", "English"),
    ("ja", "日本語"),
    ("ru", "Русский"),
)
DEFAULT_LANG = "en"


# --------------------------------------------------------------------------
# 系统语言检测
# --------------------------------------------------------------------------

def detect_system_language():
    # Windows GetUserDefaultUILanguage -> 主语言 ID（低 8 位）
    try:
        lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        prim = lcid & 0xFF
        table = {0x04: "zh", 0x09: "en", 0x11: "ja", 0x19: "ru"}
        if prim in table:
            return table[prim]
    except Exception:
        pass
    # 兜底：Python locale
    try:
        import locale
        loc = (locale.getdefaultlocale()[0] or "").lower()
        for pre, code in (("zh", "zh"), ("ja", "ja"), ("ru", "ru"), ("en", "en")):
            if loc.startswith(pre):
                return code
    except Exception:
        pass
    return DEFAULT_LANG


# --------------------------------------------------------------------------
# UI 字符串
# --------------------------------------------------------------------------

STR = {
    "zh": {
        "not_red": "不是红",
        "startup_failed": "启动失败，请关闭已打开的识别窗口后重试。",
        "overlay_settings": "浮窗设置",
        "preview_move": "拖动预览框调整位置",
        "overlay_scale": "浮窗大小",
        "quality": "显示品质",
        "red": "红",
        "gold": "金",
        "purple": "紫",
        "blue": "蓝",
        "select_one": "请至少选择一种品质",
        "save": "保存",
        "cancel": "取消",
        "reset": "恢复默认",
        "overlay_hint": "仅筛选同音候选，不能确定实际品质。",
        "save_failed": "保存失败，请检查设置目录的写入权限。",
        "title": "暗区音效识别",
        "source": "音频来源",
        "loopback": "播放",
        "input": "输入",
        "refresh": "刷新",
        "start": "开始监听",
        "stop": "停止监听",
        "idle": "未监听",
        "listening": "监听中",
        "starting": "正在连接",
        "reconnecting": "正在重连",
        "failed": "连接失败，请刷新或更换设备",
        "match_error": "识别失败，请重新启动监听",
        "no_device": "请连接音频设备后刷新",
        "hk_failed": "{shortcut} 不可用，重试中",
        "tier_labels": "普 稀 罕",
        "high_offer": "（高）",
        "odds_hint": "（高）表示同格数、同档次中较高的售价。",
        "ov_slots_compact": "{sizes} 格",
        "vertical_six_red": "竖6必红",
        "license_title": "用户协议与免责声明",
        "license_check": "我已阅读并同意遵守本协议",
        "license_accept": "同意并进入",
        "license_missing": "未找到协议文件，请从发行包获取 EULA.md。",
        "notice_title": "免责声明",
        "purpose": "本软件仅供个人学习与技术交流，请遵守游戏规则。",
        "risk": "识别结果可能有误。使用第三方工具可能导致账号受限或封禁。如游戏规则禁止使用，请退出。",
        "deletion": "建议在下载后 24 小时内删除试用副本。",
        "terms": "查看协议",
        "continue": "我已知晓",
        "exit": "退出",
        "record": "按下组合键 · Esc 取消",
        "invalid_key": "请加修饰键或按 F 键",
        "conflict": "不可用，保留 {shortcut}"
    },
    "en": {
        "not_red": "No red items",
        "startup_failed": "Startup failed. Close any open detector windows and retry.",
        "overlay_settings": "Overlay",
        "preview_move": "Drag this preview to move",
        "overlay_scale": "Scale",
        "quality": "Show items",
        "red": "Red",
        "gold": "Gold",
        "purple": "Purple",
        "blue": "Blue",
        "select_one": "Select at least one rarity",
        "save": "Save",
        "cancel": "Cancel",
        "reset": "Reset",
        "overlay_hint": "Filters candidates only. Sound cannot confirm rarity.",
        "save_failed": "Cannot save. Check folder permissions.",
        "title": "Arena Audio Detector",
        "source": "Audio source",
        "loopback": "Playback",
        "input": "Input",
        "refresh": "Refresh",
        "start": "Start",
        "stop": "Stop",
        "idle": "Idle",
        "listening": "Listening",
        "starting": "Connecting",
        "reconnecting": "Reconnecting",
        "failed": "Connection failed. Refresh or change source.",
        "match_error": "Recognition failed. Restart listening.",
        "no_device": "Connect an audio device and refresh",
        "hk_failed": "{shortcut} · Retrying",
        "tier_labels": "M U R",
        "high_offer": " (H)",
        "odds_hint": "(H) marks the higher price for this size and tier.",
        "ov_slots_compact": "{sizes} slots",
        "vertical_six_red": "2×3: Red",
        "license_title": "License Agreement & Disclaimer",
        "license_check": "I have read and agree to comply with this agreement",
        "license_accept": "Agree & Continue",
        "license_missing": "Agreement file not found. Obtain EULA.md from the release.",
        "notice_title": "Disclaimer",
        "purpose": "For personal learning and discussion. Follow the game rules.",
        "risk": "Results may be inaccurate. Third-party tools may lead to account restrictions or bans. Exit if the game prohibits them.",
        "deletion": "We recommend deleting the evaluation copy within 24 hours of downloading it.",
        "terms": "Terms",
        "continue": "Continue",
        "exit": "Exit",
        "record": "Press keys · Esc cancels",
        "invalid_key": "Use a modifier or F key",
        "conflict": "Kept {shortcut} · unavailable"
    },
    "ja": {
        "not_red": "赤なし",
        "startup_failed": "起動できません。検出ウィンドウを閉じて再試行してください。",
        "overlay_settings": "表示設定",
        "preview_move": "プレビューをドラッグして移動",
        "overlay_scale": "表示倍率",
        "quality": "表示する品質",
        "red": "赤",
        "gold": "金",
        "purple": "紫",
        "blue": "青",
        "select_one": "品質を1つ以上選択してください",
        "save": "保存",
        "cancel": "キャンセル",
        "reset": "初期設定",
        "overlay_hint": "候補の絞り込みです。音だけで品質は確定できません。",
        "save_failed": "保存できません。書き込み権限を確認してください。",
        "title": "アリーナ音声認識",
        "source": "音声入力",
        "loopback": "再生",
        "input": "入力",
        "refresh": "更新",
        "start": "開始",
        "stop": "停止",
        "idle": "停止中",
        "listening": "認識中",
        "starting": "接続中",
        "reconnecting": "再接続中",
        "failed": "接続できません。更新または入力を変更してください。",
        "match_error": "認識に失敗しました。再開してください。",
        "no_device": "機器を接続して更新してください",
        "hk_failed": "{shortcut} · 再試行中",
        "tier_labels": "普 稀 罕",
        "high_offer": "（高）",
        "odds_hint": "（高）は同じマス数・ランクの高い方の価格です。",
        "ov_slots_compact": "{sizes} マス",
        "vertical_six_red": "縦6は赤確定",
        "license_title": "利用規約と免責事項",
        "license_check": "本規約を読み、遵守することに同意します",
        "license_accept": "同意して続行",
        "license_missing": "規約ファイルが見つかりません。配布パッケージから EULA.md を取得してください。",
        "notice_title": "免責事項",
        "purpose": "個人の学習・技術交流用です。ゲームの規約に従ってください。",
        "risk": "誤認識やアカウント停止の可能性があります。外部ツールが禁止されている場合は終了してください。",
        "deletion": "試用コピーはダウンロード後24時間以内の削除をお勧めします。",
        "terms": "規約",
        "continue": "確認しました",
        "exit": "終了",
        "record": "キーを入力 · Esc で取消",
        "invalid_key": "修飾キーまたは F キーを使用",
        "conflict": "変更不可 · {shortcut} を維持"
    },
    "ru": {
        "not_red": "Нет красных",
        "startup_failed": "Ошибка запуска. Закройте окна детектора и повторите попытку.",
        "overlay_settings": "Оверлей",
        "preview_move": "Перетащите для перемещения",
        "overlay_scale": "Масштаб",
        "quality": "Редкость",
        "red": "Красный",
        "gold": "Золото",
        "purple": "Фиолет.",
        "blue": "Синий",
        "select_one": "Выберите хотя бы один цвет",
        "save": "Сохранить",
        "cancel": "Отмена",
        "reset": "Сброс",
        "overlay_hint": "Звук не определяет редкость. Фильтр меняет только список.",
        "save_failed": "Нет доступа для записи настроек.",
        "title": "Распознавание звуков",
        "source": "Источник звука",
        "loopback": "Выход",
        "input": "Вход",
        "refresh": "Обновить",
        "start": "Запустить",
        "stop": "Остановить",
        "idle": "Остановлено",
        "listening": "Активно",
        "starting": "Подключение",
        "reconnecting": "Переподключение",
        "failed": "Нет подключения. Смените источник.",
        "match_error": "Ошибка. Запустите снова.",
        "no_device": "Подключите устройство и обновите список",
        "hk_failed": "{shortcut} · Повтор",
        "tier_labels": "О Н Р",
        "high_offer": " (В)",
        "odds_hint": "(В) — более высокая цена для этого размера и класса.",
        "ov_slots_compact": "{sizes} ячеек",
        "vertical_six_red": "2×3: красный",
        "license_title": "Лицензионное соглашение и отказ от ответственности",
        "license_check": "Я прочитал и обязуюсь соблюдать это соглашение",
        "license_accept": "Принять и продолжить",
        "license_missing": "Файл соглашения не найден. Получите EULA.md из комплекта поставки.",
        "notice_title": "Предупреждение",
        "purpose": "Для личного обучения и обмена опытом. Соблюдайте правила игры.",
        "risk": "Возможны ошибки распознавания и блокировка аккаунта. Если правила запрещают сторонние программы, выйдите.",
        "deletion": "Рекомендуем удалить пробную копию в течение 24 часов после скачивания.",
        "terms": "Условия",
        "continue": "Понятно",
        "exit": "Выход",
        "record": "Нажмите клавиши · Esc",
        "invalid_key": "Модификатор или F-клавиша",
        "conflict": "Оставлено {shortcut}"
    }
}


ITEMS_RAW = {
 "floppy_drive": ("软盘驱动器", "Floppy Drive", "フロッピードライブ", "Дисковод"),
 "vga_cable": ("VGA 显示线", "VGA Display Cable", "VGAケーブル", "Кабель VGA"),
 "pipe_wrench": ("管钳", "Pipe Wrench", "パイプレンチ", "Трубный ключ"),
 "silver_badge": ("银质徽章", "Silver Badge", "銀のバッジ", "Серебряный значок"),
 "spur": ("马刺", "Spur", "拍車", "Шпора"),
 "wave_filter": ("滤波器", "Wave Filter", "フィルター", "Фильтр"),
 "military_canteen": ("军用水壶", "Military Canteen", "軍用水筒", "Армейская фляга"),
 "receiver": ("信号接收器", "Receiver", "受信機", "Приёмник"),
 "signal_jammer": ("信号干扰器", "Signal Jammer", "電波妨害装置", "Глушитель сигнала"),
 "dvd": ("DVD 播放器", "DVD", "DVDプレーヤー", "DVD-плеер"),
 # Merchant additions (2026-12-21). Unknown localizations use the site's English.
 # Chinese labels: MoreFun author posts https://www.gcores.com/articles/209015
 # and https://www.gcores.com/articles/205312 (EEG / Phaethon's Clock);
 # update text https://www.vgover.com/news/218825 (record / Amber Heart);
 # https://news.17173.com/content/11102026/001547044.shtml (Double-Neck Lute).
 "northern_stars_drink": ("Northern Stars Amber Drink",) * 4,
 "amber_heart": ("琥珀天心", "Amber Heart of Heaven", "Amber Heart of Heaven", "Amber Heart of Heaven"),
 "mrid_laptop": ("MRID 翻盖电脑",) + ("MRID Clamshell Laptop",) * 3,
 "civilization_record": ("文明之声", "Voice of Civilization Gold Record", "Voice of Civilization Gold Record", "Voice of Civilization Gold Record"),
 "eeg": ("脑电装置", "EEG", "EEG", "EEG"),
 "phaethon_clock": ("法厄同之钟", "Phaethon's Clock", "Phaethon's Clock", "Phaethon's Clock"),
 "double_neck_lute": ("双颈鲁特琴", "Double-Neck Lute", "Double-Neck Lute", "Double-Neck Lute"),
 "ice_sea_warship": ("冰海战船", "Ice Sea Warship", "氷海の戦船", "Боевой корабль ледяного моря"),
 "movable_type_set": ("活字印刷组", "Movable Type Set", "活版印刷セット", "Набор для печати"),
 "nuo_mask": ("傩戏面具", "Nuo Opera Mask", "儺戯の仮面", "Маска театра Но"),
 "studio_monitor": ("Studio Monitor",) * 4,
 "teapot":   ("古董茶壶", "Antique Teapot", "アンティークティーポット", "Старинный чайник"),
 "vase":     ("花瓶", "Vase", "花瓶", "Ваза"),
 "necklace": ("宝石项链", "Gem Necklace", "宝石ネックレス", "Ожерелье"),
 "star_of_kamona": ("卡莫纳之星", "Star of Kamona", "カモナの星", "Звезда Камоны"),
 "gold_block": ("金条", "Gold Block", "金塊", "Золотой слиток"),
 "satellite_model": ("卫星模型", "Satellite Model", "衛星模型", "Модель спутника"),
 "raw_diamond": ("钻石原石", "Raw Diamond Ore", "ダイヤ原石", "Неогранённый алмаз"),
 "lion":     ("狮子", "Lion", "ライオン", "Лев"),
 "thermal_module": ("热成像模块", "Thermal Imaging Module", "サーマルモジュール", "Тепловизорный модуль"),
 "target_locator": ("目标定位模块", "Target Locator Module", "目標測位モジュール", "Модуль целеуказания"),
 "antenna": ("天线", "Antenna", "アンテナ", "Антенна"),
 "artillery_scope": ("炮队镜", "Artillery Scope", "砲隊鏡", "Артиллерийская труба"),
 "oscilloscope": ("示波器", "Oscilloscope", "オシロスコープ", "Осциллограф"),
 "game_console": ("游戏机", "Game Console", "ゲーム機", "Игровая приставка"),
 "gyroscope": ("三轴陀螺仪", "Three-Axis Gyroscope", "3軸ジャイロ", "Трёхосевой гироскоп"),
 "hemera_menu": ("赫芙拉彩蛋", "Hefra Egg", "ヘフラの卵", "Яйцо Хефры"),
 "lens_array": ("同步阵列镜片", "Skyhook Synchronized Array Mirror", "レンズアレイ", "Набор линз"),
 "capsule_tv": ("胶囊电视", "Capsule TV", "カプセルTV", "Капсульный ТВ"),
 "armillary": ("承天浑仪", "Armillary Sphere", "浑儀", "Армиллярная сфера"),
 "quantum2000": ("量子2000", "Quantum 2000", "量子2000", "Квантум 2000"),
 "lyre": ("里拉琴", "Lyre", "リラ", "Лира"),
 "prototype_module": ("原型机模块", "Prototype Module", "プロトタイプモジュール", "Модуль прототипа"),
 "rebar_cutter": ("钢筋剪", "Rebar Cutter", "鉄筋カッター", "Кусачки для арматуры"),
 "hydraulic_wrench": ("液压扳手", "Hydraulic Wrench", "油圧レンチ", "Гидравлический ключ"),
 "drill": ("电钻", "Power Drill", "電動ドリル", "Дрель"),
 "tool_kit": ("工具套组", "Tool Kit", "ツールキット", "Набор инструментов"),
 "artillery_shell": ("炮弹", "Artillery Shell", "砲弾", "Артиллерийский снаряд"),
 "destiny_tablet": ("天命泥板", "Destiny Clay Tablet", "天命の粘土板", "Глиняная табличка судьбы"),
 "steel_pipe": ("钢管", "Steel Pipe", "スチールパイプ", "Стальная труба"),
 "car_battery": ("汽车蓄电池", "Car Battery", "カーバッテリー", "Автомобильный аккумулятор"),
 "titanium_plate": ("钛合金钢板", "Titanium Alloy Plate", "チタン合金板", "Титановая пластина"),
 "golden_mask": ("黄金面具", "Golden Mask", "黄金マスク", "Золотая маска"),
 "aerospace_navigator": ("航天导航仪", "Aerospace Navigator", "宇宙ナビゲーター", "Аэрокосмический навигатор"),
 "peacock_feather": ("孔雀羽扇", "Peacock Fan", "孔雀の羽扇", "Павлиний веер"),
 "true_matrix": ("真实矩阵", "True Matrix", "トゥルーマトリックス", "Истинная матрица"),
 "birdcage": ("鸟笼", "Birdcage", "鳥かご", "Птичья клетка"),
 "dawn": ("黎明", "Dawn", "夜明け", "Рассвет"),
 "aerospace_case": ("航太实验箱", "Aerospace Experiment Case", "宇宙実験ケース", "Аэрокосмический кейс"),
 "glucose_kit": ("血糖仪套装", "Blood Glucose Meter Kit", "血糖計キット", "Набор глюкометра"),
 "wiesel_diary": ("维塞尔日记", "Wiesel's Diary", "ヴィーゼルの日記", "Дневник Визеля"),
 "planet_child": ("行星之子", "Child of the Planet", "星の子", "Дитя планеты"),
 "nonlinear_detector": ("非线性探测仪", "Nonlinear Detector", "非線形検出器", "Нелинейный детектор"),
 "military_kit": ("军用工具包", "Military Toolkit", "軍用ツールキット", "Военный набор инструментов"),
 "white_snake": ("盘蛇金像", "Gold Snake", "蛇の黄金像", "Золотая статуя змеи"),
 "photoelectric_model": ("光电模型", "Photoelectric Model", "光電モデル", "Фотоэлектрическая модель"),
 "feast_statue": ("盛宴雕像", "Feast Statue", "饗宴の像", "Статуя пира"),
 "plaster_statue": ("石膏雕像", "Plaster Statue", "石膏像", "Гипсовая статуя"),
 "cipher_x7l": ("K7-L密码机", "K7-L Cipher Machine", "K7-L暗号機", "Шифратор K7-L"),
}
ITEMS = {k: dict(zip(("zh", "en", "ja", "ru"), v)) for k, v in ITEMS_RAW.items()}

# --------------------------------------------------------------------------
# I18n 门面
# --------------------------------------------------------------------------

class I18n:
    def __init__(self, lang=None):
        if lang not in dict(LANGS):
            lang = detect_system_language()
        self.lang = lang if lang in STR else DEFAULT_LANG

    def set_lang(self, lang):
        if lang in STR:
            self.lang = lang

    def t(self, key, **kw):
        s = STR.get(self.lang, STR[DEFAULT_LANG]).get(key)
        if s is None:
            s = STR[DEFAULT_LANG].get(key, key)
        if kw:
            try:
                s = s.format(**kw)
            except Exception:
                pass
        return s

    def item(self, key):
        d = ITEMS.get(key)
        if not d:
            return key
        return d.get(self.lang) or d[DEFAULT_LANG]
