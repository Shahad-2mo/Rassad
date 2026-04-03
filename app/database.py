import sqlite3
from datetime import datetime

DB_NAME = "rassad.db"


def init_db():
    # ✅ إصلاح: استخدام context manager لضمان إغلاق الاتصال دائماً
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()

        c.execute('''
            CREATE TABLE IF NOT EXISTS validation_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_id TEXT,
                rules_score REAL,
                nlp_score REAL,
                allam_score REAL,
                final_score REAL,
                decision TEXT,
                explanation TEXT,
                created_at DATETIME
            )
        ''')

        c.execute('''
            CREATE TABLE IF NOT EXISTS violations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                result_id INTEGER,
                rule_id TEXT,
                layer TEXT,
                message_ar TEXT,
                FOREIGN KEY (result_id) REFERENCES validation_results(id)
            )
        ''')

        c.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT,
                total_records INTEGER,
                error_count INTEGER,
                warning_count INTEGER,
                created_at DATETIME
            )
        ''')

        conn.commit()


def save_result(record_id, rules_score, nlp_score, allam_score,
                final_score, decision, explanation, violations):
    # ✅ إصلاح: context manager يضمن إغلاق conn حتى عند حدوث exception
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()

        c.execute('''
            INSERT INTO validation_results 
            (record_id, rules_score, nlp_score, allam_score, 
             final_score, decision, explanation, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (record_id, rules_score, nlp_score, allam_score,
              final_score, decision, explanation, datetime.now()))

        result_id = c.lastrowid

        for v in violations:
            c.execute('''
                INSERT INTO violations (result_id, rule_id, layer, message_ar)
                VALUES (?, ?, ?, ?)
            ''', (result_id, v["rule_id"], v["layer"], v["message_ar"]))

        conn.commit()
    return result_id


def save_session(filename, total, errors, warnings):
    # ✅ إصلاح: context manager
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute('''
            INSERT INTO sessions (filename, total_records, error_count, warning_count, created_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (filename, total, errors, warnings, datetime.now()))
        conn.commit()


def get_all_results(limit: int = 500):
    # ✅ إصلاح: إضافة LIMIT لتجنب جلب آلاف السجلات دفعة واحدة
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute(
            'SELECT * FROM validation_results ORDER BY created_at DESC LIMIT ?',
            (limit,)
        )
        rows = c.fetchall()
    return rows


def get_violations_for_result(result_id: int):
    with sqlite3.connect(DB_NAME) as conn:
        c = conn.cursor()
        c.execute(
            'SELECT rule_id, layer, message_ar FROM violations WHERE result_id = ?',
            (result_id,)
        )
        rows = c.fetchall()
    return rows