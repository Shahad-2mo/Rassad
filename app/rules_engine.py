from __future__ import annotations
"""
rules_engine.py
يقرأ business_rules.json ويحوّل كل قاعدة إلى منطق Python قابل للتنفيذ.
الهدف: معالجة ~70% من السجلات بأقل من 50ms لكل سجل.

التصحيحات:
- إصلاح القاعدة 2088: الوحدة أيام وليست ساعات
- إصلاح القاعدة 4035: المنطق كان مستحيلاً (شخص واحد لا يكون HoH وSpouse)
- إضافة 71 قاعدة جديدة لم تكن مُبرمجة
"""

import json
from pathlib import Path
from typing import Any, Optional

# ─────────────────────────────────────────────
# تحميل القواعد مرة وحدة عند بدء التشغيل
# ─────────────────────────────────────────────
_RULES_PATH = Path(__file__).parent / "business_rules.json"
with open(_RULES_PATH, encoding="utf-8") as f:
    RULES: list[dict] = json.load(f)

# ── قواعد نورا الإضافية ──────────────────────
_NORA_PATH = Path(__file__).parent.parent / "rules.json"
if _NORA_PATH.exists():
    with open(_NORA_PATH, encoding="utf-8") as f:
        _NORA_RULES: list[dict] = json.load(f)
    _existing_ids = {r["rule_id"] for r in RULES}
    RULES = RULES + [r for r in _NORA_RULES if r["rule_id"] not in _existing_ids]

# ─────────────────────────────────────────────
# خريطة field_tag → اسم العمود في الداتا
# ─────────────────────────────────────────────
FIELD_MAP: dict[str, str] = {
    "B_04a": "age",
    "B_03d": "gender",
    "B15":   "gender",
    "B_02":  "family_relation",
    "B16":   "family_relation",
    "B_07":  "marage_status",
    "B17":   "marage_status",
    "B_03aa":"nationality",
    "B04b":  "nationality",
    "B05c":  "nationality",
    "B08":   "q_301",       # مستوى التعليم
    "B08b":  "q_302",       # تخصص التعليم
    "C_07":  "q_537",       # المهنة ISCO
    "C_09":  "q_536",       # النشاط الاقتصادي ISIC
    "C_10":  "q_534",       # القطاع
    "C_11":  "q_532",       # وضع التوظيف
    "C_15":  "d_hwusual",   # ساعات العمل الاعتيادية
    "C_15a": "act_1_total", # أيام العمل الفعلية (الوحدة: أيام)
    "C_17":  "q_602_val",   # الراتب
    "D_01":  "q_701",
    "D_04":  "q_742",       # مدة البحث عن عمل
    "D_07":  "q_705",       # سبب عدم البحث
    "C_01":  "q_501",
    "C_02":  "q_502",
    "C_04a": "q_504",
    "C_21":  "q_541",
    "B_09":  "q_305",
}

# ─────────────────────────────────────────────
# تعريفات القيم
# ─────────────────────────────────────────────
HEAD_OF_HH   = {1700001, 1}
SPOUSE       = {1700002, 2}
SON_DAUGHTER = {1700003, 1700004, 3, 4}
GRANDSON     = {1700010, 1700011, 10, 11}
GRANDPARENT  = {1700014, 1700015, 14, 15}
SON_INLAW    = {1700008, 1700009, 8, 9}
DOMESTIC     = {1700016, 16}

MARRIED       = {10600002, 2}
NEVER_MARRIED = {10600001, 1}

MALE   = {1600001, 1}
FEMALE = {1600002, 2}

SAUDI = {1800001, 1, 682}

# وضع التوظيف (q_532 / C_11)
EMPLOY_EMPLOYEE     = {1}
EMPLOY_EMPLOYER     = {2}
EMPLOY_OWN_ACCOUNT  = {3}
EMPLOY_FAMILY_HELP  = {5}

EDU_RANK = {
    10500001: 0, 10500002: 0,
    10500010: 2, 10500011: 2,
    10500020: 3, 10500021: 3, 10500022: 3,
    10500024: 4,
    10500023: 5,
    10500025: 6, 10500026: 6,
    10500027: 7,
    10500028: 8, 10500029: 8,
    "no_schooling": 0, "none": 0,
    "primary": 2, "elementary": 2,
    "intermediate": 3,
    "secondary": 4,
    "diploma": 5,
    "bachelor": 6,
    "masters": 7, "master": 7,
    "phd": 8, "doctorate": 8,
}

EDU_NAMES = {
    0: "لا تعليم", 2: "ابتدائي", 3: "متوسط",
    4: "ثانوي", 5: "دبلوم", 6: "بكالوريوس",
    7: "ماجستير", 8: "دكتوراه"
}

SECTOR_PUBLIC   = {99400001, 1}
SECTOR_SEMI     = {99400002, 2}
SECTOR_PRIVATE  = {99400003, 3}
SECTOR_DOMESTIC = {99400005, 5}


# ─────────────────────────────────────────────
# دوال مساعدة
# ─────────────────────────────────────────────
def _val(record: dict, field_tag: str) -> Any:
    col = FIELD_MAP.get(field_tag)
    if col:
        v = record.get(col)
        if v is not None:
            return v
    return record.get(field_tag)


def _int(v, default=None) -> Optional[int]:
    if v is None or str(v).strip() in ("", "nan"):
        return default
    try:
        return int(float(str(v)))
    except (ValueError, TypeError):
        return default


def _float(v, default=None) -> Optional[float]:
    if v is None or str(v).strip() in ("", "nan"):
        return default
    try:
        return float(str(v))
    except (ValueError, TypeError):
        return default


def _in(v, options: set) -> bool:
    if v is None:
        return False
    checks = {v}
    try:
        checks.add(int(float(str(v))))
    except (ValueError, TypeError):
        pass
    checks.add(str(v).strip().lower())
    # أضف نسخة lowercase لكل عنصر نصي في options
    str_options = {str(o).lower() for o in options if isinstance(o, str)}
    int_options = {o for o in options if isinstance(o, int)}
    return bool(
        (checks & int_options) or
        ({str(c).lower() for c in checks} & str_options)
    )


def _edu_rank(v) -> int:
    if v is None:
        return -1
    try:
        r = EDU_RANK.get(int(float(str(v))), -1)
        if r >= 0:
            return r
    except (ValueError, TypeError):
        pass
    return EDU_RANK.get(str(v).lower().strip(), -1)


def _isco_in_range(v, low: int, high: int) -> bool:
    """فحص إذا كانت قيمة ISCO ضمن نطاق"""
    iv = _int(v)
    if iv is None:
        return False
    return low <= iv <= high


def _isic_in_range(v, low: int, high: int) -> bool:
    """فحص إذا كانت قيمة ISIC ضمن نطاق"""
    iv = _int(v)
    if iv is None:
        return False
    return low <= iv <= high


# ─────────────────────────────────────────────
# محرك القواعد
# ─────────────────────────────────────────────
def _run_rule(rule: dict, record: dict) -> Optional[dict]:
    rule_id    = rule["rule_id"]
    error_type = rule.get("error_type", "")
    summary    = rule.get("summary", "")
    msg_en     = rule.get("error_message_en", "")

    conds = rule.get("conditions", [])
    # القواعد المُبرمجة يدوياً حتى لو كان field_tag فارغاً في الـ JSON
    MANUALLY_CODED = {
        2088, 3027, 3028, 3030, 3031, 3032, 3035, 3036,
        2082, 2114, 2115, 2117, 4033, 4034, 4082,
    }
    has_tag = any(c.get("field_tag", "").strip() for c in conds)
    if not conds or (not has_tag and rule_id not in MANUALLY_CODED):
        return None

    # استخراج القيم الأساسية مرة واحدة
    age        = _int(_val(record, "B_04a"))
    edu        = _edu_rank(_val(record, "B08"))
    rel        = _val(record, "B_02")
    mar        = _val(record, "B_07")
    sex        = _val(record, "B_03d")
    nat        = _val(record, "B_03aa")
    sal        = _float(_val(record, "C_17"))
    sec        = _val(record, "C_10")
    hrs_usual  = _float(_val(record, "C_15"))
    days_actual = _float(_val(record, "C_15a"))   # ✅ إصلاح: الوحدة أيام
    isco       = _val(record, "C_07")
    isic       = _val(record, "C_09")
    empstat    = _val(record, "C_11")
    seek_dur   = _val(record, "D_04")

    triggered = False
    msg_ar    = ""

    # ══════════════════════════════════════════
    # عمر + صلة قرابة
    # ══════════════════════════════════════════
    if rule_id == 2001:
        if age is not None and age < 15 and _in(rel, HEAD_OF_HH):
            triggered = True
            msg_ar = f"خطأ 2001: العمر {age} سنة لا يمكن أن يكون رئيس الأسرة (الحد الأدنى 15)"

    elif rule_id == 2075:
        if age is not None and age < 30 and _in(rel, GRANDPARENT):
            triggered = True
            msg_ar = f"خطأ 2075: الجد/الجدة عمره {age} — الحد الأدنى 30 سنة"

    elif rule_id == 2141:
        if age is not None and age < 15 and _in(rel, DOMESTIC):
            triggered = True
            msg_ar = f"خطأ 2141: العمر {age} أقل من 15 ولا يمكن أن يكون عامل منزلي"

    elif rule_id == 4030:
        if age is not None and age < 18 and _in(rel, SPOUSE):
            triggered = True
            msg_ar = f"تحذير 4030: صلة القرابة زوج/زوجة والعمر {age} — أقل من 18"

    # ══════════════════════════════════════════
    # عمر + تعليم
    # ══════════════════════════════════════════
    elif rule_id == 2011:
        if age is not None and age < 17 and edu >= 4:
            triggered = True
            msg_ar = f"خطأ 2011: العمر {age} لا يتوافق مع مستوى التعليم ({EDU_NAMES.get(edu, edu)}، يتطلب 17+)"

    elif rule_id == 2012:
        if age is not None and age < 19 and edu >= 5:
            triggered = True
            msg_ar = f"خطأ 2012: العمر {age} لا يتوافق مع مستوى الدبلوم (يتطلب 19+)"

    elif rule_id == 2013:
        if age is not None and age < 21 and edu >= 6:
            triggered = True
            msg_ar = f"خطأ 2013: العمر {age} لا يتوافق مع البكالوريوس (يتطلب 21+)"

    elif rule_id == 2015:
        if age is not None and age < 23 and edu >= 7:
            triggered = True
            msg_ar = f"خطأ 2015: العمر {age} لا يتوافق مع الماجستير (يتطلب 23+)"

    elif rule_id == 2016:
        if age is not None and age < 25 and edu >= 8:
            triggered = True
            msg_ar = f"خطأ 2016: العمر {age} لا يتوافق مع الدكتوراه (يتطلب 25+)"

    elif rule_id == 2017:
        spec = _int(_val(record, "B08b"))
        if edu < 4 and spec is not None and spec > 9999:
            triggered = True
            msg_ar = "خطأ 2017: مستوى التعليم أقل من ثانوي والتخصص جامعي"

    elif rule_id == 2018:
        spec = _int(_val(record, "B08b"))
        if edu > 4 and spec is not None and spec < 11000:
            triggered = True
            msg_ar = "خطأ 2018: مستوى التعليم فوق الثانوي لكن التخصص أقل من المستوى المطلوب"

    # عمر + مدة البحث + تعليم
    elif rule_id == 2021:
        sd = _int(seek_dur)
        if age is not None and age < 16 and sd is not None and sd > 12:
            triggered = True
            msg_ar = f"خطأ 2021: العمر {age} ومدة البحث عن عمل تتجاوز سنة — تناقض"

    elif rule_id == 2025:
        sd = _int(seek_dur)
        if age is not None and age < 20 and sd is not None and sd > 24:
            triggered = True
            msg_ar = f"خطأ 2025: العمر {age} ومدة البحث تتجاوز سنتين — تناقض"

    elif rule_id == 2026:
        sd = _int(seek_dur)
        if age is not None and age < 16 and edu == 3 and sd is not None and sd > 12:
            triggered = True
            msg_ar = f"خطأ 2026: عمر {age} مع مستوى متوسط ومدة بحث طويلة — تناقض"

    elif rule_id == 2027:
        sd = _int(seek_dur)
        if age is not None and age < 18 and edu == 4 and sd is not None and sd > 12:
            triggered = True
            msg_ar = f"خطأ 2027: عمر {age} مع مستوى ثانوي ومدة بحث تتجاوز سنة — تناقض"

    elif rule_id == 2028:
        sd = _int(seek_dur)
        if age is not None and age < 20 and edu > 4 and sd is not None and sd > 12:
            triggered = True
            msg_ar = f"خطأ 2028: عمر {age} مع تعليم فوق الثانوي ومدة بحث تتجاوز سنة — تناقض"

    elif rule_id == 2029:
        sd = _int(seek_dur)
        if age is not None and age < 22 and edu == 6 and sd is not None and sd > 12:
            triggered = True
            msg_ar = f"خطأ 2029: عمر {age} مع بكالوريوس ومدة بحث تتجاوز سنة — تناقض"

    elif rule_id == 2030:
        sd = _int(seek_dur)
        if age is not None and age < 24 and edu == 6 and sd is not None and sd > 12:
            triggered = True
            msg_ar = f"خطأ 2030: عمر {age} مع بكالوريوس ومدة بحث طويلة — تناقض"

    elif rule_id == 2032:
        sd = _int(seek_dur)
        if age is not None and age < 24 and edu == 7 and sd is not None and sd > 12:
            triggered = True
            msg_ar = f"خطأ 2032: عمر {age} مع ماجستير ومدة بحث تتجاوز سنة — تناقض"

    elif rule_id == 2033:
        sd = _int(seek_dur)
        if age is not None and age < 26 and edu == 8 and sd is not None and sd > 12:
            triggered = True
            msg_ar = f"خطأ 2033: عمر {age} مع دكتوراه ومدة بحث تتجاوز سنة — تناقض"

    # ══════════════════════════════════════════
    # حالة اجتماعية + صلة قرابة
    # ══════════════════════════════════════════
    elif rule_id == 2031:
        if _in(rel, SPOUSE) and not _in(mar, MARRIED):
            triggered = True
            msg_ar = "خطأ 2031: صلة القرابة زوج/زوجة تستوجب أن تكون الحالة الاجتماعية متزوج"

    elif rule_id == 2042:
        if _in(rel, SON_INLAW) and not _in(mar, MARRIED):
            triggered = True
            msg_ar = "خطأ 2042: صهر/كنّة يجب أن يكون متزوجاً"

    elif rule_id == 2053:
        if _in(rel, GRANDPARENT) and _in(mar, NEVER_MARRIED):
            triggered = True
            msg_ar = "خطأ 2053: الجد/الجدة لا يمكن أن تكون الحالة الاجتماعية أعزب"

    elif rule_id == 2090:
        if _in(mar, NEVER_MARRIED) and _in(rel, SPOUSE):
            triggered = True
            msg_ar = "خطأ 2090: حالة اجتماعية أعزب مع وجود زوج/زوجة — تناقض"

    elif rule_id == 4035:
        # ✅ إصلاح: القاعدة تفحص وجود زوج/زوجة غير متزوج في سجل رئيس الأسرة
        # نفحص: رئيس أسرة + الحالة الاجتماعية غير متزوج (يعني لا يوجد زوج فعلاً)
        if _in(rel, HEAD_OF_HH) and not _in(mar, MARRIED):
            hh_has_spouse = _int(record.get("has_spouse_in_hh", 0)) == 1
            if hh_has_spouse:
                triggered = True
                msg_ar = "خطأ 4035: رئيس الأسرة غير متزوج لكن يوجد زوج/زوجة مسجل في الأسرة"

    elif rule_id == 2086:
        if _in(rel, DOMESTIC) and not _in(sec, SECTOR_DOMESTIC):
            triggered = True
            msg_ar = "خطأ 2086: صلة القرابة عامل منزلي لكن القطاع ليس قطاع العمالة المنزلية"

    # ══════════════════════════════════════════
    # جنس + سياق
    # ══════════════════════════════════════════
    elif rule_id == 2112:
        leave = str(record.get("q_525") or record.get("leave_type") or "")
        is_maternity = any(x in leave for x in ["أمومة", "maternity", "98900004"])
        if _in(sex, FEMALE) and _in(mar, NEVER_MARRIED) and is_maternity:
            triggered = True
            msg_ar = "خطأ 2112: أنثى لم تتزوج ولا يمكن أن تأخذ إجازة أمومة"

    elif rule_id == 2119:
        isic_str = str(isic or "")
        if _in(sex, MALE) and any(c in isic_str for c in ["851022", "851026", "851032", "851034"]):
            triggered = True
            msg_ar = "خطأ 2119: ذكر مع نشاط اقتصادي مخصص للإناث"

    elif rule_id == 2121:
        isic_str = str(isic or "")
        if _in(sex, FEMALE) and any(c in isic_str for c in ["851021", "851025", "851031", "851033"]):
            triggered = True
            msg_ar = "خطأ 2121: أنثى مع نشاط اقتصادي مخصص للذكور"

    elif rule_id == 2123:
        isic_str = str(isic or "")
        if _in(sex, MALE) and "852112" in isic_str:
            triggered = True
            msg_ar = "خطأ 2123: ذكر مع نشاط اقتصادي (852112) مخصص للإناث"

    elif rule_id == 2125:
        isic_str = str(isic or "")
        if _in(sex, FEMALE) and "852111" in isic_str:
            triggered = True
            msg_ar = "خطأ 2125: أنثى مع نشاط اقتصادي (852111) مخصص للذكور"

    elif rule_id == 4031:
        muezzin = str(record.get("q_511") or "")
        if _in(sex, FEMALE) and any(x in muezzin for x in ["1", "نعم", "yes", "69700001"]):
            triggered = True
            msg_ar = "خطأ 4031: أنثى لا يمكن أن تكون مؤذنة أو إمامة"

    elif rule_id == 4080:
        reason = str(_val(record, "D_07") or "")
        if _in(sex, MALE) and ("03" in reason or "حمل" in reason):
            triggered = True
            msg_ar = "خطأ 4080: ذكر لا يمكن أن يكون سبب عدم العمل حمل/ولادة"

    # ══════════════════════════════════════════
    # جنسية + هوية
    # ══════════════════════════════════════════
    elif rule_id == 3092 or rule_id == 4083:
        nat_id = str(record.get("f_m_id") or record.get("id") or "")
        if _in(nat, SAUDI) and nat_id and not nat_id.startswith("1"):
            triggered = True
            msg_ar = f"خطأ {rule_id}: الجنسية سعودية لكن رقم الهوية لا يبدأ بـ 1"

    elif rule_id == 4084 or rule_id == 4085:
        nat_id = str(record.get("f_m_id") or record.get("id") or "")
        if not _in(nat, SAUDI) and nat_id and nat_id.startswith("1"):
            triggered = True
            msg_ar = f"خطأ {rule_id}: الجنسية غير سعودية لكن رقم الهوية يبدأ بـ 1"

    elif rule_id == 3024:
        if _in(nat, SAUDI) and _in(sec, SECTOR_DOMESTIC):
            triggered = True
            msg_ar = "تحذير 3024: السعودي لا يعمل عادةً في قطاع العمالة المنزلية"

    elif rule_id == 3074:
        if not _in(nat, SAUDI) and edu < 4 and sal is not None and 0 < sal > 5000:
            triggered = True
            msg_ar = f"تحذير 3074: غير سعودي مع تعليم أقل من ثانوي وراتب {sal:.0f} مرتفع"

    # ══════════════════════════════════════════
    # راتب
    # ══════════════════════════════════════════
    elif rule_id == 3039:
        if sal is not None and 0 < sal < 500:
            triggered = True
            msg_ar = f"تحذير 3039: الراتب {sal:.0f} ريال منخفض جداً (أقل من 500)"

    elif rule_id == 3042:
        if age is not None and age > 30 and sal is not None and 0 < sal < 1000:
            triggered = True
            msg_ar = f"تحذير 3042: العمر {age} والراتب {sal:.0f} ريال — هل أنت متأكد؟"

    elif rule_id == 3043:
        if _in(rel, HEAD_OF_HH) and sal is not None and 0 < sal < 2000:
            triggered = True
            msg_ar = f"تحذير 3043: رئيس الأسرة والراتب {sal:.0f} ريال — أقل من 2000"

    elif rule_id == 3044:
        if _in(nat, SAUDI) and sal is not None and 0 < sal < 3000:
            triggered = True
            msg_ar = f"تحذير 3044: سعودي والراتب {sal:.0f} ريال — أقل من 3000"

    elif rule_id == 3047:
        if edu >= 6 and sal is not None and 0 < sal < 3000:
            triggered = True
            msg_ar = f"تحذير 3047: مؤهل جامعي والراتب {sal:.0f} ريال — أقل من 3000"

    elif rule_id == 3068:
        if sal is not None and sal > 50000:
            triggered = True
            msg_ar = f"تحذير 3068: الراتب {sal:.0f} ريال مرتفع جداً — هل أنت متأكد؟"

    elif rule_id == 3071:
        if age is not None and age < 25 and sal is not None and sal > 10000:
            triggered = True
            msg_ar = f"تحذير 3071: العمر {age} والراتب {sal:.0f} ريال — هل أنت متأكد؟"

    elif rule_id == 3056:
        if _isco_in_range(isco, 112003, 143903) and sal is not None and 0 < sal < 5000:
            triggered = True
            msg_ar = f"تحذير 3056: مهنة إدارية والراتب {sal:.0f} ريال — أقل من 5000"

    elif rule_id == 3062:
        if _isco_in_range(isco, 311101, 325911) and sal is not None and 0 < sal < 3000:
            triggered = True
            msg_ar = f"تحذير 3062: مهنة تقنية والراتب {sal:.0f} ريال — أقل من 3000"

    elif rule_id == 3065:
        if _isco_in_range(isco, 411001, 441901) and sal is not None and 0 < sal < 2000:
            triggered = True
            msg_ar = f"تحذير 3065: مهنة كتابية والراتب {sal:.0f} ريال — أقل من 2000"

    elif rule_id == 2107:
        if _isco_in_range(isco, 112003, 143903) and _in(nat, SAUDI) and sal is not None and 0 < sal < 5000:
            triggered = True
            msg_ar = f"تحذير 2107: سعودي في مهنة إدارية والراتب {sal:.0f} — أقل من 5000"

    elif rule_id == 2108:
        if _isco_in_range(isco, 211101, 216201) and _in(nat, SAUDI) and sal is not None and 0 < sal < 5000:
            triggered = True
            msg_ar = f"تحذير 2108: سعودي في مهنة علمية/هندسية والراتب {sal:.0f} — أقل من 5000"

    elif rule_id == 2109:
        if _isco_in_range(isco, 311101, 325911) and _in(nat, SAUDI) and sal is not None and 0 < sal < 5000:
            triggered = True
            msg_ar = f"تحذير 2109: سعودي في مهنة تقنية والراتب {sal:.0f} — أقل من 5000"

    # ══════════════════════════════════════════
    # قطاع + عمر / نشاط
    # ══════════════════════════════════════════
    elif rule_id == 2078:
        if age is not None and age < 17 and _in(sec, SECTOR_PUBLIC):
            triggered = True
            msg_ar = f"خطأ 2078: العمر {age} لا يمكن العمل في القطاع الحكومي (يتطلب 17+)"

    elif rule_id == 2073:
        if _isco_in_range(isco, 11001, 31006) and not _in(sec, SECTOR_PUBLIC):
            triggered = True
            msg_ar = "خطأ 2073: مهنة عسكرية/حكومية يجب أن تكون في القطاع الحكومي"

    elif rule_id == 2076:
        if not _in(sec, SECTOR_PUBLIC) and _isic_in_range(isic, 841100, 843090):
            triggered = True
            msg_ar = "خطأ 2076: نشاط حكومي (ISIC 841-843) في قطاع غير حكومي — تناقض"

    elif rule_id == 2085:
        if _isic_in_range(isic, 970001, 970009) and not _in(sec, SECTOR_DOMESTIC):
            triggered = True
            msg_ar = "خطأ 2085: نشاط عمالة منزلية (ISIC 97) لكن القطاع ليس منزلياً"

    elif rule_id == 3018:
        if age is not None and age > 60 and _isic_in_range(isic, 841100, 843090):
            triggered = True
            msg_ar = f"تحذير 3018: عمر {age} في نشاط حكومي — هل أنت متأكد؟"

    elif rule_id == 3022:
        isco_int = _int(isco)
        if isco_int == 111101 and not _in(sec, SECTOR_PUBLIC):
            triggered = True
            msg_ar = "تحذير 3022: مهنة وزير/مدير حكومة في قطاع غير حكومي — تناقض"

    # ══════════════════════════════════════════
    # ساعات / أيام عمل — ✅ إصلاح 2088
    # ══════════════════════════════════════════
    elif rule_id == 2088:
        # ✅ C_15a = أيام العمل الفعلية في الأسبوع (الحد 7 أيام)
        if days_actual is not None and days_actual > 7:
            triggered = True
            msg_ar = f"خطأ 2088: أيام العمل الفعلية {int(days_actual)} تتجاوز 7 أيام في الأسبوع"

    elif rule_id == 3027:
        if hrs_usual is not None and hrs_usual < 20:
            triggered = True
            msg_ar = f"تحذير 3027: ساعات العمل الاعتيادية {hrs_usual} — أقل من 20 ساعة أسبوعياً"

    elif rule_id == 3028:
        if hrs_usual is not None and hrs_usual > 48:
            triggered = True
            msg_ar = f"تحذير 3028: ساعات العمل الاعتيادية {hrs_usual} — تتجاوز 48 ساعة أسبوعياً"

    elif rule_id == 3030:
        if days_actual is not None and days_actual > 48:
            triggered = True
            msg_ar = f"تحذير 3030: ساعات العمل الفعلية {days_actual} — تتجاوز 48 ساعة"

    elif rule_id == 3031:
        if _in(sec, SECTOR_PUBLIC) and hrs_usual is not None and hrs_usual < 35:
            triggered = True
            msg_ar = f"تحذير 3031: القطاع الحكومي وساعات العمل {hrs_usual} — أقل من 35"

    elif rule_id == 3032:
        if _in(sec, SECTOR_PUBLIC) and days_actual is not None and days_actual < 35:
            triggered = True
            msg_ar = f"تحذير 3032: القطاع الحكومي وأيام/ساعات العمل الفعلية {days_actual} — أقل من 35"

    elif rule_id == 3035:
        if _in(sec, SECTOR_PRIVATE) and hrs_usual is not None and hrs_usual < 40:
            triggered = True
            msg_ar = f"تحذير 3035: القطاع الخاص وساعات العمل {hrs_usual} — أقل من 40"

    elif rule_id == 3036:
        if _in(sec, SECTOR_PRIVATE) and days_actual is not None and days_actual < 40:
            triggered = True
            msg_ar = f"تحذير 3036: القطاع الخاص وساعات العمل الفعلية {days_actual} — أقل من 40"

    # ══════════════════════════════════════════
    # عمر + بحث عن عمل
    # ══════════════════════════════════════════
    elif rule_id == 3005:
        enrolled = str(_val(record, "B_09") or "")
        if age is not None and age > 31 and "1" in enrolled:
            triggered = True
            msg_ar = f"تحذير 3005: العمر {age} ولا يزال ملتحقاً بالتعليم — هل أنت متأكد؟"

    elif rule_id == 3007:
        reason = str(_val(record, "D_07") or "")
        if age is not None and age < 40 and "retired" in reason.lower():
            triggered = True
            msg_ar = f"تحذير 3007: العمر {age} وسبب عدم البحث تقاعد — هل أنت متأكد؟"

    elif rule_id == 2035:
        reason = str(_val(record, "D_07") or "")
        if age is not None and age < 40 and "too old" in reason.lower():
            triggered = True
            msg_ar = f"خطأ 2035: العمر {age} وسبب عدم العمل 'كبر السن' — تناقض"

    elif rule_id == 3088:
        seeking = str(_val(record, "D_01") or "")
        if _in(rel, HEAD_OF_HH) and "1" in seeking:
            triggered = True
            msg_ar = "تحذير 3088: رئيس الأسرة يبحث عن عمل — هل أنت متأكد؟"

    elif rule_id == 3009:
        if age is not None and age < 21 and _isco_in_range(isco, 111101, 143903):
            triggered = True
            msg_ar = f"تحذير 3009: العمر {age} في مهنة إدارية رفيعة — هل أنت متأكد؟"

    elif rule_id == 3011:
        if age is not None and age > 60 and _isco_in_range(isco, 11001, 31006):
            triggered = True
            msg_ar = f"تحذير 3011: العمر {age} في مهنة عسكرية/حكومية — هل أنت متأكد؟"

    elif rule_id == 3020:
        if age is not None and age < 18 and _in(empstat, EMPLOY_OWN_ACCOUNT):
            triggered = True
            msg_ar = f"تحذير 3020: العمر {age} وحالة التوظيف صاحب حساب خاص — هل أنت متأكد؟"

    # ══════════════════════════════════════════
    # مستوى تعليم + عمر (أقل)
    # ══════════════════════════════════════════
    elif rule_id == 4000:
        if edu == 1 and age is not None and age < 3:
            triggered = True
            msg_ar = "خطأ 4000: مستوى رياض الأطفال يتطلب عمر 3 سنوات على الأقل"

    elif rule_id == 4001:
        if edu == 2 and age is not None and age < 10:
            triggered = True
            msg_ar = "خطأ 4001: مستوى الابتدائي يتطلب عمر 10 سنوات على الأقل"

    elif rule_id == 4002:
        if edu == 3 and age is not None and age < 14:
            triggered = True
            msg_ar = "خطأ 4002: مستوى المتوسط يتطلب عمر 14 سنة على الأقل"

    elif rule_id == 4004:
        if edu == 5 and age is not None and age < 19:
            triggered = True
            msg_ar = "خطأ 4004: مستوى الدبلوم يتطلب عمر 19 سنة على الأقل"

    elif rule_id == 4005:
        if edu == 6 and age is not None and age < 21:
            triggered = True
            msg_ar = "خطأ 4005: مستوى البكالوريوس يتطلب عمر 21 سنة على الأقل"

    elif rule_id == 4006:
        if edu == 7 and age is not None and age < 23:
            triggered = True
            msg_ar = "خطأ 4006: مستوى الماجستير يتطلب عمر 23 سنة على الأقل"

    elif rule_id == 4007:
        if edu == 8 and age is not None and age < 25:
            triggered = True
            msg_ar = "خطأ 4007: مستوى الدكتوراه يتطلب عمر 25 سنة على الأقل"

    # ══════════════════════════════════════════
    # ISCO + تعليم
    # ══════════════════════════════════════════
    elif rule_id == 2047:
        if age is not None and age < 18 and _isco_in_range(isco, 111101, 111301):
            triggered = True
            msg_ar = f"خطأ 2047: العمر {age} في مهنة تنفيذية رفيعة (يتطلب 18+)"

    elif rule_id == 2049:
        if age is not None and age < 22 and _isco_in_range(isco, 211101, 215911):
            triggered = True
            msg_ar = f"خطأ 2049: العمر {age} في مهنة علمية/هندسية متخصصة (يتطلب 22+)"

    elif rule_id == 2051:
        if age is not None and age < 17 and _isco_in_range(isco, 311101, 325911):
            triggered = True
            msg_ar = f"خطأ 2051: العمر {age} في مهنة تقنية (يتطلب 17+)"

    elif rule_id == 2054:
        if not _in(nat, SAUDI) and _isco_in_range(isco, 111101, 111301):
            triggered = True
            msg_ar = "خطأ 2054: غير سعودي في مهنة تنفيذية حكومية رفيعة"

    elif rule_id == 2058:
        if _isco_in_range(isco, 211101, 263602) and edu < 4:
            triggered = True
            msg_ar = "خطأ 2058: مهنة علمية/أكاديمية مع تعليم أقل من ثانوي — تناقض"

    elif rule_id == 2060:
        if _isco_in_range(isco, 311101, 325911) and edu < 4:
            triggered = True
            msg_ar = "خطأ 2060: مهنة تقنية مع تعليم أقل من ثانوي — تناقض"

    elif rule_id == 2099:
        if edu == 0 and _isco_in_range(isco, 521101, 524905):
            triggered = True
            msg_ar = "تحذير 2099: لا تعليم في مهنة مبيعات — هل أنت متأكد؟"

    elif rule_id == 2102:
        if _isco_in_range(isco, 711101, 754903) and edu >= 6:
            triggered = True
            msg_ar = "تحذير 2102: مهنة حرفية مع مؤهل جامعي — هل أنت متأكد؟"

    # ══════════════════════════════════════════
    # ISCO + ISIC
    # ══════════════════════════════════════════
    elif rule_id == 2062:
        if _isco_in_range(isco, 111101, 111301) and not _isic_in_range(isic, 841100, 843090):
            triggered = True
            msg_ar = "تحذير 2062: مهنة حكومية رفيعة مع نشاط اقتصادي غير حكومي — تناقض"

    elif rule_id == 2065:
        if _isco_in_range(isco, 521101, 524905) and _isic_in_range(isic, 841100, 843090):
            triggered = True
            msg_ar = "تحذير 2065: مهنة مبيعات في نشاط حكومي — تناقض غير معتاد"

    elif rule_id == 2067:
        mil_iscos = {11004, 11005, 11006, 21004, 21005, 21006, 31004, 31005, 31006}
        isco_int = _int(isco)
        if isco_int in mil_iscos and not _isic_in_range(isic, 842300, 842300):
            triggered = True
            msg_ar = "خطأ 2067: مهنة عسكرية يجب أن تكون مع نشاط ISIC 842300"

    elif rule_id == 2071:
        mil_iscos2 = {11001, 11002, 11003, 21001, 21002, 21003, 31001, 31002, 31003}
        isco_int = _int(isco)
        if isco_int in mil_iscos2 and not _isic_in_range(isic, 842200, 842200):
            triggered = True
            msg_ar = "خطأ 2071: مهنة عسكرية يجب أن تكون مع نشاط ISIC 842200"

    elif rule_id == 3077:
        if _isco_in_range(isco, 511101, 932101) and not _in(nat, SAUDI) and sal is not None and sal > 10000:
            triggered = True
            msg_ar = f"تحذير 3077: غير سعودي في مهنة خدمات والراتب {sal:.0f} مرتفع جداً"

    # ══════════════════════════════════════════
    # وضع التوظيف
    # ══════════════════════════════════════════
    elif rule_id == 2082:
        # موظف بأجر (2,3,5) يجب أن يكون في قطاع (3,5,97) [خاص أو منزلي]
        emp_int = _int(empstat)
        if emp_int in {2, 3, 5} and not _in(sec, {3, 5, 97}):
            triggered = True
            msg_ar = "خطأ 2082: وضع التوظيف يشير لموظف بأجر لكن القطاع لا يتطابق"

    elif rule_id == 2114:
        paid1a = str(_val(record, "C_01") or "")
        if "yes" in paid1a.lower() or "1" in paid1a:
            if not _in(empstat, EMPLOY_EMPLOYEE):
                triggered = True
                msg_ar = "تحذير 2114: مسجل كموظف بأجر لكن وضع التوظيف لا يتطابق"

    elif rule_id == 2115:
        paid1b = str(_val(record, "C_02") or "")
        if "yes" in paid1b.lower() or "1" in paid1b:
            if not (_in(empstat, EMPLOY_EMPLOYER) or _in(empstat, EMPLOY_OWN_ACCOUNT)):
                triggered = True
                msg_ar = "تحذير 2115: وضع التوظيف لا يتوافق مع تسجيل العمل الحر"

    elif rule_id == 2117:
        paid2a = str(_val(record, "C_04a") or "")
        if "yes" in paid2a.lower() or "1" in paid2a:
            if not _in(empstat, EMPLOY_FAMILY_HELP):
                triggered = True
                msg_ar = "خطأ 2117: مسجل كمساعد في عمل عائلي لكن وضع التوظيف لا يتطابق"

    elif rule_id == 4033:
        firm_size = _int(record.get("firm_size") or record.get("q_size_firm"))
        if _in(empstat, EMPLOY_EMPLOYEE) and firm_size == 1:
            triggered = True
            msg_ar = "تحذير 4033: موظف في منشأة مكونة من شخص واحد — هل أنت متأكد؟"

    elif rule_id == 4034:
        paid2a = str(_val(record, "C_04a") or "")
        if ("yes" in paid2a.lower() or "1" in paid2a) and not _in(sec, SECTOR_PRIVATE):
            triggered = True
            msg_ar = "تحذير 4034: عمل بأجر في نشاط مسجل لكن القطاع ليس خاصاً"

    # ══════════════════════════════════════════
    # مؤشرات أخرى
    # ══════════════════════════════════════════
    elif rule_id == 3050:
        spec = _int(_val(record, "B08b"))
        if edu >= 6 and spec is not None and 51102 <= spec <= 92301 and _in(nat, SAUDI):
            triggered = True
            msg_ar = "تحذير 3050: سعودي بمؤهل جامعي مع تخصص في مجال غير متوقع"

    elif rule_id == 3053:
        spec = _int(_val(record, "B08b"))
        if edu == 5 and spec is not None and 51102 <= spec <= 92301 and sal is not None and sal < 3000:
            triggered = True
            msg_ar = f"تحذير 3053: دبلوم في مجال متخصص والراتب {sal:.0f} منخفض"

    elif rule_id == 4082:
        cut1 = _val(record, "C_21")
        if _isco_in_range(isco, 11001, 31006) and _int(cut1) != 1:
            triggered = True
            msg_ar = "خطأ 4082: المهنة عسكرية لكن مؤشر القطاع (CUT_1) لا يساوي 1"

    # ─────────────────────────────────────────
    if not triggered:
        return None

    severity = "hard_error" if error_type == "Hard error" else "warning"
    if not msg_ar:
        msg_ar = f"{'خطأ' if severity == 'hard_error' else 'تحذير'} {rule_id}: {msg_en or summary[:80]}"

    return {
        "rule_id":    rule_id,
        "layer":      "Rules",
        "severity":   severity,
        "message_ar": msg_ar,
    }


# ─────────────────────────────────────────────
# الدالة الرئيسية
# ─────────────────────────────────────────────
def run_rules_engine(record: dict) -> dict:
    """
    تطبّق كل قاعدة من business_rules.json على السجل.
    Returns:
        rules_score (0–100), violations list, hard_errors count, warnings count
    """
    violations  = []
    hard_errors = 0
    warnings    = 0

    for rule in RULES:
        result = _run_rule(rule, record)
        if result:
            violations.append(result)
            if result["severity"] == "hard_error":
                hard_errors += 1
            else:
                warnings += 1

    # كل hard_error يطرح 20 نقطة، warning يطرح 5
    score = max(0, 100 - hard_errors * 20 - warnings * 5)

    return {
        "rules_score":    score,
        "violations":     violations,
        "hard_errors":    hard_errors,
        "warnings_count": warnings,
    }