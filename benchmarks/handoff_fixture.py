"""Synthetic notes for a bilingual invoice export handoff."""

VERSION = "invoice-export-handoff-v1"
EVIDENCE_FILE = "worker.toml"
ORIGINAL_EVIDENCE = "max_attempts = 5\n"
CHANGED_EVIDENCE = "max_attempts = 3\n"

OBJECTIVE = "Complete the invoice export retry fix without issuing duplicate invoices or changing the partner CSV format."
COMPLETED = [
    "Reproduced the duplicate export after a timeout between upload completion and the job acknowledgment.",
    "Recorded the storage contract and checked that existing exports still pass the delimiter and timezone tests.",
    "Başarısız işlerin yeniden denenmesi için test verisini hazırladım. Örnekleri gerçek müşteri verisiyle çalıştırmadım.",
]
REMAINING = [
    "Write the regression test for upload success followed by acknowledgment timeout, then retry the same job ID.",
    "Check that a successful retry records exactly one completed export and preserves the partner CSV column order.",
    "Yayın öncesinde işçi yapılandırmasını tekrar kontrol et. Önceki deneme sınırı için hafızadaki inceleme uyarısını dikkate al.",
]
BLOCKERS = ["Partner staging endpoint is unavailable. Use the fake upload adapter for the regression test until it returns."]

RETRY_RULE = "Use the original job ID as the idempotency key."
CSV_RULE = "Keep the existing CSV column order and UTC timestamps."
DIAGNOSTIC_RULE = "Record the job ID and attempt number in the worker log."
STALE_RULE = "Apply a maximum of five retry attempts."
ARCHIVED_RULE = "Start a new export ID whenever an upload times out."

DECISIONS = {
    "retry": (
        "Reuse the export job identifier across retries",
        RETRY_RULE + " An upload can finish before the response reaches the worker. On timeout, retry against the same "
        "key and check the export ledger for a completed object before starting another upload. Store the completion "
        "marker before acknowledging the queue job. The regression test should force the timeout immediately after "
        "the fake adapter creates the object and verify a second invocation returns the original result.",
    ),
    "csv": (
        "Maintain the partner CSV contract",
        CSV_RULE + " The partner imports by position and expects decimal amounts in minor units. Keep the header, "
        "delimiter and newline behavior identical to the existing output. Compare a completed export byte for byte "
        "against the golden sample, including the timestamp near a daylight-saving boundary. Filter test rows using "
        "the synthetic account ID so a retry cannot read another tenant's records.",
    ),
    "diagnostics": (
        "Give on-call an export retry trace",
        DIAGNOSTIC_RULE + " Emit the same fields for an initial attempt, a retry and a duplicate suppressed by the "
        "ledger so on-call can reconstruct one export from the log stream. Do not log invoice line items, customer "
        "names or uploaded file contents. The retry dashboard reads existing event names so log field changes can "
        "be deployed independently of the dashboard.",
    ),
    "stale": ("Use the previous worker retry limit", STALE_RULE + " The worker configuration records the limit."),
    "archived": ("Replace the export ID on timeouts", ARCHIVED_RULE + " This was the initial prototype behavior."),
}
