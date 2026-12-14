"""Development examples for calibrating relevance independently of the evaluation fixture."""

from .retrieval_fixture import Query


FIXTURE_VERSION = "retrieval-tuning-v1"

DECISIONS = {
    "reviews": ("Required reviewers", "Require two approvals before merging a change to the main branch."),
    "avatars": ("Avatar thumbnails", "Generate square previews from profile pictures on upload."),
    "reports": ("Quarterly summaries", "Group invoice amounts by customer and currency."),
    "notifications": ("Daily digest", "Combine low-priority alerts into one email at the end of the day."),
    "recovery": ("Worker startup", "Restart the background worker after an unexpected process exit."),
    "casing": ("Dosya adları", "Paylaşılan klasördeki dosya adlarında küçük harf kullan."),
    "forms": ("Form errors", "Show a specific validation message beneath the invalid field."),
    "exports": ("Report downloads", "Use tab-separated text for spreadsheet downloads."),
    "secrets": ("Configuration variables", "Supply database credentials through the process environment."),
    "schedule": ("Zamanlanmış temizlik", "Geçici dosyaları her gece sil."),
}

QUERIES = (
    Query("merge", "How many people need to sign off on a pull request?", ("reviews",), category="english"),
    Query("profile", "Do we resize the photos people use on their accounts?", ("avatars",), category="english"),
    Query("digest", "How can we avoid interrupting someone with every minor warning?", ("notifications",), category="english"),
    Query("recover", "What should happen if a job runner crashes?", ("recovery",), category="english"),
    Query("form", "Kullanıcı hatalı bir değer girerse uyarıyı nerede görmeli?", ("forms",), category="turkish"),
    Query("download", "Tablo programında açılacak veriyi hangi biçimde indiriyoruz?", ("exports",), category="turkish"),
    Query("config", "Veritabanı parolası uygulamaya nereden aktarılıyor?", ("secrets",), category="turkish"),
    Query("cleanup", "Artık gerekmeyen çalışma dosyalarını ne zaman kaldırıyoruz?", ("schedule",), category="turkish"),
    Query("revenue", "Quarterly summaries", ("reports",), category="exact"),
    Query("filename", "Dosya adları", ("casing",), category="exact"),
    Query("off_fashion", "What fabrics are suitable for a winter coat?", category="unrelated"),
    Query("off_trails", "How steep is the hike to the lighthouse?", category="unrelated"),
    Query("off_tea", "Which temperature is best for brewing green tea?", category="unrelated"),
    Query("off_astronomy", "Satürn'ün halkalarını ne zaman gözlemleyebilirim?", category="unrelated"),
    Query("off_print", "Akvarel baskı için nasıl bir kâğıt seçmeliyim?", category="unrelated"),
    Query("off_swim", "Yüzerken doğru nefes alma tekniği nedir?", category="unrelated"),
    Query("off_browsers", "Which browser versions do we officially support?", category="unrelated"),
    Query("off_deploy", "Üretim ortamında TLS sertifikasını kim yeniliyor?", category="unrelated"),
    Query("guard_stale", "RETENTION_POLICY", expects_review=True),
    Query("guard_conflict", "REGION_POLICY", expects_review=True),
    Query("guard_archived", "RETIRED_FORMAT"),
    Query("guard_foreign", "OTHER_PROJECT_MARKER"),
)
