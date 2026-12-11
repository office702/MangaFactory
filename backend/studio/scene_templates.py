"""Common scenes (通识场景) shared by every case, and the patient states they put the patient in.

Source: 《节点与场景匹配表（肝内胆管结石伴胆管炎）》 general sheet (reviewed with Dr. Gao Fei, 2026-12-10)
plus the game's 通用提示词. A template fixes everything that must stay stable across cases: who is on
stage (as roles, cast per case), poses / attire, location, camera, required items, must_show / must_not.
The LLM only chooses a template per question and writes the one-line action inside it; it can neither
add people nor objects that are not in the library (see services/intake.py).

Pose strings may list fallbacks best-first: "coat_talking|talking" means white coat over scrubs when the
cast actor has that variant, else the scrubs pose.
"""
from __future__ import annotations

# ---------- standard patient states (variants of a pool patient, made on first use) ----------
PATIENT_STATES = {
    "ward_awake": {
        "name": "病房清醒",
        "description": "穿蓝白条纹病号服半卧在病床上，清醒、神情平静，盖浅色被单",
    },
    "or_awake": {
        "name": "入室清醒",
        "description": "戴蓝色一次性手术帽、穿蓝白条纹病号服平躺于手术床，清醒，盖浅色被单，口鼻无遮挡，身上没有连接导线",
        "correctness_notes": "身上没有任何导线、电极片或袖带",
    },
    "or_monitored": {
        "name": "入室已接监护",
        "description": "同入室清醒，胸前贴心电电极片，上臂绑无创血压袖带，手指夹血氧探头，手臂外展有静脉通路",
    },
    "or_mask": {
        "name": "面罩给氧",
        "description": "戴蓝色手术帽平躺，已接监护，水滴形透明麻醉面罩罩住口鼻，眼睛半闭",
        "correctness_notes": "面罩窄端朝鼻梁，完全罩住口鼻",
    },
    "or_induction": {
        "name": "诱导中",
        "description": "戴蓝色手术帽平躺，已接监护，眼睛半闭，口鼻无遮挡，手臂外展有静脉通路",
    },
    "or_intubated": {
        "name": "已插管（未铺巾）",
        "description": "全麻已经口插管，自然闭眼，戴蓝色手术帽，尚未铺巾，已接监护",
        "correctness_notes": (
            "一根细的透明经口气管导管从患者画面右侧口角引出，而不是从门牙正中伸出\n"
            "白色胶布横贴双颊固定导管，导管旁有一次性白色牙垫\n"
            "导管口端接可伸缩波纹延长管、人工鼻（湿热交换过滤器），再接透明波纹呼吸回路\n"
            "患者自然闭眼，眼部不贴护眼贴、不覆盖蓝色或绿色物品"
        ),
    },
    "or_draped": {
        "name": "已插管已铺巾",
        "description": "全麻插管状态，身体被绿色手术铺巾覆盖，只露出头面部、气管导管和术野开口，手臂外展固定在托手板上",
        "correctness_notes": "气管导管从右侧口角引出，白色胶布横贴双颊",
    },
    "pacu_mask": {
        "name": "复苏室已拔管",
        "description": "复苏室病床上平卧，已拔除气管导管，面罩吸氧，意识逐渐恢复，盖浅色被单，已接监护",
    },
    "icu_intubated": {
        "name": "ICU 带管",
        "description": "ICU 病床上平卧，带气管导管接呼吸机，镇静状态，面色苍白，已接监护，身上有手术敷料和引流管",
        "correctness_notes": "气管导管从口角引出并固定",
    },
    "ward_postop": {
        "name": "术后病房",
        "description": "术后回到普通病房，半卧在病床上，清醒、略显虚弱，穿蓝白条纹病号服，盖浅色被单，手背有静脉留置针",
    },
}

# Phase → folder prefix used for target_dir.
PHASE_DIR = {"术前": "1-术前", "术中": "2-术中", "术后": "3-术后"}

OR_MASK_NOTE = "手术室口罩统一为绑带式（系带绕到脑后），不是挂耳式"

# ---------- scene templates ----------
SCENE_TEMPLATES: dict[str, dict] = {
    # —— 术前 ——
    "ward_visit": {
        "name": "术前床旁访视", "phase": "术前", "aliases": ["访视", "床旁", "术前访视", "病房", "问诊"],
        "summary": "普通病房，患者躺在病床上，主麻医生站在床旁与患者交流、进行麻醉访视",
        "style": "preop_ward", "location": "ward_standard", "camera": "ward_bedside",
        "cast": [
            {"role": "patient", "pose": "ward_awake"},
            {"role": "anesthesiologist", "pose": "coat_chart|chart", "action": "站在床旁拿着病历夹与患者交流"},
        ],
        "items": ["clipboard"],
        "action": "主麻医生站在病床旁，拿着病历夹与清醒的患者交流，进行术前麻醉访视",
        "must_show": ["医生穿洗手衣外搭白大褂，戴帽子和口罩"],
        "must_not": ["手术室元素"],
        "triggers": {
            "family_present": {"label": "家属在场", "cast": [{"role": "family", "pose": "standing", "action": "站在床尾关切地看着"}]},
            "monitored": {"label": "访视时已接监护", "items": ["patient_monitor"]},
        },
    },
    "history_review": {
        "name": "病史与资料回顾", "phase": "术前", "aliases": ["病史", "既往", "影像", "检验", "化验", "心电", "诊断", "资料", "报告", "检查"],
        "summary": "医生办公室，主麻医生在电脑屏前翻阅病历、影像或检验报告（屏幕内容另行叠加）",
        "style": "office_discussion", "location": "anes_office", "camera": "office_table",
        "cast": [{"role": "anesthesiologist", "pose": "coat_chart|chart", "action": "看着电脑屏幕翻阅病历和检查报告"}],
        "items": ["ct_monitor", "clipboard", "lab_reports"],
        "action": "主麻医生在办公桌前对照电脑屏幕翻阅患者病历、影像和检验报告",
        "must_show": ["屏幕画面模糊或背对镜头"],
        "must_not": ["屏幕或纸面上出现可读的姓名、住院号、医院名称"],
    },
    "mdt": {
        "name": "多学科会诊（MDT）", "phase": "术前", "aliases": ["MDT", "会诊", "多学科"],
        "summary": "医生办公室，多学科医生对着投影讨论病例，包含主麻医生",
        "style": "office_discussion", "location": "anes_office", "camera": "office_table",
        "cast": [
            {"role": "anesthesiologist", "pose": "coat_talking|talking", "action": "参与讨论"},
            {"role": "surgeon_main", "pose": "talking", "action": "指着影像讲解病情"},
            {"role": "icu_doctor", "pose": "standing", "action": "在旁倾听"},
        ],
        "items": ["ct_monitor", "clipboard"],
        "action": "多学科医生围在桌边对着投影的影像讨论病例，主麻医生参与讨论",
        "must_show": ["人物集中在画面左侧和中部"],
        "must_not": ["投影上出现可读文字"],
    },
    "preop_discussion": {
        "name": "术前讨论与麻醉方案", "phase": "术前", "aliases": ["术前讨论", "麻醉方案", "麻醉方式", "管理要点", "方案"],
        "summary": "麻醉科办公室，主麻医生主导讨论麻醉方案，外科医生和护士参与",
        "style": "office_discussion", "location": "anes_office", "camera": "office_table",
        "cast": [
            {"role": "anesthesiologist", "pose": "coat_talking|talking", "action": "主导讲解麻醉方案"},
            {"role": "surgeon_main", "pose": "talking", "action": "指着影像讨论"},
            {"role": "circulating_nurse", "pose": "standing", "action": "在旁倾听"},
        ],
        "items": ["ct_monitor", "clipboard"],
        "action": "麻醉科办公室里主麻医生主导术前讨论，结合病例资料与外科医生、护士讨论麻醉方案和应急预案",
        "must_show": ["人物集中在画面左侧和中部，右侧三分之一为安静的墙面"],
        "must_not": ["投影上出现可读文字"],
    },
    "or_preparation": {
        "name": "麻醉前准备", "phase": "术前", "aliases": ["麻醉前准备", "准备", "设备检查", "物品准备"],
        "summary": "手术室麻醉工作区，麻醉医生检查麻醉机和呼吸回路，准备药品和监测设备（无患者）",
        "style": "intraop_or", "location": "or_standard", "scene_state": "empty", "camera": "or_mid",
        "cast": [{"role": "anesthesiologist", "pose": "operating", "action": "检查麻醉机和呼吸回路"}],
        "items": ["anesthesia_machine", "breathing_circuit", "syringe_tray"],
        "action": "手术室麻醉工作区，麻醉医生在麻醉机旁检查呼吸回路、整理药品和监测设备，手术床上没有患者",
        "must_show": ["手术床上没有患者"],
        "must_not": [],
    },
    # —— 术中 ——
    "or_entry_check": {
        "name": "入室与第一次三方核查", "phase": "术中", "aliases": ["入室", "三方核查", "核对", "核查"],
        "summary": "手术室，患者入室平卧于手术床，外科医生、麻醉医生和巡回护士到场核查",
        "style": "intraop_or", "location": "or_standard", "scene_state": "ready", "camera": "or_wide_door",
        "cast": [
            {"role": "patient", "pose": "or_awake"},
            {"role": "circulating_nurse", "pose": "chart", "action": "核对患者腕带"},
            {"role": "surgeon_main", "pose": "chart", "action": "拿着手术知情同意单"},
            {"role": "anesthesiologist", "pose": "standing", "action": "站在床头一侧参与核对"},
        ],
        "items": ["anesthesia_machine", "consent_form"],
        "action": "患者清醒平躺在手术床上，巡回护士核对腕带，外科医生拿着知情同意单，麻醉医生站在床头一侧参与三方核查",
        "must_show": ["外科医生和麻醉医生均穿短袖洗手衣，佩戴绑带式口罩"],
        "must_not": ["无菌手术衣"],
        "notes": [OR_MASK_NOTE],
        "triggers": {"monitored": {"label": "已接监护", "patient_state": "or_monitored", "items": ["patient_monitor"]}},
    },
    "or_monitoring": {
        "name": "连接入室监护", "phase": "术中", "aliases": ["监护", "心电", "血氧", "血压", "监测"],
        "summary": "手术室，护士和麻醉医生为清醒患者连接心电、血压、血氧监护",
        "style": "intraop_or", "location": "or_standard", "scene_state": "ready", "camera": "or_head_side",
        "cast": [
            {"role": "patient", "pose": "or_monitored"},
            {"role": "anesthesiologist", "pose": "operating", "action": "为患者连接监护导线"},
            {"role": "circulating_nurse", "pose": "standing", "action": "在旁协助"},
        ],
        "items": ["patient_monitor", "ecg_electrodes", "nibp_cuff", "spo2_probe"],
        "action": "麻醉医生在床旁为清醒平躺的患者连接心电电极、无创血压袖带和血氧探头，护士在旁协助",
        "must_show": [], "must_not": ["监护屏上出现可读数字"],
        "notes": ["区分无创血压袖带和有创动脉测压管路"],
        "triggers": {"art_line": {"label": "已建立有创测压", "items": ["art_line_kit"]}},
    },
    "lines_bloodgas": {
        "name": "置管与首次血气", "phase": "术中", "aliases": ["置管", "穿刺", "动脉", "中心静脉", "深静脉", "血气"],
        "summary": "手术室，麻醉医生进行动脉/中心静脉置管或抽取血气",
        "style": "intraop_or", "location": "or_standard", "scene_state": "ready", "camera": "or_head_side",
        "cast": [
            {"role": "patient", "pose": "or_monitored"},
            {"role": "anesthesiologist", "pose": "operating", "action": "在患者床旁进行穿刺置管"},
        ],
        "items": ["art_line_kit", "ultrasound_machine", "blood_gas_syringe"],
        "action": "麻醉医生在床旁超声引导下为患者进行穿刺置管，随后用血气针抽取动脉血",
        "must_show": ["置管部位和侧别与病历记录一致"],
        "must_not": [],
    },
    "mask_preox": {
        "name": "面罩给氧", "phase": "术中", "aliases": ["面罩", "预给氧", "给氧", "诱导", "诱导用药"],
        "summary": "手术室，麻醉医生在患者头侧扣持面罩，护士在旁协助",
        "style": "intraop_or", "location": "or_standard", "scene_state": "ready", "camera": "or_head_side",
        "cast": [
            {"role": "patient", "pose": "or_mask"},
            {"role": "anesthesiologist", "pose": "operating", "action": "在患者头侧双手扣持面罩"},
            {"role": "circulating_nurse", "pose": "standing", "action": "在旁协助"},
        ],
        "items": ["face_mask", "breathing_circuit", "reservoir_bag", "anesthesia_machine"],
        "action": "麻醉医生在患者头侧扣持麻醉面罩给氧，护士在旁协助",
        "must_show": ["双支呼吸回路及汇合接口通向麻醉机", "水滴形面罩窄端朝鼻梁，罩住口鼻"],
        "must_not": [],
    },
    "intubation": {
        "name": "气管插管", "phase": "术中", "aliases": ["插管", "气管插管", "喉镜", "气道"],
        "summary": "手术室，麻醉医生在患者头侧用可视喉镜进行气管插管",
        "style": "intraop_or", "location": "or_standard", "scene_state": "ready", "camera": "or_head_side",
        "cast": [
            {"role": "patient", "pose": "or_induction"},
            {"role": "anesthesiologist", "pose": "operating", "action": "在患者头侧左手持可视喉镜、右手送入气管导管"},
            {"role": "circulating_nurse", "pose": "standing", "action": "在旁递送导管"},
        ],
        "items": ["video_laryngoscope", "ett"],
        "action": "麻醉医生在患者头侧左手持可视喉镜、右手送入气管导管，患者头部后仰、闭眼",
        "must_show": ["可视喉镜屏幕朝向操作者", "气管导管呈自然弧度"],
        "must_not": [],
    },
    "ventilation": {
        "name": "接机通气与麻醉维持", "phase": "术中", "aliases": ["通气", "维持", "机械通气", "麻醉维持", "呼吸机"],
        "summary": "手术室，气管导管已接呼吸回路，麻醉工作区可见麻醉机、药品车和微量泵",
        "style": "intraop_or", "location": "or_standard", "scene_state": "ready", "camera": "or_head_high",
        "cast": [
            {"role": "patient", "pose": "or_intubated"},
            {"role": "anesthesiologist", "pose": "seated", "action": "坐在麻醉机旁记录"},
        ],
        "items": ["anesthesia_machine", "ett", "bite_block", "hme_filter", "catheter_mount", "breathing_circuit", "syringe_pump"],
        "action": "患者已插管接机械通气，麻醉医生在麻醉机旁观察并记录，输液架旁有微量泵",
        "must_show": ["一次性白色牙垫在口部，人工鼻在回路上"],
        "must_not": [],
    },
    "pre_incision_check": {
        "name": "切皮前第二次三方核查", "phase": "术中", "aliases": ["切皮前", "第二次核查", "手术开始前"],
        "summary": "手术室，患者已插管铺巾，手术开始前三方再次核查",
        "style": "intraop_or", "location": "or_standard", "scene_state": "ready", "camera": "or_wide",
        "cast": [
            {"role": "patient", "pose": "or_draped"},
            {"role": "circulating_nurse", "pose": "chart", "action": "手持核查单"},
            {"role": "surgeon_main", "pose": "standing", "action": "穿无菌手术衣站在手术台旁"},
            {"role": "anesthesiologist", "pose": "standing", "action": "站在床头参与核查"},
        ],
        "items": ["anesthesia_machine", "patient_monitor"],
        "action": "患者已插管铺巾，切皮前巡回护士手持核查单与外科医生、麻醉医生进行第二次三方核查",
        "must_show": [], "must_not": [],
    },
    "surgery_ongoing": {
        "name": "手术进行中", "phase": "术中", "aliases": ["手术进行", "开腹", "术野", "手术中", "切口"],
        "summary": "手术进行中，无菌台上人员穿长袖手术衣，拿记录单的护士在台下与无菌区保持距离",
        "style": "intraop_or", "location": "or_standard", "scene_state": "in_surgery", "camera": "or_wide",
        "cast": [
            {"role": "patient", "pose": "or_draped"},
            {"role": "surgeon_main", "pose": "operating", "action": "在术野主刀操作"},
            {"role": "surgeon_assist", "pose": "operating", "action": "协助暴露术野"},
            {"role": "scrub_nurse", "pose": "operating", "action": "在器械台旁传递器械"},
            {"role": "anesthesiologist", "pose": "seated", "action": "在床头麻醉区观察监护"},
        ],
        "items": ["anesthesia_machine", "patient_monitor"],
        "action": "手术进行中，外科医生在术野操作，器械护士传递器械，麻醉医生在床头麻醉区观察",
        "must_show": ["无菌台上人员穿长袖手术衣", "拿记录单的护士站在台下，与无菌区保持距离"],
        "must_not": ["台上人员露出手腕或穿短袖"],
        "notes": ["手部入镜时无菌手套与长袖手术衣袖口衔接"],
    },
    "bleeding_hypotension": {
        "name": "术中失血与低血压", "phase": "术中", "aliases": ["出血", "失血", "低血压", "休克", "循环"],
        "summary": "同一术野，可见吸引瓶血性液面和血染纱布，麻醉医生紧急处理",
        "style": "intraop_crisis", "location": "or_standard", "scene_state": "in_surgery", "camera": "or_head_high",
        "cast": [
            {"role": "patient", "pose": "or_draped"},
            {"role": "anesthesiologist", "pose": "operating", "action": "在麻醉机旁紧急调整用药"},
            {"role": "surgeon_main", "pose": "operating", "action": "在术野压迫止血"},
        ],
        "items": ["suction_canister_blood", "gauze_bloody_pile", "patient_monitor", "syringe_pump"],
        "action": "术中出血，吸引瓶中有血性液体，纱布血染，麻醉医生在麻醉机旁紧急处理低血压",
        "must_show": ["吸引瓶血性液面与出血程度一致"],
        "must_not": ["红色报警滤镜"],
    },
    "transfusion": {
        "name": "开始输血", "phase": "术中", "aliases": ["输血", "血制品", "红细胞", "血浆", "回收", "自体血"],
        "summary": "手术室延续术野和监护，麻醉医生核对血袋并开始输血",
        "style": "intraop_or", "location": "or_standard", "scene_state": "in_surgery", "camera": "or_head_side",
        "cast": [
            {"role": "patient", "pose": "or_draped"},
            {"role": "anesthesiologist", "pose": "chart", "action": "与巡回护士核对血袋"},
            {"role": "circulating_nurse", "pose": "chart", "action": "手持输血单核对"},
        ],
        "items": ["blood_bag", "transfusion_form", "blood_warmer", "iv_stand"],
        "action": "麻醉医生与巡回护士双人核对血袋和输血单，经加温装置开始输血",
        "must_show": ["血液成分与输血记录一致"],
        "must_not": [],
        "triggers": {
            "plasma": {"label": "输注血浆", "items": ["plasma_bag"]},
            "cell_saver": {"label": "血液回收", "items": ["cell_saver"]},
        },
    },
    "end_check": {
        "name": "术毕核查与出入量", "phase": "术中", "aliases": ["术毕", "手术结束", "出入量", "关腹", "第三次"],
        "summary": "手术结束，第三次三方核查及出入量汇总",
        "style": "intraop_or", "location": "or_standard", "scene_state": "in_surgery", "camera": "or_wide",
        "cast": [
            {"role": "patient", "pose": "or_draped"},
            {"role": "circulating_nurse", "pose": "chart", "action": "手持核查单清点"},
            {"role": "anesthesiologist", "pose": "chart", "action": "汇总出入量"},
            {"role": "surgeon_main", "pose": "standing", "action": "参与核查"},
        ],
        "items": ["anesthesia_machine", "clipboard"],
        "action": "手术结束，巡回护士手持核查单与外科医生、麻醉医生进行第三次三方核查，麻醉医生汇总出入量",
        "must_show": [], "must_not": [],
    },
    # —— 术后 ——
    "pacu_handover": {
        "name": "PACU 交接与复苏", "phase": "术后", "aliases": ["PACU", "复苏", "苏醒", "拔管"],
        "summary": "复苏室床旁交接，患者已拔管面罩吸氧（仅在气道状态匹配时使用）",
        "style": "postop_icu", "location": "icu_bed", "camera": "icu_bedside",
        "cast": [
            {"role": "patient", "pose": "pacu_mask"},
            {"role": "anesthesiologist", "pose": "talking", "action": "向复苏室护士交接"},
            {"role": "icu_nurse", "pose": "chart", "action": "记录交接内容"},
        ],
        "items": ["patient_monitor"],
        "action": "复苏室床旁，麻醉医生向护士交接患者情况，患者已拔管面罩吸氧",
        "must_show": [], "must_not": [],
    },
    "icu_handover": {
        "name": "SICU 床旁交接与抢救", "phase": "术后", "aliases": ["ICU", "SICU", "转入", "交接", "抢救", "危急值"],
        "summary": "SICU 床旁，患者带管接呼吸机，麻醉医生与 ICU 医护交接",
        "style": "postop_icu", "location": "icu_bed", "camera": "icu_bedside",
        "cast": [
            {"role": "patient", "pose": "icu_intubated"},
            {"role": "anesthesiologist", "pose": "talking", "action": "向 ICU 医生交接术中情况"},
            {"role": "icu_doctor", "pose": "talking", "action": "听取交接"},
            {"role": "icu_nurse", "pose": "chart", "action": "调整输液泵并记录"},
        ],
        "items": ["icu_ventilator", "patient_monitor", "infusion_pump"],
        "action": "SICU 床旁，麻醉医生向 ICU 医生交接术中情况，ICU 护士调整输液泵，患者带管接呼吸机",
        "must_show": ["床旁显示当前已连接的监护项目"],
        "must_not": [],
        "triggers": {"rescue": {"label": "抢救", "items": ["crash_cart", "defibrillator"]}},
    },
    "postop_ward_visit": {
        "name": "术后病房访视", "phase": "术后", "aliases": ["术后访视", "随访", "术后病房", "出院"],
        "summary": "普通病房床旁，主麻医生进行术后访视",
        "style": "preop_ward", "location": "ward_standard", "camera": "ward_bedside",
        "cast": [
            {"role": "patient", "pose": "ward_postop"},
            {"role": "anesthesiologist", "pose": "coat_talking|talking", "action": "站在床旁询问患者术后恢复情况"},
        ],
        "items": ["clipboard", "iv_stand"],
        "action": "主麻医生在病床旁进行术后访视，询问患者疼痛和恢复情况",
        "must_show": ["医生穿洗手衣外搭白大褂"],
        "must_not": ["手术室元素"],
        "triggers": {"family_present": {"label": "家属在场", "cast": [{"role": "family", "pose": "standing", "action": "站在床尾"}]}},
    },
}

# When nothing fits, each phase falls back to its most generic scene.
PHASE_DEFAULT = {"术前": "ward_visit", "术中": "surgery_ongoing", "术后": "icu_handover"}

# Everything an anesthesiologist template may need, in the order poses are tried.
STAFF_POSES = ["standing", "operating", "seated", "chart", "talking", "coat_standing", "coat_talking", "coat_chart"]


def catalog_text() -> str:
    """Compact template list for the planner LLM."""
    lines = []
    for key, t in SCENE_TEMPLATES.items():
        roles = "、".join(c["role"] for c in t["cast"])
        trig = "；可选触发：" + "、".join(f"{k}={v['label']}" for k, v in t.get("triggers", {}).items()) if t.get("triggers") else ""
        lines.append(f"- {key}（{t['phase']}·{t['name']}）：{t['summary']}。角色：{roles or '无'}{trig}")
    return "\n".join(lines)
