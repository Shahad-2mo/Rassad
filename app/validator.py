from __future__ import annotations
"""
validator.py — يمرّر السجل على الطبقات ويحسب النتيجة النهائية.
Score = 0.4 × Rules + 0.3 × NLP + 0.3 × ALLAM
"""
from typing import Optional
from app.rules_engine import run_rules_engine
from app.schemas import ValidationResponse, ViolationOut


def _final_score(rules: float, nlp: Optional[float], allam: Optional[float]) -> float:
    if nlp is not None and allam is not None:
        return round(0.4 * rules + 0.3 * nlp + 0.3 * allam, 2)
    if nlp is not None:
        return round(0.6 * rules + 0.4 * nlp, 2)
    return round(float(rules), 2)


def _decision(score: float, hard_errors: int, warnings: int) -> str:
    # أخطاء حتمية أو نقطة منخفضة جداً → رفض
    if hard_errors > 0 or score < 50:
        return "Reject"
    # نقطة عالية بدون أي مشكلة → قبول
    if score >= 80 and warnings == 0:
        return "Accept"
    # أي حالة أخرى → مراجعة
    return "Review"


def validate_record(record: dict,
                    nlp_score: Optional[float] = None,
                    allam_score: Optional[float] = None,
                    allam_explanation: str | None = None) -> ValidationResponse:

    layer1      = run_rules_engine(record)
    rules_score = layer1["rules_score"]
    hard_errors = layer1["hard_errors"]
    warnings    = layer1.get("warnings_count", 0)
    violations  = layer1["violations"]

    final  = _final_score(rules_score, nlp_score, allam_score)
    dec    = _decision(final, hard_errors, warnings)
    rec_id = str(record.get("record_id") or record.get("f_m_id") or "unknown")

    return ValidationResponse(
        record_id   = rec_id,
        rules_score = rules_score,
        nlp_score   = nlp_score,
        allam_score = allam_score,
        final_score = final,
        decision    = dec,
        violations  = [ViolationOut(**v) for v in violations],
        explanation = allam_explanation,
    )