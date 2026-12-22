"""Lightweight tests for src/train.py helpers (no model download / training)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
import torch
from datasets import Dataset

import config
import db
import train


def test_compute_metrics_perfect_predictions() -> None:
    p = SimpleNamespace(
        predictions=np.array([[0.9, 0.1], [0.2, 0.8], [0.7, 0.3]]),
        label_ids=np.array([0, 1, 1]),
    )
    result = train.compute_metrics(p)
    assert result["accuracy"] == 2 / 3
    assert result["precision"] == 1.0
    assert result["recall"] == 0.5
    assert result["f1"] == 2 / 3
    assert 0.0 <= result["macro_f1"] <= 1.0
    assert set(result) == {"accuracy", "precision", "recall", "f1", "macro_f1"}


def test_classification_stats_confusion_matrix() -> None:
    predictions = np.array([1, 1, 0, 0])
    labels = np.array([1, 0, 1, 0])
    stats = train._classification_stats(predictions, labels)
    assert stats["accuracy"] == 0.5
    assert stats["precision"] == 0.5
    assert stats["recall"] == 0.5
    assert stats["f1"] == 0.5
    assert stats["macro_f1"] == 0.5
    assert train._confusion_counts(predictions, labels) == {
        "tn": 1,
        "fp": 1,
        "fn": 1,
        "tp": 1,
    }


def test_classification_stats_zero_division() -> None:
    stats = train._classification_stats(np.array([0, 0]), np.array([0, 0]))
    assert stats["precision"] == 0.0
    assert stats["recall"] == 0.0
    assert stats["f1"] == 0.0
    assert stats["macro_f1"] == 0.5
    assert stats["accuracy"] == 1.0


def test_build_training_args_constructs() -> None:
    args = train.build_training_args()
    assert args.num_train_epochs == 3
    assert args.per_device_train_batch_size == 16


def test_eval_split_fraction_sane() -> None:
    assert 0.0 < train.EVAL_SPLIT_FRACTION < 1.0


def test_train_model_writes_metrics_and_metadata(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any, tmp_db: Any
) -> None:
    model_dir = tmp_path / "scam_detector"
    monkeypatch.setattr(config, "MODEL_DIR", model_dir)

    class SaveableTokenizer:
        def save_pretrained(self, path: str) -> None:
            Path(path, "tokenizer.json").write_text("{}", encoding="utf-8")

    class SaveableModel(torch.nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.layer = torch.nn.Linear(1, 1)

        def save_pretrained(self, path: str) -> None:
            Path(path, "model.bin").write_bytes(b"weights")

    tokenizer = SaveableTokenizer()
    model = SaveableModel()
    dataset = Dataset.from_dict(
        {"text": [f"example {i}" for i in range(20)], "label": [i % 2 for i in range(20)]}
    )
    captured: dict[str, Any] = {}

    class FakeTrainer:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

        def train(self) -> None:
            captured["trained"] = True

        def predict(self, eval_ds: Any) -> SimpleNamespace:
            captured["eval_rows"] = len(eval_ds)
            return SimpleNamespace(
                predictions=np.array([[0.9, 0.1], [0.1, 0.9]]),
                label_ids=np.array([0, 1]),
            )

    monkeypatch.setattr(train, "get_tokenizer_and_model", lambda: (tokenizer, model))
    monkeypatch.setattr(train, "load_and_prepare_dataset", lambda: dataset)
    monkeypatch.setattr(
        train,
        "tokenize_dataset",
        lambda ds, tokenizer=None: ds.remove_columns(["text"]),
    )
    monkeypatch.setattr(train, "Trainer", FakeTrainer)

    returned_model, returned_tokenizer, model_path = train.train_model()

    assert returned_model is model
    assert returned_tokenizer is tokenizer
    assert model_path == str(model_dir)
    assert captured["trained"] is True
    assert captured["eval_rows"] == 2
    assert isinstance(captured["data_collator"], train.DataCollatorWithPadding)
    assert captured["compute_metrics"] is train.compute_metrics

    metrics = json.loads((model_dir / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["model_name"] == config.MODEL_NAME
    assert metrics["dataset_version"] == config.DATASET_VERSION
    assert metrics["training_epochs"] == 3
    assert metrics["eval_examples"] == 2
    assert metrics["accuracy"] == 1.0
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
    assert metrics["f1"] == 1.0
    assert metrics["macro_f1"] == 1.0
    assert metrics["tn"] == 1
    assert metrics["fp"] == 0
    assert metrics["fn"] == 0
    assert metrics["tp"] == 1
    assert (model_dir / "model.bin").is_file()
    assert (model_dir / "tokenizer.json").is_file()

    with db.connection() as conn:
        row = conn.execute(
            "SELECT model_name, dataset_version, training_epochs, number_labels, accuracy "
            "FROM model_metadata"
        ).fetchone()
    assert tuple(row) == (config.MODEL_NAME, config.DATASET_VERSION, 3, 2, 1.0)


def test_train_model_returns_existing_model_without_training(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    model_dir = tmp_path / "existing"
    model_dir.mkdir()
    monkeypatch.setattr(config, "MODEL_DIR", model_dir)
    model: Any = object()
    tokenizer: Any = object()
    monkeypatch.setattr(train, "get_tokenizer_and_model", lambda: (tokenizer, model))

    def fail_if_called(**kwargs: Any) -> None:
        raise AssertionError("Trainer must not be constructed when weights exist")

    monkeypatch.setattr(train, "Trainer", fail_if_called)

    returned_model, returned_tokenizer, path = train.train_model(retrain=False)
    assert returned_model is model
    assert returned_tokenizer is tokenizer
    assert path == str(model_dir)


def test_train_model_retrain_merges_feedback_without_index_column(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any, tmp_db: Any
) -> None:
    model_dir = tmp_path / "retrain"
    monkeypatch.setattr(config, "MODEL_DIR", model_dir)
    dataset = Dataset.from_dict({"text": [f"example {i}" for i in range(20)], "label": [0] * 20})
    seen_columns: list[list[str]] = []

    class SaveableTokenizer:
        def save_pretrained(self, path: str) -> None:
            Path(path, "tokenizer.json").write_text("{}", encoding="utf-8")

    class SaveableModel(torch.nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.layer = torch.nn.Linear(1, 1)

        def save_pretrained(self, path: str) -> None:
            Path(path, "model.bin").write_bytes(b"weights")

    def fake_tokenize(ds: Dataset, tokenizer: Any = None) -> Dataset:
        seen_columns.append(list(ds.column_names))
        return ds.remove_columns(["text"])

    class FakeTrainer:
        def __init__(self, **kwargs: Any) -> None:
            pass

        def train(self) -> None:
            pass

        def predict(self, eval_ds: Any) -> SimpleNamespace:
            n = len(eval_ds)
            return SimpleNamespace(
                predictions=np.tile([0.9, 0.1], (n, 1)),
                label_ids=np.zeros(n, dtype=int),
            )

    monkeypatch.setattr(
        train, "get_tokenizer_and_model", lambda: (SaveableTokenizer(), SaveableModel())
    )
    monkeypatch.setattr(train, "load_and_prepare_dataset", lambda: dataset)
    monkeypatch.setattr(train, "tokenize_dataset", fake_tokenize)
    monkeypatch.setattr(
        train.db,
        "load_feedback_data",
        lambda: [{"text": "brand new scam", "label": 1}, {"text": "example 1", "label": 1}],
    )
    monkeypatch.setattr(train, "Trainer", FakeTrainer)

    train.train_model(retrain=True)

    assert seen_columns
    assert "text" in seen_columns[0]
    assert "label" in seen_columns[0]
    assert "__index_level_0__" not in seen_columns[0]
