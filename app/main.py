from __future__ import annotations
"""
main.py — FastAPI | نظام Rassad
Endpoints:
  POST /validate        → سجل واحد JSON
  POST /validate-file   → ملف Excel/CSV كامل
  POST /validate-live   → فحص فوري < 300ms للفورم
  GET  /stats           → إحصائيات Dashboard
  GET  /results         → آخر النتائج
  GET  /health          → فحص الخادم
"""
import io
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.database import init_db, save_result, save_session, get_all_results
from app.schemas import (FileValidationResponse, RecordIn, StatsResponse,
                         ValidationResponse)
from app.validator import validate_record

init_db()

app = FastAPI(
    title="Rassad API",
    description="نظام التحقق الذكي من بيانات مسح سوق العمل",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_static = Path(__file__).parent / "static"
if _static.exists():
    app.mount("/ui", StaticFiles(directory=str(_static), html=True), name="static")

@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/ui/index.html")


@app.get("/health")
def health():
    return {"status": "ok", "service": "Rassad API"}


@app.post("/validate", response_model=ValidationResponse)
def validate_single(record: RecordIn):
    result = validate_record(record.model_dump())
    save_result(
        record_id=result.record_id, rules_score=result.rules_score,
        nlp_score=result.nlp_score, allam_score=result.allam_score,
        final_score=result.final_score, decision=result.decision,
        explanation=result.explanation,
        violations=[v.model_dump() for v in result.violations],
    )
    return result


@app.post("/validate-live", response_model=ValidationResponse)
def validate_live(record: RecordIn):
    result = validate_record(record.model_dump())
    result_id = save_result(
        record_id   = result.record_id,
        rules_score = result.rules_score,
        nlp_score   = result.nlp_score,
        allam_score = result.allam_score,
        final_score = result.final_score,
        decision    = result.decision,
        explanation = result.explanation,
        violations  = [v.model_dump() for v in result.violations],
    )
    result.record_id = str(result_id)
    return result


@app.post("/validate-file", response_model=FileValidationResponse)
async def validate_file(file: UploadFile = File(...)):
    filename = file.filename or "unknown"
    content  = await file.read()

    try:
        if filename.lower().endswith(".csv"):
            df = pd.read_csv(io.BytesIO(content), sep=",", low_memory=False)
            if df.shape[1] == 1:
                df = pd.read_csv(io.BytesIO(content), sep="|", low_memory=False)
        else:
            df = pd.read_excel(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"تعذّر قراءة الملف: {e}")

    df.columns = [str(c).split("|")[0].strip().lstrip("\ufeff").strip() for c in df.columns]

    total = len(df)
    accept_count = review_count = reject_count = 0
    results = []

    for _, row in df.iterrows():
        rec    = row.where(pd.notna(row), None).to_dict()
        result = validate_record(rec)
        results.append(result)

        if result.decision == "Accept":   accept_count += 1
        elif result.decision == "Review": review_count += 1
        else:                             reject_count += 1

        save_result(
            record_id=result.record_id, rules_score=result.rules_score,
            nlp_score=result.nlp_score, allam_score=result.allam_score,
            final_score=result.final_score, decision=result.decision,
            explanation=result.explanation,
            violations=[v.model_dump() for v in result.violations],
        )

    save_session(filename, total, reject_count, review_count)

    return FileValidationResponse(
        session_id=0, filename=filename, total_records=total,
        accept_count=accept_count, review_count=review_count,
        reject_count=reject_count, results=results[:100],
    )


@app.get("/stats", response_model=StatsResponse)
def get_stats():
    rows   = get_all_results()
    total  = len(rows)
    accept = sum(1 for r in rows if r[6] == "Accept")
    review = sum(1 for r in rows if r[6] == "Review")
    reject = sum(1 for r in rows if r[6] == "Reject")
    last   = rows[0][8] if rows else None
    return StatsResponse(total_records=total, accept_count=accept,
                         review_count=review, reject_count=reject, last_updated=last)


@app.get("/results")
def get_results(limit: int = 20):
    return [
        {"id": r[0], "record_id": r[1], "final_score": r[5],
         "decision": r[6], "created_at": r[8]}
        for r in get_all_results()[:limit]
    ]