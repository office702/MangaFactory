"""Default presets, layout, the first surgery type and its draft assets.

Wording follows healthcaregame's 通用提示词.md (lmx-liver), split into reusable pieces.
Everything here is editable in the workbench afterwards; re-running the seed only fills
in what is missing and never overwrites edits.
"""

NEGATIVE_COMMON = [
    "画面中不出现可读的文字、数字、波形、标志、水印或游戏界面",
    "监护仪和麻醉机屏幕为黑屏、背对镜头或虚焦",
    "不使用红色报警滤镜",
    "不出现多余的手或肢体，人物结构完整、比例正常",
    "不是卡通、二次元、蜡像或塑料质感",
]

STYLE_PRESETS = [
    {
        "code": "intraop_or", "name": "术中 · 手术室", "phase": "术中",
        "prompt_zh": "写实临床教学纪实摄影，明亮的浅蓝色手术室：浅蓝墙板、两盏圆形 LED 无影灯、不锈钢器械柜、绿色手术铺巾，均匀柔和的白光，自然肤色，布料纹理清晰",
        "prompt_en": "Photorealistic clinical teaching documentary photo in a bright pale-blue operating room: pale-blue wall panels, two round LED surgical lights, stainless-steel cabinets, green surgical drapes, soft even white light, natural skin tones, visible fabric texture",
        "camera_defaults": {"lens": "28mm 广角", "height": "人眼高度"},
    },
    {
        "code": "intraop_crisis", "name": "术中 · 危急", "phase": "术中",
        "prompt_zh": "写实临床教学纪实摄影，同一间浅蓝色手术室，光线不变；人物动作明显紧张、节奏加快但有序，器械台上物品增多",
        "prompt_en": "Photorealistic clinical documentary photo, same pale-blue operating room and lighting; staff visibly tense and moving quickly but orderly",
        "camera_defaults": {"lens": "28mm 广角", "height": "略高机位"},
    },
    {
        "code": "preop_ward", "name": "术前 · 病房", "phase": "术前",
        "prompt_zh": "写实临床教学纪实摄影，明亮的普通病房，自然窗光加柔和顶灯，干净整洁，自然肤色，布料纹理清晰",
        "prompt_en": "Photorealistic clinical documentary photo in a bright general ward, natural window light with soft ceiling light, clean and tidy",
        "camera_defaults": {"lens": "35mm", "height": "人眼高度"},
    },
    {
        "code": "postop_icu", "name": "术后 · ICU", "phase": "术后",
        "prompt_zh": "写实临床教学纪实摄影，ICU 单间床旁，冷白色顶灯，床旁输液泵、呼吸机和监护设备，整洁安静",
        "prompt_en": "Photorealistic clinical documentary photo at an ICU bedside, cool white ceiling light, infusion pumps, ventilator and monitors, quiet and tidy",
        "camera_defaults": {"lens": "35mm", "height": "人眼高度"},
    },
    {
        "code": "office_discussion", "name": "术前 · 办公室讨论", "phase": "术前",
        "prompt_zh": "写实临床教学纪实摄影，麻醉科办公室，白墙、办公桌和阅片灯箱，日光灯照明",
        "prompt_en": "Photorealistic documentary photo in an anesthesiology office with desks and a film viewer",
        "camera_defaults": {"lens": "35mm"},
    },
]

LAYOUT = {
    "code": "anesthesia_game", "name": "麻醉教学游戏 16:9", "width": 1672, "height": 941, "aspect_ratio": "16:9",
    "left_top_clear_w": 0.30, "left_top_clear_h": 0.40, "right_quiet": 0.33, "output_format": "webp",
    "notes": "心电监护固定在左上角；右侧约三分之一被答题栏遮挡。", "is_default": True,
}

ETT_NOTES = (
    "一根细的透明经口气管导管从患者画面右侧口角引出，而不是从门牙正中伸出\n"
    "白色胶布横贴双颊固定导管\n"
    "导管接白色弯接头、浅青色湿热交换过滤器和透明波纹呼吸回路\n"
    "患者自然闭眼，眼部不贴护眼贴、不覆盖蓝色或绿色物品"
)

GLOBAL_ASSETS = [
    # characters
    {"code": "anes_doctor", "name": "麻醉医生", "asset_type": "character", "category": "anesthesiologist",
     "locked_appearance": "中国男性麻醉医生，约 40 岁，戴蓝色手术帽和外科口罩，穿深绿色手术服，戴白色无菌手套，神情专注",
     "correctness_notes": "手套为白色乳胶手套\n口罩完全遮住口鼻"},
    {"code": "surgeon_main", "name": "主刀外科医生", "asset_type": "character", "category": "surgeon",
     "locked_appearance": "中国男性外科医生，约 45 岁，戴眼镜，戴蓝色手术帽和外科口罩，穿绿色无菌手术衣，戴白色无菌手套",
     "correctness_notes": "无菌手术衣为背后系带的长袖手术衣\n双手保持在腰部以上、胸前无菌区"},
    {"code": "surgeon_assist", "name": "助手外科医生", "asset_type": "character", "category": "surgeon",
     "locked_appearance": "中国男性外科医生，约 35 岁，戴蓝色手术帽和外科口罩，穿绿色无菌手术衣，戴白色无菌手套"},
    {"code": "scrub_nurse", "name": "器械护士", "asset_type": "character", "category": "scrub_nurse",
     "locked_appearance": "中国女性器械护士，约 30 岁，戴蓝色手术帽和外科口罩，穿绿色无菌手术衣，戴白色无菌手套"},
    {"code": "circulating_nurse", "name": "巡回护士", "asset_type": "character", "category": "circulating_nurse",
     "locked_appearance": "中国女性巡回护士，约 30 岁，戴蓝色手术帽和外科口罩，穿蓝色短袖刷手服，未穿无菌手术衣"},
    # items
    {"code": "anesthesia_machine", "name": "麻醉机", "asset_type": "item", "category": "monitoring",
     "locked_appearance": "白色现代麻醉工作站，带挥发罐、呼吸回路接口和绿色储气囊，屏幕黑屏"},
    {"code": "patient_monitor", "name": "多参数监护仪", "asset_type": "item", "category": "monitoring",
     "locked_appearance": "吊臂安装的多参数监护仪，黑屏或背对镜头"},
    {"code": "video_laryngoscope", "name": "可视喉镜", "asset_type": "item", "category": "airway",
     "locked_appearance": "手持式可视喉镜，黑色手柄，顶部小屏幕，一次性透明镜片",
     "correctness_notes": "镜片弯曲方向朝下，屏幕朝向操作者"},
    {"code": "ett", "name": "经口气管导管", "asset_type": "item", "category": "airway",
     "locked_appearance": "细的透明 PVC 经口气管导管，带蓝色指示球囊和 15mm 白色接头",
     "correctness_notes": "导管为透明材质，套囊位于远端"},
    {"code": "hme_filter", "name": "湿热交换过滤器", "asset_type": "item", "category": "airway",
     "locked_appearance": "浅青色半透明湿热交换过滤器（HME），两端为标准接口"},
    {"code": "syringe_propofol", "name": "丙泊酚注射器", "asset_type": "item", "category": "infusion",
     "locked_appearance": "20ml 注射器，内为白色乳剂，贴空白标签",
     "correctness_notes": "药液为不透明白色乳剂"},
    {"code": "hemostat", "name": "止血钳", "asset_type": "item", "category": "surgical_instrument",
     "locked_appearance": "不锈钢弯止血钳，指环、齿扣和弯头清晰",
     "correctness_notes": "握持时拇指和无名指分别套入两个指环，钳尖朝向术野\n弯头弧度朝上"},
    {"code": "gauze", "name": "纱布", "asset_type": "item", "category": "surgical_instrument",
     "locked_appearance": "白色医用纱布块，可见编织纹理"},
    {"code": "gauze_bloody_pile", "name": "血纱布堆", "asset_type": "item", "category": "surgical_instrument",
     "locked_appearance": "器械台金属弯盘中堆放的多块浸血纱布，暗红色"},
    {"code": "blood_bag", "name": "血袋", "asset_type": "item", "category": "blood_product",
     "locked_appearance": "悬挂在输液架上的浓缩红细胞血袋，深红色，标签为空白",
     "correctness_notes": "血袋标签不可出现可读文字"},
    {"code": "blood_gas_analyzer", "name": "血气分析仪", "asset_type": "item", "category": "monitoring",
     "locked_appearance": "床旁血气分析仪，白色机身，屏幕黑屏"},
    {"code": "suction", "name": "吸引器", "asset_type": "item", "category": "surgical_instrument",
     "locked_appearance": "外科吸引管和吸引头，透明管路"},
    # scenes
    {"code": "or_standard", "name": "标准手术室", "asset_type": "scene", "category": "or", "transparent": False,
     "locked_appearance": "明亮的浅蓝色手术室：浅蓝墙板、两盏圆形 LED 无影灯、不锈钢器械柜、中央手术床、麻醉机位于床头",
     "variants": [
         {"label": "empty", "name": "标准手术室 · 空房间", "instruction": "手术床上无患者，铺好干净床单，设备整齐待用"},
         {"label": "ready", "name": "标准手术室 · 准备完毕", "instruction": "手术床已准备好，器械台铺好绿色无菌巾并摆放器械"},
         {"label": "in_surgery", "name": "标准手术室 · 手术中", "instruction": "手术床铺有绿色手术铺巾，器械台展开，吸引器和电刀连线就位"},
     ]},
    {"code": "ward_standard", "name": "普通病房", "asset_type": "scene", "category": "ward", "transparent": False,
     "locked_appearance": "明亮的普通病房，靠窗病床，床旁输液架、心电监护（黑屏）和床头柜"},
    {"code": "icu_bed", "name": "ICU 床位", "asset_type": "scene", "category": "icu", "transparent": False,
     "locked_appearance": "ICU 单间床位，床旁呼吸机、输液泵组、监护仪（黑屏），冷白色顶灯"},
    {"code": "anes_office", "name": "麻醉科办公室", "asset_type": "scene", "category": "office", "transparent": False,
     "locked_appearance": "麻醉科办公室，白墙、办公桌、电脑、阅片灯箱"},
]

TOPIC_TYPE = {
    "code": "open-hepatobiliary", "name": "开腹肝胆手术",
    "description": "开腹肝脏 / 胆道手术（如肝切除、胆道取石、胆肠吻合）。右上腹切口，术中出血风险高。",
}

TOPIC_ASSETS = [
    {"code": "field_open_ruq", "name": "右上腹开腹术野", "asset_type": "item", "category": "surgical_field", "transparent": False,
     "locked_appearance": "右上腹反 L 形开腹切口，周围绿色手术铺巾，肝拉钩牵开腹壁，可见肝脏表面",
     "correctness_notes": "切口位于右上腹（肋缘下），而不是腹部正中下方\n术野开放可见，而不是被铺巾完全覆盖",
     "variants": [
         {"label": "oozing", "name": "右上腹开腹术野 · 创面渗血", "instruction": "肝断面弥漫渗血，术野内有纱布压迫，吸引器在吸血",
          "correctness_notes": "渗血为创面弥漫渗出，而不是喷射状大血管出血"},
     ]},
    {"code": "liver_retractor", "name": "肝拉钩", "asset_type": "item", "category": "surgical_instrument",
     "locked_appearance": "不锈钢深部拉钩，宽叶片，用于牵开肋缘和肝脏"},
    {"code": "cell_saver", "name": "自体血回输机", "asset_type": "item", "category": "blood_product",
     "locked_appearance": "落地式自体血回收机，透明离心杯、收集罐和管路，屏幕黑屏"},
]

STEP_TEMPLATE = {
    "_default": {"variants": 2, "must_not": ["多余的手", "可读的监护数字"]},
    "ward": {
        "style_preset": "preop_ward", "location": "ward_standard",
        "camera": {"view": "床旁中景", "height": "人眼高度"},
        "characters": [{"code": "patient", "state": "ward_awake"}, {"code": "anes_doctor", "action": "站在床尾一侧拿着病历夹准备访视"}],
        "items": [],
        "action": "麻醉医生在床旁访视清醒的患者",
    },
    "preparation": {
        "style_preset": "intraop_or", "location": "or_standard", "scene_state": "empty",
        "camera": {"view": "手术室全景", "height": "人眼高度"},
        "characters": [],
        "items": ["anesthesia_machine", "patient_monitor", "video_laryngoscope", "ett"],
        "action": "麻醉前准备：无患者的手术室，麻醉机、监护仪和插管用物已准备好",
    },
    "office": {
        "style_preset": "office_discussion", "location": "anes_office",
        "characters": [{"code": "anes_doctor", "action": "与同事讨论麻醉方案"}],
    },
    "entry": {
        "style_preset": "intraop_or", "location": "or_standard", "scene_state": "ready",
        "camera": {"view": "从患者头端的全景", "height": "略高机位"},
        "characters": [
            {"code": "patient", "state": "or_awake"},
            {"code": "surgeon_main", "action": "手持手术核查单"},
            {"code": "anes_doctor", "action": "站在床头一侧"},
            {"code": "circulating_nurse", "action": "核对患者腕带"},
        ],
        "items": ["patient_monitor"],
        "action": "患者平卧于手术床，外科医生、麻醉医生、护士进行三方核查",
        "must_show": ["患者清醒平卧，佩戴腕带"],
    },
    "induction": {
        "style_preset": "intraop_or", "location": "or_standard", "scene_state": "ready",
        "camera": {"view": "麻醉医生第一视角，从患者头端俯看", "height": "低机位"},
        "characters": [
            {"code": "patient", "state": "or_supine"},
            {"code": "anes_doctor", "visible": "hands_only", "action": "推注白色乳剂注射器"},
            {"code": "circulating_nurse", "action": "在旁扶着患者手臂"},
        ],
        "items": ["syringe_propofol", "video_laryngoscope", "ett"],
        "action": "麻醉诱导：经静脉推注诱导药物，准备气管插管",
    },
    "surgery": {
        "style_preset": "intraop_or", "location": "or_standard", "scene_state": "in_surgery",
        "camera": {"view": "从床头麻醉区侧后方拍摄的全景", "height": "人眼高度"},
        "characters": [
            {"code": "patient", "state": "or_intubated"},
            {"code": "surgeon_main", "action": "在术野上方操作"},
            {"code": "surgeon_assist", "action": "协助牵开"},
            {"code": "scrub_nurse", "action": "传递器械"},
            {"code": "anes_doctor", "action": "坐在麻醉工作台旁记录"},
        ],
        "items": ["ett", "hme_filter", "field_open_ruq", "liver_retractor"],
        "action": "手术进行中，气氛专注、平静",
        "must_show": ["右上腹开放术野"],
    },
    "bloodloss": {
        "style_preset": "intraop_crisis", "location": "or_standard", "scene_state": "in_surgery",
        "camera": {"view": "从患者头端麻醉屏风后方略高处拍摄", "height": "略高机位"},
        "characters": [
            {"code": "patient", "state": "or_intubated"},
            {"code": "surgeon_main", "action": "用纱布压迫止血"},
            {"code": "surgeon_assist", "action": "持吸引器吸血"},
            {"code": "anes_doctor", "visible": "hands_only", "action": "调整输液管路"},
        ],
        "items": ["ett", "hme_filter", "field_open_ruq@oozing", "gauze_bloody_pile", "suction", "blood_bag"],
        "action": "术中大出血，血压下降，团队紧张处理",
        "must_show": ["右上腹开放术野与渗血创面"],
    },
    "shock": {
        "style_preset": "intraop_crisis", "location": "or_standard", "scene_state": "in_surgery",
        "camera": {"view": "从患者头端麻醉屏风后方略高处拍摄", "height": "略高机位"},
        "characters": [
            {"code": "patient", "state": "or_intubated"},
            {"code": "surgeon_main", "action": "反复用纱布压迫肝创面"},
            {"code": "surgeon_assist", "action": "持吸引器"},
            {"code": "anes_doctor", "visible": "hands_only", "action": "加压输血"},
        ],
        "items": ["ett", "hme_filter", "field_open_ruq@oozing", "gauze_bloody_pile", "blood_bag", "suction"],
        "action": "手术约 6 小时，肝创面弥漫渗血，循环难以维持",
        "must_show": ["右上腹开放术野与弥漫渗血"],
    },
    "icu": {
        "style_preset": "postop_icu", "location": "icu_bed",
        "camera": {"view": "ICU 床旁中景"},
        "characters": [{"code": "patient", "state": "icu_intubated"}, {"code": "anes_doctor", "action": "在床旁查看记录"}],
        "items": ["ett", "blood_bag"],
        "action": "术后 ICU 床旁随访，患者带气管导管，腹腔引流管在位",
    },
    "_keywords": {
        "血气": {"items": ["blood_gas_analyzer"]},
        "输血": {"items": ["blood_bag"]},
        "自体血": {"items": ["cell_saver"]},
        "回输": {"items": ["cell_saver"]},
        "喉镜": {"items": ["video_laryngoscope"]},
        "插管": {"items": ["ett"]},
        "监护": {"items": ["patient_monitor"]},
    },
    "_case_assets": [
        {
            "code": "patient", "name": "患者", "asset_type": "character", "category": "patient",
            "locked_appearance": "虚构的中国男性患者（{patient}），体形消瘦，短发灰白，面容憔悴",
            "correctness_notes": "所有画面中为同一位患者，年龄、体形、发型一致",
            "variants": [
                {"label": "ward_awake", "name": "患者 · 病房清醒", "instruction": "穿蓝白条纹病号服半卧在病床上，清醒、神情平静"},
                {"label": "or_awake", "name": "患者 · 入室清醒", "instruction": "戴蓝色手术帽，穿病号服平卧于手术床，清醒，佩戴腕带，已连接心电电极"},
                {"label": "or_supine", "name": "患者 · 诱导中", "instruction": "戴蓝色手术帽平卧，眼睛半闭，口鼻无遮挡"},
                {"label": "or_intubated", "name": "患者 · 已插管", "instruction": "戴蓝色手术帽平卧，全麻已插管，自然闭眼",
                 "correctness_notes": ETT_NOTES},
                {"label": "icu_intubated", "name": "患者 · ICU 带管", "instruction": "ICU 病床上平卧，带气管导管接呼吸机，镇静状态，面色苍白",
                 "correctness_notes": ETT_NOTES},
            ],
        }
    ],
}
