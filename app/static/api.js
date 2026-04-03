/* =========================================
   ملف api.js — نظام Rassad
   جميع الـ Endpoints في مكان واحد
   ========================================= */

const RassadAPI = {

    baseURL: "http://localhost:8000",

    // ====================================================
    // 1. فحص السجل الواحد — POST /validate
    // ====================================================
    validateSingle: async function(data) {
        try {
            const response = await fetch(`${this.baseURL}/validate`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });
            if (!response.ok) throw new Error('خطأ في الخادم');
            return await response.json();
        } catch (error) {
            console.warn("Mock validateSingle:", error.message);
            return this._mockResponse(data);
        }
    },

    // ====================================================
    // 2. الفحص الفوري للاستمارة الحية — POST /validate-live
    //    الهدف: < 300ms
    // ====================================================
    validateLive: async function(data) {
        if (this.baseURL && this.baseURL.startsWith('http')) {
            try {
                const response = await fetch(this.baseURL + '/validate-live', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(data)
                });
                if (response.ok) return await response.json();
            } catch(e) {}
        }
        return this._mockResponse(data);
    },

    // ====================================================
    // 3. رفع ملف Excel — POST /validate-file
    // ====================================================
    validateFile: async function(formData) {
        try {
            const response = await fetch(`${this.baseURL}/validate-file`, {
                method: 'POST',
                body: formData
            });
            if (!response.ok) throw new Error('خطأ في رفع الملف');
            return await response.json();
        } catch (error) {
            console.warn("Mock validateFile:", error.message);
            return { total_records: 175, accept_count: 150, review_count: 20, reject_count: 5, results: [] };
        }
    },

    // ====================================================
    // 4. إحصائيات لوحة التحكم — GET /stats
    // ====================================================
    getStats: async function() {
        if (this.baseURL && this.baseURL.startsWith('http')) {
            try {
                const response = await fetch(this.baseURL + '/stats');
                if (response.ok) return await response.json();
            } catch(e) {}
        }
        return this.store.getStats();
    },

    // ====================================================
    // 5. آخر النتائج — GET /results
    // ====================================================
    getResults: async function(limit) {
        limit = limit || 20;
        // إذا الباك إند متصل يرجع نتائجه، وإلا يرجع من localStorage فوراً
        if (this.baseURL && this.baseURL.startsWith('http')) {
            try {
                const response = await fetch(this.baseURL + '/results?limit=' + limit);
                if (response.ok) return await response.json();
            } catch(e) {}
        }
        return this.store.getRecent(limit);
    },

    // ====================================================
    // تخزين محلي — يحفظ كل تحقق في localStorage
    // يُستخدم طالما الباك إند غير متصل
    // ====================================================
    store: {
        _key: 'rassad_validations',

        // توليد ID مميز: RSD-YYYYMMDD-XXXXXX
        generateId: function() {
            const now  = new Date();
            const date = now.toISOString().slice(0,10).replace(/-/g,'');
            const rand = Math.random().toString(36).slice(2,8).toUpperCase();
            return 'RSD-' + date + '-' + rand;
        },

        // حفظ نتيجة تحقق واحدة
        save: function(result, source) {
            const all   = this.getAll();
            const entry = {
                id:          this.generateId(),
                record_id:   result.record_id || this.generateId(),
                source:      source || 'live',
                final_score: result.final_score  != null ? result.final_score  : null,
                rules_score: result.rules_score  != null ? result.rules_score  : null,
                nlp_score:   result.nlp_score    != null ? result.nlp_score    : null,
                decision:    result.decision     || 'Accept',
                violations:  result.violations   || [],
                explanation: result.explanation  || '',
                created_at:  new Date().toISOString()
            };
            all.unshift(entry);
            localStorage.setItem(this._key, JSON.stringify(all.slice(0, 200)));
            return entry;
        },

        // حفظ مجموعة نتائج من ملف Excel
        saveMany: function(results, filename) {
            (results || []).forEach(function(r) { this.save(r, 'excel:' + filename); }, this);
        },

        // جلب كل السجلات
        getAll: function() {
            try { return JSON.parse(localStorage.getItem(this._key) || '[]'); }
            catch(e) { return []; }
        },

        // جلب آخر N سجل
        getRecent: function(limit) {
            return this.getAll().slice(0, limit || 20);
        },

        // إحصائيات محلية
        getStats: function() {
            const all    = this.getAll();
            const accept = all.filter(function(r){ return r.decision === 'Accept'; }).length;
            const review = all.filter(function(r){ return r.decision === 'Review'; }).length;
            const reject = all.filter(function(r){ return r.decision === 'Reject'; }).length;
            return { total_records: all.length, accept_count: accept,
                     review_count: review, reject_count: reject };
        },

        clear: function() { localStorage.removeItem(this._key); }
    },

    // ====================================================
    // مرجع الـ Endpoints (للفريق)
    // ====================================================
    endpoints: {
        validate:     "/validate",
        validateLive: "/validate-live",
        validateFile: "/validate-file",
        stats:        "/stats",
        results:      "/results",
        health:       "/health"
    },

    // ====================================================
    // Mock Response — الشكل المتفق عليه مع الباك إند
    // { record_id, rules_score, nlp_score, allam_score,
    //   final_score, decision, violations:[], explanation }
    // ====================================================
    _mockResponse: function(data) {
        const age      = parseInt(data.age) || 0;
        const gender   = data.gender || '';
        const relation = data.relation || '';
        const leave    = data.leave_type || '';
        const edu      = data.education || '';

        const violations = [];

        if (age < 18 && relation === 'head')
            violations.push({ rule_id: "2001", layer: "Rules",
                message_ar: `خطأ حتمي: عمر ${age} سنة لا يمكن أن يكون رئيس أسرة` });

        if (gender === 'male' && leave === 'maternity')
            violations.push({ rule_id: "01", layer: "NLP",
                message_ar: "تحذير: ذكر مع إجازة أمومة — تناقض دلالي" });

        if (age < 25 && edu === 'phd')
            violations.push({ rule_id: "EDU-03", layer: "Rules",
                message_ar: `تحذير: عمر ${age} سنة مع دكتوراه — غير مرجح` });

        const rules_score = Math.max(0, 100 - violations.length * 35);
        const final_score = rules_score;
        let decision = violations.some(v => v.rule_id.startsWith("2")) ? "Reject"
                     : violations.length > 0 ? "Review" : "Accept";

        return {
            record_id: "LIVE-001",
            rules_score, nlp_score: violations.length > 0 ? 65 : 100,
            allam_score: null, final_score, decision,
            violations,
            explanation: violations.length > 0
                ? `تم رصد ${violations.length} مشكلة تحتاج مراجعة.`
                : "السجل يجتاز جميع القواعد بنجاح."
        };
    }
};