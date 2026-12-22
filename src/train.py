"""Train (or retrain with user feedback) the DistilBERT scam detector."""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
from datasets import Dataset
from transformers import (
    DataCollatorWithPadding,
    DistilBertForSequenceClassification,
    DistilBertTokenizer,
    Trainer,
    TrainingArguments,
    get_linear_schedule_with_warmup,
)

import config
import db
from dataset_setup import load_and_prepare_dataset, tokenize_dataset

logger = logging.getLogger(__name__)

EVAL_SPLIT_FRACTION = 0.1  # fraction of the dataset held out for evaluation


def _safe_div(numerator: float, denominator: float) -> float:
    return float(numerator / denominator) if denominator else 0.0


def _confusion_counts(predictions: np.ndarray, labels: np.ndarray) -> dict[str, int]:
    """Return tn/fp/fn/tp counts for the positive class (label 1)."""
    preds = np.asarray(predictions)
    refs = np.asarray(labels)
    return {
        "tn": int(np.sum((preds == 0) & (refs == 0))),
        "fp": int(np.sum((preds == 1) & (refs == 0))),
        "fn": int(np.sum((preds == 0) & (refs == 1))),
        "tp": int(np.sum((preds == 1) & (refs == 1))),
    }


def _classification_stats(predictions: np.ndarray, labels: np.ndarray) -> dict[str, float]:
    """Return accuracy, precision, recall, F1 (positive class) and macro F1."""
    counts = _confusion_counts(predictions, labels)
    tp, fp, fn, tn = counts["tp"], counts["fp"], counts["fn"], counts["tn"]
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    f1 = _safe_div(2 * precision * recall, precision + recall)
    precision_neg = _safe_div(tn, tn + fn)
    recall_neg = _safe_div(tn, tn + fp)
    f1_neg = _safe_div(2 * precision_neg * recall_neg, precision_neg + recall_neg)
    macro_f1 = (f1 + f1_neg) / 2
    accuracy = _safe_div(tp + tn, len(labels))
    return {
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "macro_f1": macro_f1,
    }


def compute_metrics(p: Any) -> dict[str, float]:
    predictions = np.argmax(p.predictions, axis=-1)
    return _classification_stats(predictions, p.label_ids)


def get_tokenizer_and_model() -> tuple[DistilBertTokenizer, DistilBertForSequenceClassification]:
    tokenizer_source = str(config.MODEL_DIR) if config.MODEL_DIR.exists() else config.MODEL_NAME
    tokenizer = DistilBertTokenizer.from_pretrained(
        tokenizer_source, cache_dir=str(config.CACHE_DIR)
    )
    if config.MODEL_DIR.exists():
        model = DistilBertForSequenceClassification.from_pretrained(str(config.MODEL_DIR))
        logger.info("Loaded fine-tuned model from %s", config.MODEL_DIR)
    else:
        model = DistilBertForSequenceClassification.from_pretrained(
            config.MODEL_NAME, num_labels=2, cache_dir=str(config.CACHE_DIR)
        )
        logger.info("Loaded pre-trained model %s", config.MODEL_NAME)
    return tokenizer, model


def build_training_args() -> TrainingArguments:
    """Build the Trainer arguments without coupling them to training."""
    return TrainingArguments(
        output_dir=str(config.PROJECT_ROOT / "results"),
        eval_strategy="epoch",
        per_device_train_batch_size=16,
        per_device_eval_batch_size=16,
        num_train_epochs=3,
        save_strategy="epoch",
        logging_steps=10,
        report_to="none",
        learning_rate=2e-5,
        weight_decay=0.01,
    )


def train_model(
    retrain: bool = False,
) -> tuple[DistilBertForSequenceClassification, DistilBertTokenizer, str]:
    """Train the scam detector, optionally folding in human feedback.

    With ``retrain=False`` and existing fine-tuned weights this is a no-op
    that just returns the saved model.
    """
    tokenizer, model = get_tokenizer_and_model()

    if not retrain and config.MODEL_DIR.exists():
        logger.info("Existing trained model found at %s; nothing to do.", config.MODEL_DIR)
        return model, tokenizer, str(config.MODEL_DIR)

    logger.info("Training / retraining model...")
    db.init_db()
    dataset = load_and_prepare_dataset()
    dataset = dataset.train_test_split(test_size=EVAL_SPLIT_FRACTION, seed=42)
    train_dataset = dataset["train"]
    eval_dataset = dataset["test"]

    if retrain:
        feedback_examples = db.load_feedback_data()
        if feedback_examples:
            logger.info("Loaded %d feedback records.", len(feedback_examples))
            initial_train_df = train_dataset.to_pandas()
            feedback_df = pd.DataFrame(feedback_examples)
            combined_df = pd.concat([initial_train_df, feedback_df], ignore_index=True)
            combined_df = combined_df.drop_duplicates(subset=["text"])
            train_dataset = Dataset.from_pandas(combined_df, preserve_index=False)
            logger.info("Combined training dataset size: %d", len(train_dataset))
        else:
            logger.info("No feedback data found; retraining on the base dataset only.")

    tokenized_train_dataset = tokenize_dataset(train_dataset, tokenizer=tokenizer)
    tokenized_eval_dataset = tokenize_dataset(eval_dataset, tokenizer=tokenizer)

    training_args = build_training_args()

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=training_args.learning_rate,
        weight_decay=training_args.weight_decay,
    )
    num_training_steps = math.ceil(
        len(tokenized_train_dataset)
        * training_args.num_train_epochs
        / training_args.per_device_train_batch_size
    )
    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=0,
        num_training_steps=num_training_steps,
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=tokenized_train_dataset,
        eval_dataset=tokenized_eval_dataset,
        data_collator=DataCollatorWithPadding(tokenizer=tokenizer),
        compute_metrics=compute_metrics,
        optimizers=(optimizer, scheduler),
    )

    trainer.train()
    model_dir = Path(str(config.MODEL_DIR))
    model_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(model_dir))
    tokenizer.save_pretrained(str(model_dir))

    prediction_output = trainer.predict(tokenized_eval_dataset)
    labels = np.asarray(prediction_output.label_ids)
    predictions = np.argmax(prediction_output.predictions, axis=-1)
    stats = _classification_stats(predictions, labels)
    confusion = _confusion_counts(predictions, labels)
    metrics_payload: dict[str, Any] = {
        "model_name": config.MODEL_NAME,
        "dataset_version": config.DATASET_VERSION,
        "training_epochs": training_args.num_train_epochs,
        "eval_examples": len(eval_dataset),
        **stats,
        **confusion,
    }
    (model_dir / "metrics.json").write_text(
        json.dumps(metrics_payload, indent=2) + "\n", encoding="utf-8"
    )

    accuracy = stats["accuracy"]
    with db.connection() as database:
        database.execute(
            """
            INSERT INTO model_metadata (model_name, dataset_version, training_epochs, number_labels, accuracy)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                config.MODEL_NAME,
                config.DATASET_VERSION,
                training_args.num_train_epochs,
                2,
                accuracy,
            ),
        )
        database.commit()

    logger.info("Model saved to %s", config.MODEL_DIR)
    return model, tokenizer, str(config.MODEL_DIR)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    train_model(retrain=False)
