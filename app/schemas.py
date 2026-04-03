"""
schemas.py — Pydantic models
الشكل المتفق عليه مع فريق الفرونت إند (عبدالملك).
Response: { record_id, rules_score, nlp_score, allam_score,
            final_score, decision, violations: [], explanation }
"""
from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime


# ── Input ──────────────────────────────────────────
class RecordIn(BaseModel):
    """
    يقبل أي حقل من الداتا.
    الحقول الأساسية مُسمّاة صراحةً؛ أي حقل إضافي مقبول (extra=allow).
    """
    record_id:       Optional[str] = None
    f_m_id:          Optional[Any] = None

    # ديموغرافي
    age:             Optional[Any] = None
    gender:          Optional[Any] = None
    family_relation: Optional[Any] = None
    marage_status:   Optional[Any] = None
    nationality:     Optional[Any] = None

    # تعليم
    q_301:           Optional[Any] = None   # مستوى التعليم
    q_302:           Optional[Any] = None   # التخصص

    # عمل
    q_532:           Optional[Any] = None   # وضع التوظيف
    q_534:           Optional[Any] = None   # القطاع
    q_536:           Optional[Any] = None   # النشاط الاقتصادي
    q_537:           Optional[Any] = None   # المهنة

    # راتب وساعات
    q_602_val:       Optional[Any] = None
    d_hwusual:       Optional[Any] = None
    act_1_total:     Optional[Any] = None

    # غياب وأسباب
    q_525:           Optional[Any] = None
    q_511:           Optional[Any] = None   # مؤذن/إمام
    q_705:           Optional[Any] = None   # سبب عدم البحث

    # حقول إضافية مرنة
    leave_type:      Optional[str] = None

    class Config:
        extra = "allow"


# ── Output ─────────────────────────────────────────
class ViolationOut(BaseModel):
    rule_id:    Any
    layer:      str
    severity:   Optional[str] = None
    message_ar: str


class ValidationResponse(BaseModel):
    """الـ Response المتفق عليه مع عبدالملك"""
    record_id:   Optional[str] = None
    rules_score: float
    nlp_score:   Optional[float] = None
    allam_score: Optional[float] = None
    final_score: float
    decision:    str                         # Accept / Review / Reject
    violations:  List[ViolationOut] = []
    explanation: Optional[str] = None


class FileValidationResponse(BaseModel):
    session_id:    int
    filename:      str
    total_records: int
    accept_count:  int
    review_count:  int
    reject_count:  int
    results:       List[ValidationResponse] = []


class StatsResponse(BaseModel):
    total_records: int
    accept_count:  int
    review_count:  int
    reject_count:  int
    last_updated:  Optional[datetime] = None