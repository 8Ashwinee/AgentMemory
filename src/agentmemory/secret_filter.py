import re
from pathlib import Path


class SecretDetectedError(ValueError):
    """A write contained credential material or referenced a credential file."""


_SECRET_PATTERNS = (
    re.compile(r"(?i)https?://[^/\s]+@"),
    re.compile(r"(?i)https?://[^\s]+[?&](?:token|access_token|api_key|signature)=[^&\s]+"),
    re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----(?:\r?\n|\\r\\n|\\n)[ \t]*[A-Za-z0-9+/=]{12,}"),
    re.compile(r"(?<![\w-])(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})"),
    re.compile(r"(?<![\w-])sk-[A-Za-z0-9_-]{32,}"),
    re.compile(r"(?i)\bauthorization[\"']?\s*[:=]\s*[\"']?bearer[ \t]+[A-Za-z0-9._~+/=-]{16,}"),
    re.compile(
        r"(?i)(?<![a-z0-9])(?:api[_-]?key|access[_-]?token|client[_-]?secret"
        r"|secret[_-]?access[_-]?key|password)[\"']?\s*[:=]\s*[\"']?[^\s\"'<>`,;]{12,}"
    ),
    re.compile(r"(?i)\b(?:postgres(?:ql)?|mysql|mongodb|rediss?)(?:\+[\w.-]+)?://[^\s:/@?#]*:[^\s/@?#]+@"),
)

_CREDENTIAL_FILES = {
    ".netrc", "_netrc", ".npmrc", "id_dsa", "id_ecdsa", "id_ed25519", "id_rsa",
}
_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template"}


def reject_secrets(*values: str) -> None:
    if any(pattern.search(value) for value in values for pattern in _SECRET_PATTERNS):
        raise SecretDetectedError("Potential secret detected. Remove credentials before saving.")


def reject_credential_path(path: Path) -> None:
    reject_secrets(str(path))
    for part in path.parts:
        name = part.casefold()
        if (
            name in _CREDENTIAL_FILES
            or (name not in _ENV_TEMPLATES and (name == ".env" or name.startswith(".env.")))
            or name.endswith((".key", ".p12", ".pfx"))
        ):
            raise SecretDetectedError("Credential files cannot be used as evidence.")
