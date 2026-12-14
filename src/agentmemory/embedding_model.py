import hashlib
import os
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from .project import default_database_path


MODEL_REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
MODEL_URL = f"https://huggingface.co/Xenova/multilingual-e5-small/resolve/{MODEL_REVISION}"
MODEL_FILE = "onnx/model_quantized.onnx"
TOKENIZER_FILE = "tokenizer.json"
MAX_INFERENCE_THREADS = 3
ARTIFACTS = {
    MODEL_FILE: "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    TOKENIZER_FILE: "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}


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
            options.intra_op_num_threads = min(MAX_INFERENCE_THREADS, os.cpu_count() or 1)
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
