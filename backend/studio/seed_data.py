"""Default presets, layout, fictional cast, item catalog, the first surgery type and its kit.

Wording follows healthcaregame's 通用提示词.md / 提示词.md (lmx-liver). The cast are fictional
placeholder actors until real portraits (with consent) replace their anchors. Everything is
editable in the workbench; re-running the seed only fills in what is missing.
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
        "prompt_zh": "写实临床教学纪实摄影，明亮的浅蓝色麻醉科办公室或术前讨论室，办公桌、电脑和阅片屏，日光灯照明",
        "prompt_en": "Photorealistic documentary photo in a bright pale-blue anesthesiology office / pre-op meeting room",
        "camera_defaults": {"lens": "35mm"},
    },
]

LAYOUT = {
    "code": "anesthesia_game", "name": "麻醉教学游戏 16:9", "width": 1672, "height": 941, "aspect_ratio": "16:9",
    "left_top_clear_w": 0.30, "left_top_clear_h": 0.40, "right_quiet": 0.33, "output_format": "webp",
    "notes": "心电监护固定在左上角；右侧约三分之一被答题栏遮挡。", "is_default": True,
}

# ---------------------------------------------------------------- cast
# Standard poses every actor gets as variants; the collage composer picks one per shot.
POSES = {
    "standing": ("站立", "全身站立，正面微侧，双手自然交握于腰前"),
    "operating": ("俯身操作", "身体前倾，双手前伸在腰部以上做操作（手术台高度），视线向下"),
    "seated": ("坐姿记录", "坐在圆凳上，身体略前倾，一手持笔在记录板上书写"),
    "chart": ("持单核对", "站立，双手持病历夹或单据阅读、核对"),
    "talking": ("交谈", "站立，侧身与人交谈，一只手做讲解手势，神情专注"),
}

ROLE_LABELS = {
    "patient": "患者",
    "anesthesiologist": "麻醉医生",
    "surgeon_main": "主刀医生",
    "surgeon_assist": "助手医生",
    "scrub_nurse": "器械护士",
    "circulating_nurse": "巡回护士",
    "icu_doctor": "ICU 医生",
    "icu_nurse": "ICU 护士",
    "family": "家属",
}
# Which actor categories can fill a role (UI filter); free-form roles accept any character.
ROLE_CATEGORIES = {
    "anesthesiologist": ["anesthesiologist"],
    "surgeon_main": ["surgeon"],
    "surgeon_assist": ["surgeon"],
    "scrub_nurse": ["nurse"],
    "circulating_nurse": ["nurse"],
    "icu_doctor": ["icu_doctor", "anesthesiologist", "surgeon"],
    "icu_nurse": ["nurse"],
    "family": ["family"],
    "patient": ["patient"],
}

SCRUBS_ANES = "戴蓝色手术帽和浅绿色外科口罩，穿深绿色短袖刷手服，戴白色乳胶手套"
GOWN_SURGEON = "戴蓝色手术帽和浅绿色外科口罩，穿绿色长袖无菌手术衣，戴白色无菌手套"
SCRUBS_CIRC = "戴蓝色手术帽和浅绿色外科口罩，穿蓝色短袖刷手服，未穿无菌手术衣"

ACTORS = [
    {"code": "actor_zhang_wei", "name": "张伟（麻醉医生）", "category": "anesthesiologist",
     "locked_appearance": f"虚构的中国男性麻醉医生张伟，42 岁，国字脸，黑框眼镜，中等身材，{SCRUBS_ANES}",
     "correctness_notes": "口罩完全遮住口鼻\n手套为白色乳胶手套", "tags": ["actor", "temp-actor"]},
    {"code": "actor_zhao_min", "name": "赵敏（麻醉医生）", "category": "anesthesiologist",
     "locked_appearance": f"虚构的中国女性麻醉医生赵敏，38 岁，鹅蛋脸，短发收在帽内，偏瘦，{SCRUBS_ANES}",
     "correctness_notes": "口罩完全遮住口鼻", "tags": ["actor", "temp-actor"]},
    {"code": "actor_wang_jian", "name": "王建（肝胆外科主刀）", "category": "surgeon",
     "locked_appearance": f"虚构的中国男性肝胆外科主任医师王建，50 岁，鬓角花白，金属细框眼镜，身材高大，{GOWN_SURGEON}",
     "correctness_notes": "无菌手术衣为背后系带的长袖手术衣\n双手保持在腰部以上、胸前无菌区", "tags": ["actor", "temp-actor"]},
    {"code": "actor_li_ming", "name": "李明（外科助手）", "category": "surgeon",
     "locked_appearance": f"虚构的中国男性外科主治医师李明，33 岁，圆脸，中等身材，{GOWN_SURGEON}",
     "correctness_notes": "双手保持在腰部以上、胸前无菌区", "tags": ["actor", "temp-actor"]},
    {"code": "actor_liu_fang", "name": "刘芳（器械护士）", "category": "nurse",
     "locked_appearance": f"虚构的中国女性器械护士刘芳，32 岁，眉形细长，{GOWN_SURGEON}",
     "correctness_notes": "器械护士穿无菌手术衣、戴无菌手套", "tags": ["actor", "temp-actor"]},
    {"code": "actor_chen_jing", "name": "陈静（巡回护士）", "category": "nurse",
     "locked_appearance": f"虚构的中国女性巡回护士陈静，27 岁，马尾收在帽内，娇小，{SCRUBS_CIRC}",
     "correctness_notes": "巡回护士不穿无菌手术衣", "tags": ["actor", "temp-actor"]},
    {"code": "actor_sun_lei", "name": "孙磊（ICU 医生）", "category": "icu_doctor",
     "locked_appearance": "虚构的中国男性 ICU 主治医师孙磊，40 岁，寸头，穿白大褂（内搭浅蓝色刷手服），戴外科口罩，胸前挂听诊器",
     "tags": ["actor", "temp-actor"]},
    {"code": "actor_wu_ting", "name": "吴婷（ICU 护士）", "category": "nurse",
     "locked_appearance": "虚构的中国女性 ICU 护士吴婷，30 岁，戴白色护士帽和外科口罩，穿浅粉色护士服",
     "tags": ["actor", "temp-actor"]},
]

for _a in ACTORS:
    _a.setdefault("asset_type", "character")
    _a.setdefault("transparent", True)

# ---------------------------------------------------------------- patient pool
# Fictional patients covering sex x age band x build. A case picks one by its record (services/intake.py);
# clinical states (ward, intubated, ICU...) are made as global variants the first time a case needs them.
POOL_SEXES = [("m", "男性", "男孩"), ("f", "女性", "女孩")]
POOL_AGES = [("child", "儿童", "约 6 岁的中国"), ("young", "青年", "约 25 岁的中国青年"),
             ("mid", "中年", "约 48 岁的中国中年"), ("old", "老年", "约 70 岁的中国老年")]
POOL_BUILDS = [("thin", "瘦", "体形偏瘦，面颊略凹，四肢细"), ("avg", "中等", "体形中等，比例匀称"),
               ("heavy", "胖", "体形偏胖，脸圆，腹部明显隆起")]
POOL_HAIR = {
    ("m", "child"): "黑色短发", ("f", "child"): "黑色齐肩短发或扎小马尾",
    ("m", "young"): "黑色短发", ("f", "young"): "黑色中长发自然披肩或低扎",
    ("m", "mid"): "黑色短发夹少量白发", ("f", "mid"): "黑色齐耳短发夹少量白发",
    ("m", "old"): "花白短发，面部有明显皱纹", ("f", "old"): "花白短发，面部有明显皱纹",
}
PATIENT_POOL = []
for _s, _sex, _kid in POOL_SEXES:
    for _ag, _age, _who in POOL_AGES:
        for _b, _build, _body in POOL_BUILDS:
            _person = _who + (_kid if _ag == "child" else _sex)
            PATIENT_POOL.append({
                "code": f"pt_{_s}_{_ag}_{_b}", "name": f"患者 · {_age}{_sex} · {_build}",
                "asset_type": "character", "category": "patient", "transparent": True,
                "locked_appearance": f"虚构的{_person}患者，{_body}，{POOL_HAIR[(_s, _ag)]}，神情平和略显疲惫，"
                                     "穿蓝白竖条纹病号服（上衣和长裤），赤脚穿浅色病房拖鞋",
                "correctness_notes": "全身完整入镜，从头顶到双脚和拖鞋都可见\n病号服为蓝白竖条纹\n虚构人物，不与任何真实患者相似",
                "tags": ["patient-pool", f"sex:{_sex[0]}", f"age:{_age}", f"build:{_build}"],
            })

# ---------------------------------------------------------------- items
# size: large = floor equipment / stands, medium = hand-held devices, small = consumables.
ETT_NOTES = (
    "一根细的透明经口气管导管从患者画面右侧口角引出，而不是从门牙正中伸出\n"
    "白色胶布横贴双颊固定导管\n"
    "导管口端接透明可伸缩波纹延长管（蓝色接头），再接绿色半透明人工鼻（湿热交换过滤器）和透明波纹呼吸回路\n"
    "导管旁有白色牙垫，与导管一起用胶布固定\n"
    "患者自然闭眼，眼部不贴护眼贴、不覆盖蓝色或绿色物品"
)


def _item(code, name, category, appearance, size="medium", notes="", transparent=True):
    return {"code": code, "name": name, "asset_type": "item", "category": category, "locked_appearance": appearance,
            "correctness_notes": notes, "tags": [f"size:{size}"], "transparent": transparent}


ITEMS = [
    # monitoring / anesthesia
    _item("anesthesia_machine", "麻醉机", "anesthesia", "白色现代麻醉工作站，带挥发罐、呼吸回路接口和绿色储气囊，屏幕黑屏", "large"),
    _item("patient_monitor", "多参数监护仪", "monitoring", "吊臂或台式多参数监护仪，屏幕黑屏或背对镜头", "medium", "屏幕不显示可读数字或波形"),
    _item("ecg_electrodes", "心电电极片", "monitoring", "圆形白色一次性心电电极片和彩色导联线", "small"),
    _item("nibp_cuff", "无创血压袖带", "monitoring", "深蓝色成人无创血压袖带和灰色充气管", "small"),
    _item("spo2_probe", "血氧探头", "monitoring", "夹在手指上的灰白色指夹式血氧探头", "small"),
    _item("art_line_kit", "有创动脉测压套件", "monitoring", "透明压力传感器、三通和加压输液袋组成的动脉测压套件", "medium"),
    _item("stethoscope", "听诊器", "exam", "黑色双管听诊器，银色听头", "small"),
    _item("clipboard", "病历夹", "document", "深蓝色硬质病历夹，夹着纸张（文字不可读）", "small", "纸张上没有可读文字"),
    _item("report_folder", "检查报告与胸片袋", "document", "床头柜上的一叠检查报告和牛皮纸胸片袋，内容不可读", "small"),
    _item("consent_form", "手术知情同意单", "document", "一张手持的白色同意书，文字不可读", "small", "纸面不出现可读文字"),
    _item("transfusion_form", "输血单", "document", "粉色输血申请单，文字不可读", "small"),
    _item("lab_reports", "化验单", "document", "一叠化验单和输血记录，内容不可读", "small"),
    _item("ct_monitor", "阅片电脑屏", "document", "桌上的电脑显示器，显示模糊的腹部 CT 影像，没有文字", "medium", "影像模糊、无文字"),
    # airway
    _item("video_laryngoscope", "可视喉镜", "airway",
          "手持式可视喉镜：香槟金 / 枪灰色金属质感手柄，手柄末端连接一块灰色方形显示屏（屏幕黑屏），"
          "另一端为深色金属弧形镜片、镜片尖端有小镜头（也可换透明一次性镜片）", "medium",
          "镜片弯曲方向朝下进入口腔，显示屏在操作者一侧、朝向操作者\n手柄和镜片是一体的硬质器械，不是软管"),
    _item("ett", "经口气管导管", "airway", "细的透明 PVC 经口气管导管，带蓝色指示球囊和 15mm 白色接头", "small", "导管为透明材质，套囊位于远端"),
    _item("hme_filter", "湿热交换过滤器（人工鼻）", "airway",
          "绿色半透明圆盘状人工鼻（湿热交换过滤器），中间可见白色滤芯，两端为透明标准接口，侧面有白色采样口", "small",
          "颜色为绿色半透明（不是蓝色）"),
    _item("breathing_circuit", "呼吸回路", "airway", "透明波纹螺纹管呼吸回路，Y 形接头", "medium"),
    _item("catheter_mount", "可伸缩波纹延长管", "airway",
          "短段透明可伸缩波纹延长管，一端为蓝色透明接头，另一端带蓝色透明三通，连接在气管导管和人工鼻之间", "small"),
    _item("face_mask", "麻醉面罩", "airway",
          "成人麻醉面罩：透明罩体，蓝色充气垫圈，罩顶有蓝色四爪挂钩环和标准接口", "small",
          "面罩扣住口鼻，充气垫圈贴合面部"),
    _item("lma", "喉罩", "airway", "喉罩气道导管：肉粉色硅胶罩体，透明通气管和充气小管", "small"),
    _item("bite_block", "牙垫", "airway", "乳白色半透明塑料牙垫，细长直身，双纵向筋，一端为高低台阶，中段有横向限位翼片", "small",
          "保留牙垫的高低台阶和横向限位翼片。放在上下牙之间、气管导管一侧"),
    _item("reservoir_bag", "储气囊", "airway", "绿色橡胶储气囊（呼吸球囊），开口端为白色接头", "small"),
    # infusion / drugs
    _item("iv_stand", "输液架与液体", "infusion", "不锈钢输液架，挂着一袋透明晶体液和输液器", "large"),
    _item("three_way_stopcock", "静脉三通", "infusion", "蓝白色静脉输液三通阀，连接透明输液管", "small"),
    _item("syringe_propofol", "丙泊酚注射器", "infusion", "20ml 注射器，内为白色乳剂，贴空白标签", "small", "药液为不透明白色乳剂"),
    _item("syringe_tray", "注射器托盘", "infusion", "不锈钢托盘中整齐摆放几支贴空白标签的注射器", "small", "标签空白、不可读"),
    _item("syringe_50ml", "50ml 注射器", "infusion", "50ml 透明注射器，连接延长管", "small"),
    _item("syringe_pump", "微量注射泵", "infusion", "白色微量注射泵，装着 50ml 注射器，屏幕黑屏", "medium"),
    _item("vials_ampoules", "药瓶与安瓿", "infusion", "几支贴空白标签的玻璃药瓶和安瓿", "small", "药瓶标签空白，不出现药名"),
    _item("glucose_bag", "葡萄糖液体", "infusion", "一袋新挂上的透明葡萄糖输液袋", "small"),
    _item("infusion_pump", "输液泵组", "infusion", "床旁立柱上的多台输液泵，屏幕黑屏", "large"),
    _item("fluid_warmer", "加温输液装置", "infusion",
          "落地式输液加温仪：灰白色竖长方形主机低位固定在带万向轮的立柱底座上，侧面并列带黑色旋盖的透明长方形储液仓，"
          "正面小屏幕黑屏，机身引出透明无色加温管路", "large",
          "灰白色主机低位安装，侧面可见透明长方形储液仓，机身上不出现可读的品牌文字"),
    _item("forced_air_warmer", "充气式升温仪", "infusion",
          "充气式医用升温仪：深蓝色主机带小操作面板（屏幕黑屏），白色粗波纹送风管，主机放在带轮的不锈钢圆凳上", "large",
          "送风管连接到盖在患者身上的升温毯（如画面中有患者）"),
    _item("ultrasound_machine", "便携超声机", "monitoring",
          "推车式便携超声机：黑色笔记本式主机和键盘，下方带探头架和线缆，屏幕黑屏", "large"),
    # blood
    _item("blood_bag", "红细胞悬液血袋", "blood_product", "深红色红细胞悬液血袋，标签空白", "small", "血袋标签不可出现可读文字"),
    _item("plasma_bag", "血浆袋", "blood_product", "淡黄色新鲜冰冻血浆袋，标签空白", "small"),
    _item("blood_warmer", "加温输血装置", "blood_product",
          "与加温输液装置同款：灰白色竖长方形主机低位固定在带万向轮的立柱底座上，侧面并列带黑色旋盖的透明长方形储液仓，"
          "正面小屏幕黑屏，暗红色血液仅在透明加温管路中", "large",
          "侧面储液仓保持透明，暗红色血液仅在加温管路中，机身上不出现可读的品牌文字"),
    _item("blood_gas_syringe", "血气针", "blood_product", "小号肝素化动脉血气针，内有暗红色动脉血", "small"),
    _item("specimen_bag", "标本袋", "blood_product", "透明密封标本袋", "small"),
    _item("suction_canister_blood", "吸引瓶（血性液体）", "surgical", "透明吸引收集瓶，内有明显的暗红色血性液体", "medium",
          "保留透明瓶身，便于看出出血量（教学提示）"),
    _item("suction_stand_steel", "不锈钢吸引罐架", "surgical",
          "带中央提把的低矮不锈钢方架，内嵌两只透明空罐，罐口有窄不锈钢环和深色盖，两盖之间连接绿色吸引管", "medium",
          "两只吸引罐的罐身为透明塑料，可见后方结构；只有支架、提把、罐口窄环和卡扣采用不锈钢"),
    # surgical
    _item("hemostat", "止血钳", "surgical_instrument", "不锈钢弯止血钳，指环、齿扣和弯头清晰", "small",
          "握持时拇指和无名指分别套入两个指环，钳尖朝向术野\n弯头弧度朝上"),
    _item("gauze", "纱布", "surgical_instrument", "白色医用纱布块，可见编织纹理", "small"),
    _item("gauze_bloody_pile", "血纱布堆", "surgical_instrument", "器械台金属弯盘中堆放的多块浸血纱布，暗红色", "small"),
    _item("suction", "吸引器", "surgical_instrument", "外科吸引管和吸引头，透明管路", "small"),
    # emergency / ICU
    _item("defibrillator", "除颤仪", "emergency", "推车式除颤监护仪，电极板放在台面上待用，屏幕黑屏", "large"),
    _item("crash_cart", "抢救车", "emergency", "红色多层抽屉抢救车", "large"),
    _item("icu_ventilator", "ICU 呼吸机", "icu", "立式 ICU 呼吸机，屏幕黑屏，透明呼吸回路", "large"),
]

SCENES = [
    {"code": "or_standard", "name": "标准手术室", "asset_type": "scene", "category": "or", "transparent": False,
     "locked_appearance": "明亮的浅蓝色手术室：浅蓝墙板、两盏圆形 LED 无影灯、不锈钢器械柜、右侧墙内嵌浅灰蓝钢制壁橱、中央手术床、麻醉机位于床头",
     "correctness_notes": "右侧墙面入镜时，保留齐墙的浅灰蓝钢制壁橱，上下各一对不透明柜门，中间一只窄抽屉，均为内凹拉手，柜门无标签",
     "variants": [
         {"label": "empty", "name": "标准手术室 · 空房间", "instruction": "手术床铺好绿色床单但没有患者，麻醉机和器械柜已就位，两盏无影灯关闭或半开"},
         {"label": "ready", "name": "标准手术室 · 准备完毕", "instruction": "手术床已准备好，器械台铺好绿色无菌巾并摆放器械，无影灯打开"},
         {"label": "in_surgery", "name": "标准手术室 · 手术中", "instruction": "手术床铺有绿色手术铺巾，器械台展开，吸引器和电刀连线就位，无影灯对准术野"},
     ]},
    {"code": "ward_standard", "name": "普通病房", "asset_type": "scene", "category": "ward", "transparent": False,
     "locked_appearance": "明亮的普通病房，靠窗病床（无人），蓝色隔帘，床旁心电监护（黑屏）和床头柜"},
    {"code": "icu_bed", "name": "ICU 床位", "asset_type": "scene", "category": "icu", "transparent": False,
     "locked_appearance": "ICU 单间床位（无人），床旁设备带、监护仪（黑屏），冷白色顶灯"},
    {"code": "anes_office", "name": "麻醉科办公室", "asset_type": "scene", "category": "office", "transparent": False,
     "locked_appearance": "明亮的浅蓝色麻醉科办公室，办公桌、电脑和阅片屏，右侧为安静的墙面"},
]

GLOBAL_ASSETS = ACTORS + PATIENT_POOL + ITEMS + SCENES

TOPIC_TYPE = {
    "code": "open-hepatobiliary", "name": "开腹肝胆手术",
    "description": "开腹肝脏 / 胆道手术（如肝切除、胆道取石、胆肠吻合）。右上腹切口，术中出血风险高。",
}

TOPIC_ASSETS = [
    {"code": "field_open_ruq", "name": "右上腹开腹术野", "asset_type": "item", "category": "surgical_field", "transparent": False,
     "tags": ["size:medium"],
     "locked_appearance": "右上腹反 L 形开腹切口，周围绿色手术铺巾，肝拉钩牵开腹壁，可见肝脏表面",
     "correctness_notes": "切口位于右上腹（肋缘下），而不是腹部正中下方\n术野开放可见，而不是被铺巾完全覆盖",
     "variants": [
         {"label": "oozing", "name": "右上腹开腹术野 · 创面渗血", "instruction": "肝断面弥漫渗血，术野内有纱布压迫，吸引器在吸血",
          "correctness_notes": "渗血为创面弥漫渗出，而不是喷射状大血管出血"},
     ]},
    _item("liver_retractor", "肝拉钩", "surgical_instrument", "不锈钢深部拉钩，宽叶片，用于牵开肋缘和肝脏", "small"),
    _item("ultrasonic_scalpel", "超声刀", "surgical_instrument", "白色手柄超声刀，细长刀杆，连接线缆", "small"),
    _item("cell_saver", "自体血回收机", "blood_product", "落地式自体血回收机，透明离心杯、收集罐（内有少量血性液体）和管路，屏幕黑屏", "large"),
]

TOPIC_KIT = [
    "anesthesia_machine", "patient_monitor", "ecg_electrodes", "nibp_cuff", "spo2_probe", "art_line_kit",
    "video_laryngoscope", "ett", "hme_filter", "breathing_circuit", "iv_stand", "three_way_stopcock",
    "face_mask", "bite_block", "catheter_mount", "reservoir_bag", "forced_air_warmer",
    "syringe_propofol", "syringe_tray", "fluid_warmer", "hemostat", "gauze", "suction", "field_open_ruq",
    "liver_retractor", "ultrasonic_scalpel", "suction_canister_blood", "blood_bag", "plasma_bag", "blood_warmer",
]

# Defaults per scene_key, used when a case card does not describe a shot itself.
STEP_TEMPLATE = {
    "_default": {"variants": 2, "must_not": ["多余的手", "可读的监护数字"]},
    "ward": {"style_preset": "preop_ward", "location": "ward_standard", "camera": "ward_bedside",
             "characters": [{"role": "patient", "pose": "ward_awake"}, {"role": "anesthesiologist", "pose": "chart", "action": "站在床尾一侧拿着病历夹准备访视"}]},
    "preparation": {"style_preset": "intraop_or", "location": "or_standard", "scene_state": "empty", "camera": "or_wide",
                    "characters": [], "items": ["anesthesia_machine"]},
    "office": {"style_preset": "office_discussion", "location": "anes_office", "camera": "office_table",
               "characters": [{"role": "anesthesiologist", "pose": "talking"}, {"role": "surgeon_main", "pose": "talking"}]},
    "entry": {"style_preset": "intraop_or", "location": "or_standard", "scene_state": "ready", "camera": "or_head_pov",
              "characters": [{"role": "patient", "pose": "or_monitored"}, {"role": "circulating_nurse", "pose": "chart", "action": "核对患者腕带"},
                             {"role": "surgeon_main", "pose": "standing"}, {"role": "anesthesiologist", "visible": "hands_only"}],
              "items": ["patient_monitor"]},
    "induction": {"style_preset": "intraop_or", "location": "or_standard", "scene_state": "ready", "camera": "or_head_pov",
                  "characters": [{"role": "patient", "pose": "or_intubated"}, {"role": "circulating_nurse", "pose": "standing", "action": "在旁协助"},
                                 {"role": "anesthesiologist", "visible": "hands_only"}],
                  "items": ["ett", "bite_block", "catheter_mount", "hme_filter", "breathing_circuit"]},
    "surgery": {"style_preset": "intraop_or", "location": "or_standard", "scene_state": "in_surgery", "camera": "or_wide",
                "characters": [{"role": "patient", "pose": "or_draped"}, {"role": "surgeon_main", "pose": "operating"},
                               {"role": "surgeon_assist", "pose": "operating"}, {"role": "scrub_nurse", "pose": "operating"},
                               {"role": "anesthesiologist", "pose": "seated"}],
                "items": ["field_open_ruq", "liver_retractor"], "must_show": ["右上腹开放术野"]},
    "bloodloss": {"style_preset": "intraop_crisis", "location": "or_standard", "scene_state": "in_surgery", "camera": "or_head_pov",
                  "characters": [{"role": "patient", "pose": "or_draped"}, {"role": "surgeon_main", "pose": "operating", "action": "用纱布压迫止血"},
                                 {"role": "anesthesiologist", "visible": "hands_only"}],
                  "items": ["field_open_ruq@oozing", "gauze", "suction_canister_blood"], "must_show": ["右上腹开放术野与渗血创面"]},
    "shock": {"style_preset": "intraop_crisis", "location": "or_standard", "scene_state": "in_surgery", "camera": "or_head_pov",
              "characters": [{"role": "patient", "pose": "or_draped"}, {"role": "surgeon_main", "pose": "operating"},
                             {"role": "scrub_nurse", "pose": "operating"}, {"role": "anesthesiologist", "visible": "hands_only"}],
              "items": ["field_open_ruq@oozing", "gauze_bloody_pile", "blood_bag"], "must_show": ["右上腹开放术野与弥漫渗血"]},
    "icu": {"style_preset": "postop_icu", "location": "icu_bed", "camera": "icu_bedside",
            "characters": [{"role": "patient", "pose": "icu_intubated"}],
            "items": ["icu_ventilator", "infusion_pump"]},
    "_keywords": {
        "血气": {"items": ["blood_gas_syringe"]},
        "输血": {"items": ["blood_bag"]},
        "自体血": {"items": ["cell_saver"]},
        "喉镜": {"items": ["video_laryngoscope"]},
        "面罩": {"items": ["face_mask"]},
        "预给氧": {"items": ["face_mask", "reservoir_bag"]},
        "喉罩": {"items": ["lma"]},
        "保温": {"items": ["forced_air_warmer"]},
        "体温": {"items": ["forced_air_warmer"]},
        "超声": {"items": ["ultrasound_machine"]},
    },
    "_case_assets": [
        {
            "code": "patient", "name": "患者", "asset_type": "character", "category": "patient",
            "locked_appearance": "虚构的中国男性患者（{patient}），体形消瘦，短发灰白，面容憔悴",
            "variants": [
                {"label": "ward_awake", "name": "患者 · 病房清醒", "instruction": "穿蓝白条纹病号服半卧在病床上，清醒、神情平静"},
                {"label": "or_awake", "name": "患者 · 入室清醒", "instruction": "戴蓝色手术帽，穿病号服平卧于手术床，清醒"},
                {"label": "or_intubated", "name": "患者 · 已插管", "instruction": "戴蓝色手术帽平卧，全麻已插管，自然闭眼", "correctness_notes": ETT_NOTES},
                {"label": "icu_intubated", "name": "患者 · ICU 带管", "instruction": "ICU 病床上平卧，带气管导管接呼吸机", "correctness_notes": ETT_NOTES},
            ],
        }
    ],
}

DEFAULT_CASTING = {
    "anesthesiologist": "actor_zhang_wei",
    "surgeon_main": "actor_wang_jian",
    "surgeon_assist": "actor_li_ming",
    "scrub_nurse": "actor_liu_fang",
    "circulating_nurse": "actor_chen_jing",
    "icu_doctor": "actor_sun_lei",
    "icu_nurse": "actor_wu_ting",
    "patient": "patient",
}
