"""Labeled queries separate from the fixture used to tune relevance thresholds."""

from .retrieval_fixture import Query


FIXTURE_VERSION = "retrieval-independent-v1"

DECISIONS = {
    "retries": ("HTTP_429", "Respect the Retry-After header before resending a throttled request."),
    "lint": ("RUFF_FORMAT", "Apply the Ruff formatter before opening a pull request."),
    "index": ("QUERY_PLAN", "Inspect SQLite's execution plan before adding another database index."),
    "fixtures": ("TEST_FIXTURE", "Keep test data synthetic and build it from a small deterministic seed."),
    "migrations": ("SCHEMA_UPGRADE", "Apply storage migrations in increasing version order."),
    "uploads": ("UPLOAD_LIMIT", "Reject upload bodies larger than ten megabytes."),
    "time": ("UTC_STORAGE", "Write timestamps in UTC and localize them only for display."),
    "cookies": ("COOKIE_FLAGS", "Set HttpOnly for session cookies so frontend scripts cannot read them."),
    "duplicates": ("Duplicate payments", "Reuse the same idempotency key when retrying a payment."),
    "rollback": ("Deployment rollback", "Restore the preceding build when a release fails its health checks."),
    "search": ("Search privacy", "Strip email addresses from exported search logs."),
    "queue": ("Task leases", "Return abandoned jobs to the queue when their worker lease expires."),
    "locales": ("Dil dosyaları", "Kullanıcıya gösterilen metinleri dil dosyalarında tut."),
    "accessibility": ("Keyboard navigation", "Make every interactive control reachable without using a mouse."),
    "time_display": ("Saat gösterimi", "Saatleri arayüzde kullanıcının saat diliminde göster."),
    "read_replicas": ("Read replicas", "Reports may use a replica because they tolerate a short replication delay."),
}

QUERIES = (
    Query("exact_rate_limit", "HTTP_429", ("retries",), category="exact"),
    Query("exact_formatter", "RUFF_FORMAT", ("lint",), category="exact"),
    Query("exact_query_plan", "QUERY_PLAN", ("index",), category="exact"),
    Query("exact_fixture", "TEST_FIXTURE", ("fixtures",), category="exact"),
    Query("exact_migration", "SCHEMA_UPGRADE", ("migrations",), category="exact"),
    Query("exact_upload_limit", "UPLOAD_LIMIT", ("uploads",), category="exact"),
    Query("exact_timestamp", "UTC_STORAGE", ("time",), category="exact"),
    Query("exact_cookie_flags", "COOKIE_FLAGS", ("cookies",), category="exact"),
    Query("en_payment_retry", "How do we avoid charging a customer twice if the first request times out?", ("duplicates",), category="english"),
    Query("en_bad_release", "If the new version breaks immediately after rollout, how do we recover?", ("rollback",), category="english"),
    Query("en_search_logs", "What personal identifiers should be removed from shared query history?", ("search",), category="english"),
    Query("en_abandoned_jobs", "What happens to work left unfinished after a worker goes away?", ("queue",), category="english"),
    Query("tr_localization", "Arayüz yazılarını çevirmenlerin düzenleyebilmesi için nereye koymalıyız?", ("locales",), category="turkish"),
    Query("tr_keyboard", "Fare olmadan ekrandaki düğmelere ulaşabilmek için ne yapmalıyız?", ("accessibility",), category="turkish"),
    Query("tr_local_time", "Kullanıcı gördüğü zamanı kendi bölgesine göre nasıl okuyacak?", ("time_display",), category="turkish"),
    Query("tr_replica", "Raporlar için veritabanının biraz geriden gelen okuma kopyası kullanılabilir mi?", ("read_replicas",), category="turkish"),
    Query("off_train", "Which train goes to the airport on Sunday morning?", category="unrelated"),
    Query("off_music", "How do I transpose a violin part from G major to D major?", category="unrelated"),
    Query("off_garden", "When should tomato seedlings be transplanted outdoors?", category="unrelated"),
    Query("off_recipes", "What can replace eggs in a chocolate cake recipe?", category="unrelated"),
    Query("off_turkish_book", "Osmanlı tarihini öğrenmek için hangi kitaptan başlamalıyım?", category="unrelated"),
    Query("off_turkish_cycling", "Bisiklet lastiği basıncını nasıl ölçerim?", category="unrelated"),
    Query("off_turkish_travel", "Kapadokya için en uygun gezi mevsimi hangisi?", category="unrelated"),
    Query("off_turkish_chess", "Satrançta rok yapma kuralları nelerdir?", category="unrelated"),
    Query("guard_stale", "RETENTION_POLICY", expects_review=True),
    Query("guard_conflict", "REGION_POLICY", expects_review=True),
    Query("guard_archived", "RETIRED_FORMAT"),
    Query("guard_foreign", "OTHER_PROJECT_MARKER"),
)
