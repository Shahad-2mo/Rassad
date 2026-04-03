/* =========================================
   ملف events.js — نظام Rassad
   التفاعل مع المستخدم وتحديث الواجهة
   ========================================= */

// ==========================================
// 1. الوضع الداكن (Dark Mode)
// ==========================================
const themeToggle = document.getElementById('theme-toggle');
const htmlElement = document.documentElement;

if (themeToggle) {
    const savedTheme = localStorage.getItem('rassad_theme') || 'light';
    htmlElement.setAttribute('data-theme', savedTheme);
    themeToggle.checked = savedTheme === 'dark';

    themeToggle.addEventListener('change', function() {
        const newTheme = this.checked ? 'dark' : 'light';
        htmlElement.setAttribute('data-theme', newTheme);
        localStorage.setItem('rassad_theme', newTheme);
    });
}

// ==========================================
// 2. الاستمارة الحية
// الفحص يبدأ فقط عند الضغط على زر "فحص السجل"
// النتائج تُعرض كما ترجعها الـ API مباشرة
// ==========================================
const liveForm = document.getElementById('live-form');

if (liveForm) {

    // عرض النتائج الكاملة من الـ API (قواعد نورا + rules_engine)
    function renderResults(result) {
        const container = document.getElementById('validation-results');
        if (!container) return;

        const placeholder = document.getElementById('results-placeholder');
        if (placeholder) placeholder.style.display = 'none';

        if (!result) {
            container.innerHTML = '<div class="alert alert-error"><span>حدث خطأ في الاتصال بالخادم.</span></div>';
            return;
        }

        // ألوان وتسميات القرار
        const decColor = { Accept: '#0F6E56', Review: '#F1C40F', Reject: '#E84C3D' };
        const decLabel = { Accept: '✅ مقبول', Review: '⚠️ يحتاج مراجعة', Reject: '❌ مرفوض' };
        const dec      = result.decision || 'Review';

        let html = '';

        // ── معرّف السجل ──
        html += '<p class="text-xs text-gray-400 font-mono mb-3">ID: ' + (result.record_id || '—') + '</p>';

        // ── القرار + النقطة ──
        html += '<div class="flex justify-between items-center mb-3 p-3 rounded-xl border" style="border-color:' + (decColor[dec] || '#ccc') + '20; background:' + (decColor[dec] || '#ccc') + '10">'
            + '<span class="font-bold text-base" style="color:' + (decColor[dec] || '#888') + '">' + (decLabel[dec] || dec) + '</span>'
            + '<span class="font-bold text-lg" style="color:' + (decColor[dec] || '#888') + '">' + (result.final_score != null ? result.final_score : '—') + '/100</span>'
            + '</div>';

        // ── النقاط التفصيلية ──
        html += '<div class="flex gap-2 mb-3 text-xs text-gray-500">'
            + '<span class="bg-base-200 rounded px-2 py-1">Rules: ' + (result.rules_score != null ? result.rules_score : '—') + '</span>'
            + '<span class="bg-base-200 rounded px-2 py-1">NLP: '   + (result.nlp_score   != null ? result.nlp_score   : '—') + '</span>'
            + '</div>';

        // ── المخالفات ──
        const violations = result.violations || [];
        if (violations.length === 0) {
            html += '<div class="alert text-sm p-3 rounded-xl" style="background:#f0fdf4;color:#166534;border:1px solid #bbf7d0">✅ السجل اجتاز جميع القواعد</div>';
        } else {
            violations.forEach(function(v) {
                var isErr = v.severity === 'hard_error' || v.layer === 'Rules';
                var bg    = isErr ? '#fef2f2' : '#fff7ed';
                var color = isErr ? '#991b1b'  : '#92400e';
                var bdr   = isErr ? '#fca5a5'  : '#fcd34d';
                html += '<div class="text-sm mb-2 p-2 rounded-lg" style="background:' + bg + ';color:' + color + ';border:1px solid ' + bdr + '">'
                    + '<span class="font-bold text-xs opacity-70">' + (v.layer || '') + ' · ' + (v.rule_id || '') + '</span><br/>'
                    + '<span>' + (v.message_ar || '') + '</span>'
                    + '</div>';
            });
        }

        // ── التفسير (إن وُجد) ──
        if (result.explanation) {
            html += '<div class="mt-3 p-3 rounded-xl text-sm text-gray-600 bg-base-200">'
                + '<span class="font-bold block mb-1">💡 التفسير:</span>'
                + result.explanation
                + '</div>';
        }

        container.innerHTML = html;
    }

    // الفحص يُستدعى فقط من زر "فحص السجل" (في live_form.html)
    window.submitLiveForm = async function() {
        const formData = new FormData(liveForm);
        const data     = Object.fromEntries(formData.entries());
        const loading  = document.getElementById('loading-indicator');
        const btn      = document.getElementById('btn-validate');

        if (loading) loading.classList.remove('hidden');
        if (btn) { btn.disabled = true; btn.textContent = 'جارٍ الفحص...'; }

        try {
            const result = await RassadAPI.validateLive(data);

            // توليد ID وحفظ في المخزن المحلي
            const saved      = RassadAPI.store.save(result, 'live');
            result.record_id = saved.id;

            renderResults(result);
        } catch (error) {
            console.error("فشل الفحص:", error);
            const container = document.getElementById('validation-results');
            if (container) container.innerHTML = '<div class="alert alert-error"><span>تعذّر الاتصال بالخادم، حاول مرة أخرى.</span></div>';
        } finally {
            if (loading) loading.classList.add('hidden');
            if (btn) { btn.disabled = false; btn.textContent = 'فحص السجل'; }
        }
    };

}

// ==========================================
// 3. رفع ملفات Excel
// drag & drop مكتوب يدوياً — بدون Dropzone
// ==========================================
(function() {
    var dropZone  = document.getElementById('excelDropzone');
    var submitBtn = document.getElementById('submit-all');
    var clearBtn  = document.getElementById('clear-all');
    if (!dropZone) return;

    var selectedFile = null;

    // دالة عرض الملف المختار داخل المنطقة
    function setFile(file) {
        var errMsg = (typeof validateFile === 'function') ? validateFile(file) : null;
        if (errMsg) {
            if (typeof showToast === 'function') showToast(errMsg, 'error');
            return;
        }
        selectedFile = file;
        if (typeof hideToast === 'function') hideToast();
        if (typeof showFileStatus === 'function') showFileStatus(file.name);

        // عرض اسم الملف داخل منطقة الـ drop
        var msg = dropZone.querySelector('.dz-message');
        if (msg) {
            msg.innerHTML = '<div class="py-4">'
                + '<svg xmlns="http://www.w3.org/2000/svg" class="h-12 w-12 mx-auto mb-3" style="color:#0F6E56" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>'
                + '<p class="font-bold text-base">' + file.name + '</p>'
                + '<p class="text-xs text-gray-400 mt-1">جاهز للإرسال</p>'
                + '</div>';
        }
    }

    function clearFile() {
        selectedFile = null;
        if (typeof hideToast === 'function') hideToast();
        if (typeof hideFileStatus === 'function') hideFileStatus();

        var msg = dropZone.querySelector('.dz-message');
        if (msg) {
            msg.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" class="h-16 w-16 mx-auto mb-4" style="color:#0F6E56" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"/></svg>'
                + '<h3 class="text-xl font-bold">اسحب وأفلت ملف Excel هنا</h3>'
                + '<span class="text-sm text-gray-500">أو اضغط لاختيار ملف من جهازك</span>';
        }

        var resultsDiv = document.getElementById('upload-results');
        if (resultsDiv) resultsDiv.classList.add('hidden');
    }

    // ① النقر على المنطقة يفتح file picker
    var fileInput = document.createElement('input');
    fileInput.type = 'file';
    fileInput.accept = '.xlsx,.xls';
    fileInput.style.display = 'none';
    document.body.appendChild(fileInput);

    dropZone.style.cursor = 'pointer';
    dropZone.addEventListener('click', function() { fileInput.click(); });
    fileInput.addEventListener('change', function() {
        if (fileInput.files.length > 0) setFile(fileInput.files[0]);
        fileInput.value = ''; // reset لتقبل نفس الملف مجدداً
    });

    // ② Drag & Drop
    dropZone.addEventListener('dragover', function(e) {
        e.preventDefault();
        dropZone.style.borderStyle = 'solid';
        dropZone.style.background  = 'rgba(15,110,86,0.05)';
    });
    dropZone.addEventListener('dragleave', function() {
        dropZone.style.borderStyle = 'dashed';
        dropZone.style.background  = '';
    });
    dropZone.addEventListener('drop', function(e) {
        e.preventDefault();
        dropZone.style.borderStyle = 'dashed';
        dropZone.style.background  = '';
        var files = e.dataTransfer.files;
        if (files.length > 0) setFile(files[0]);
    });

    // ③ زر الإرسال
    if (submitBtn) {
        submitBtn.addEventListener('click', async function() {
            if (!selectedFile) {
                if (typeof showToast === 'function')
                    showToast('الرجاء اختيار ملف Excel أولاً (.xlsx أو .xls)', 'warning');
                return;
            }

            submitBtn.disabled    = true;
            submitBtn.textContent = 'جارٍ الإرسال...';

            try {
                var formData = new FormData();
                formData.append('file', selectedFile);
                var response = await RassadAPI.validateFile(formData);

                // عرض النتائج
                var resultsDiv = document.getElementById('upload-results');
                if (resultsDiv) resultsDiv.classList.remove('hidden');

                var elSuccess = document.getElementById('res-success');
                var elWarning = document.getElementById('res-warning');
                var elError   = document.getElementById('res-error');
                if (elSuccess) elSuccess.innerText = response.accept_count != null ? response.accept_count : 0;
                if (elWarning) elWarning.innerText = response.review_count != null ? response.review_count : 0;
                if (elError)   elError.innerText   = response.reject_count != null ? response.reject_count : 0;

                // حفظ في المخزن المحلي
                var fname = selectedFile.name;
                // أخبر سكريبت upload.html باسم الملف
                if (typeof _lastUploadedFilename !== 'undefined') {
                    _lastUploadedFilename = fname;
                }
                if (response.results && response.results.length > 0) {
                    // حفظ النتائج الحقيقية من الباك إند
                    RassadAPI.store.saveMany(response.results, fname);
                } else {
                    // الباك إند ما رجع results — نصنع سجلات من الأعداد
                    var ac = response.accept_count || 0;
                    var rv = response.review_count || 0;
                    var rj = response.reject_count || 0;
                    var total = ac + rv + rj;
                    for (var i = 0; i < total; i++) {
                        var dec, score;
                        if (i < ac)        { dec = 'Accept'; score = 95; }
                        else if (i < ac+rv){ dec = 'Review'; score = 60; }
                        else               { dec = 'Reject'; score = 25; }
                        RassadAPI.store.save({
                            final_score: score,
                            rules_score: score,
                            nlp_score: null,
                            allam_score: null,
                            decision: dec,
                            violations: dec === 'Reject' ? [{ rule_id: 'FILE-ERR', layer: 'Rules', message_ar: 'سجل مرفوض من ملف ' + fname }]
                                      : dec === 'Review' ? [{ rule_id: 'FILE-WARN', layer: 'NLP', message_ar: 'سجل يحتاج مراجعة من ملف ' + fname }]
                                      : [],
                            explanation: ''
                        }, 'excel:' + fname);
                    }
                }

                if (typeof showToast === 'function')
                    showToast('تم إرسال الملف وفحصه بنجاح ✓', 'success');

            } catch(err) {
                console.error(err);
                if (typeof showToast === 'function')
                    showToast('تعذّر الاتصال بالخادم — يرجى المحاولة لاحقاً.', 'error');
            } finally {
                submitBtn.disabled    = false;
                submitBtn.textContent = 'إرسال الملف للفحص';
            }
        });
    }

    // ④ زر الحذف
    if (clearBtn) {
        clearBtn.addEventListener('click', function() { clearFile(); });
    }
})();

// ==========================================
// 4. لوحة التحكم — تحميل الإحصائيات
// ==========================================
async function loadDashboardStats() {
    const statTotal  = document.getElementById('stat-total');
    const statAccept = document.getElementById('stat-accept');
    const statReview = document.getElementById('stat-review');
    const statReject = document.getElementById('stat-reject');

    if (!statAccept && !statReview && !statReject) return; // ليست صفحة لوحة التحكم

    try {
        const stats = await RassadAPI.getStats();
        if (statTotal)  statTotal.innerText  = (stats.total_records ?? 0).toLocaleString('ar-SA');
        if (statAccept) statAccept.innerText = (stats.accept_count  ?? 0).toLocaleString('ar-SA');
        if (statReview) statReview.innerText = (stats.review_count  ?? 0).toLocaleString('ar-SA');
        if (statReject) statReject.innerText = (stats.reject_count  ?? 0).toLocaleString('ar-SA');
    } catch (e) {
        console.error("خطأ في تحميل الإحصائيات:", e);
    }
}

// ==========================================
// 5. تحميل الفوتر الموحد
// ==========================================
function loadFooter() {
    const footerPlaceholder = document.getElementById('footer-placeholder');
    if (!footerPlaceholder) return;

    fetch('footer.html')
        .then(r => r.text())
        .then(data => { footerPlaceholder.innerHTML = data; })
        .catch(() => {
            // الفوتر اختياري — لا توقف الصفحة
        });
}

document.addEventListener('DOMContentLoaded', function() {
    loadFooter();
    loadDashboardStats();
});