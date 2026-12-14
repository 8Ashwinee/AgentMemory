import hashlib
import heapq
import math
import os
import sqlite3
from contextlib import closing
from functools import lru_cache
from itertools import batched
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from .project import default_database_path
from .storage import (
    SearchDocument,
    SearchMatch,
    decision_search_match,
    get_decision,
    list_search_documents,
    search_decisions,
)

MODEL_REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
MODEL_URL = f"https://huggingface.co/Xenova/multilingual-e5-small/resolve/{MODEL_REVISION}"
MODEL_FILE = "onnx/model_quantized.onnx"
TOKENIZER_FILE = "tokenizer.json"
ARTIFACTS = {
    MODEL_FILE: "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    TOKENIZER_FILE: "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}
MAX_DOCUMENT_CHARACTERS = 8192
BATCH_SIZE = 16
RRF_RANK_CONSTANT = 60


class SemanticSearchError(Exception):
    """The local semantic model could not be prepared or run."""


def model_directory() -> Path:
    configured = os.environ.get("AGENTMEMORY_MODEL_DIR")
    if configured:
        return Path(configured).expanduser().resolve()
    return default_database_path().parent / "models" / f"multilingual-e5-small-{MODEL_REVISION[:7]}"


def _verified(path: Path, digest: str) -> bool:
    try:
        with path.open("rb") as artifact:
            return hashlib.file_digest(artifact, "sha256").hexdigest() == digest
    except FileNotFoundError:
        return False


def download_model() -> Path:
    """Install pinned public artifacts without reading the memory database."""
    directory = model_directory()
    try:
        for artifact, digest in ARTIFACTS.items():
            target = directory / artifact
            if _verified(target, digest):
                continue
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with TemporaryDirectory(dir=target.parent) as staging:
                partial = Path(staging) / target.name
                with urlopen(f"{MODEL_URL}/{artifact}", timeout=30) as source, partial.open("wb") as output:
                    downloaded = 0
                    while chunk := source.read(1024 * 1024):
                        downloaded += len(chunk)
                        if downloaded > 150 * 1024 * 1024:
                            raise SemanticSearchError("The model download exceeded the expected size.")
                        output.write(chunk)
                if not _verified(partial, digest):
                    raise SemanticSearchError("The model download failed its SHA-256 check.")
                partial.replace(target)
    except OSError as error:
        raise SemanticSearchError("Could not download the local model. Check connectivity and retry.") from error
    return directory


class _LocalEncoder:
    def __init__(self, directory: Path) -> None:
        try:
            import numpy as np
            import onnxruntime
            from tokenizers import Tokenizer
        except ImportError as error:
            raise SemanticSearchError("Install semantic support with 'uv sync --extra semantic'.") from error

        if not all(_verified(directory / artifact, digest) for artifact, digest in ARTIFACTS.items()):
            raise SemanticSearchError("Model files are missing or invalid. Run 'agentmemory semantic-setup'.")
        try:
            self.tokenizer = Tokenizer.from_file(str(directory / TOKENIZER_FILE))
            self.tokenizer.enable_truncation(max_length=512)
            self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
            onnxruntime.disable_telemetry_events()
            options = onnxruntime.SessionOptions()
            options.intra_op_num_threads = 2
            options.log_severity_level = 3
            self.session = onnxruntime.InferenceSession(
                str(directory / MODEL_FILE), sess_options=options, providers=["CPUExecutionProvider"]
            )
            self.input_names = {item.name for item in self.session.get_inputs()}
        except Exception as error:
            raise SemanticSearchError("Could not load the local semantic model.") from error
        self.np = np

    def encode(self, texts: list[str]):
        try:
            tokenized = self.tokenizer.encode_batch(texts)
            mask = self.np.asarray([item.attention_mask for item in tokenized], dtype=self.np.int64)
            inputs = {
                "input_ids": self.np.asarray([item.ids for item in tokenized], dtype=self.np.int64),
                "attention_mask": mask,
                "token_type_ids": self.np.asarray([item.type_ids for item in tokenized], dtype=self.np.int64),
            }
            hidden, = self.session.run(
                ["last_hidden_state"], {name: inputs[name] for name in self.input_names}
            )
            pooled = (hidden * mask[:, :, None].astype(hidden.dtype)).sum(axis=1) / mask.sum(axis=1)[:, None]
            norms = self.np.linalg.norm(pooled, axis=1, keepdims=True)
            if not self.np.isfinite(norms).all() or (norms == 0).any():
                raise ValueError("Invalid embedding norm.")
            return pooled / norms
        except Exception as error:
            raise SemanticSearchError("Could not run the local semantic model.") from error


@lru_cache(maxsize=1)
def _load_encoder(directory: Path) -> _LocalEncoder:
    return _LocalEncoder(directory)


def _rank_semantic(documents: list[SearchDocument], query: str, limit: int) -> list[SearchDocument]:
    encoder = _load_encoder(model_directory())
    query_vector = encoder.encode([f"query: {query}"])[0]

    def scored_documents():
        for batch in batched(documents, BATCH_SIZE):
            vectors = encoder.encode([
                f"passage: {title}\n{body}"[:MAX_DOCUMENT_CHARACTERS] for _, title, body in batch
            ])
            for document, vector in zip(batch, vectors, strict=True):
                score = float(vector @ query_vector)
                if math.isfinite(score):
                    yield score, document

    return [
        document
        for _, document in heapq.nlargest(limit, scored_documents(), key=lambda item: (item[0], -item[1][0]))
    ]


def _fuse_rankings(lexical: list[SearchDocument], semantic: list[SearchDocument]) -> list[SearchDocument]:
    """Fuse the ranks with equal weights and keep one result per decision ID."""
    documents = {}
    scores: dict[int, float] = {}
    lexical_ranks = {document[0]: rank for rank, document in enumerate(lexical, start=1)}
    for ranking in (lexical, semantic):
        for rank, document in enumerate(ranking, start=1):
            decision_id = document[0]
            documents[decision_id] = document
            scores[decision_id] = scores.get(decision_id, 0.0) + 1 / (RRF_RANK_CONSTANT + rank)

    ordered_ids = sorted(
        scores, key=lambda decision_id: (-scores[decision_id], lexical_ranks.get(decision_id, math.inf), decision_id)
    )
    return [documents[decision_id] for decision_id in ordered_ids]


def semantic_search(
    db_uri: str, project_id: str, query: str, limit: int, *,
    archived: bool = False, hybrid: bool = False,
) -> list[SearchMatch]:
    query = query.strip()
    if not query or len(query) > 512:
        raise ValueError("Semantic search requires 1–512 query characters.")
    if not 1 <= limit <= 100:
        raise ValueError("Search limit must be between 1 and 100.")

    candidate_limit = min(100, max(20, 4 * limit)) if hybrid else limit
    lexical: list[SearchDocument] = []
    with closing(sqlite3.connect(db_uri, uri=True)) as connection:
        connection.execute("BEGIN")
        documents = list_search_documents(connection, project_id, archived=archived)
        if not documents:
            return []
        if hybrid:
            lexical = [
                (int(row["id"]), str(row["title"]), str(row["body"]))
                for row in search_decisions(
                    connection, project_id=project_id, query=query, limit=candidate_limit,
                    archived=archived, strict_query=False,
                )
            ]

    ranked = _rank_semantic(documents, query, candidate_limit)
    if hybrid:
        ranked = _fuse_rankings(lexical, ranked)
    matches = []
    with closing(sqlite3.connect(db_uri, uri=True)) as connection:
        connection.execute("BEGIN")
        for decision_id, title, body in ranked:
            current = get_decision(connection, project_id, decision_id, archived=archived)
            if current is not None and (current["title"], current["body"]) == (title, body):
                matches.append(decision_search_match(connection, project_id, current, archived=archived))
                if len(matches) == limit:
                    break
    return matches
