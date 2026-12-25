
import os
import logging
from contextlib import contextmanager
from pathlib import Path
import traceback

import torch

from trustextract_local.config import load_settings
from trustextract_local.models.base_model import BaseLocalModel

logger = logging.getLogger("trustextract.local.ner")
startup_logger = logging.getLogger("trustextract.local.ner.startup")


@contextmanager
def model_load_stage(name: str):
    startup_logger.info("stage=%s outcome=begin", name)
    try:
        yield
    except Exception as exc:
        startup_logger.error("stage=%s outcome=failed exception=%s\n%s",
                             name, type(exc).__name__, "".join(traceback.format_tb(exc.__traceback__)))
        raise
    else:
        startup_logger.info("stage=%s outcome=success", name)


class NerModel(BaseLocalModel):
    """Wrapper local pour le modèle XLM-RoBERTa de détection des PII."""

    def __init__(self, model_path: str | Path | None = None):
        self.settings = load_settings()

        self.model_path = (
            Path(model_path)
            if model_path
            else self.settings.ner_model_path
        )

        self.tokenizer = None
        self.model = None

    def _load_model(self):
        """Charge le tokenizer et le modèle depuis le disque, sans Internet."""

        if self.model is not None:
            return

        if self.model_path is None or not self.model_path.exists():
            raise FileNotFoundError(
                f"Modèle introuvable : {self.model_path}"
            )

        # Interdire les téléchargements depuis Hugging Face
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"

        from transformers import AutoTokenizer, AutoModelForTokenClassification

        with model_load_stage("tokenizer.load"):
            self.tokenizer = AutoTokenizer.from_pretrained(
                str(self.model_path),
                local_files_only=True,
            )

        with model_load_stage("xlm_roberta.load"):
            self.model = AutoModelForTokenClassification.from_pretrained(
                str(self.model_path),
                local_files_only=True,
            )
            # Utilisation du processeur (CPU)
            self.model.to("cpu")
            self.model.eval()

        print("Modèle chargé avec succès !")

    def predict(self, text: str) -> list[dict]:
        """Détecte les informations personnelles dans un texte."""

        if not isinstance(text, str):
            raise TypeError("Le texte doit être une chaîne de caractères.")

        if not text.strip():
            return []

        self._load_model()

        try:
            encoded = self.tokenizer(
                text,
                return_offsets_mapping=True,
                truncation=True,
                padding=True,
                max_length=512,
                stride=64,
                return_overflowing_tokens=True,
                return_tensors="pt",
            )
        except Exception as exc:
            # Only log non-content metadata. Tokenizer exception messages can
            # contain excerpts from the input, so deliberately omit them.
            logger.error(
                "ner_inference_failed stage=tokenizer_encode input_chars=%d exception_type=%s",
                len(text), type(exc).__name__,
            )
            raise
        offsets_by_window = encoded.pop("offset_mapping").tolist()
        encoded.pop("overflow_to_sample_mapping", None)
        input_ids = encoded.get("input_ids")
        logger.debug(
            "ner_tokenizer_encoded input_chars=%d windows=%d input_shape=%s input_keys=%s",
            len(text), len(offsets_by_window), tuple(input_ids.shape) if input_ids is not None else None,
            ",".join(sorted(encoded.keys())),
        )
        id2label = self.model.config.id2label
        findings = []

        model_input_keys = {"input_ids", "attention_mask", "token_type_ids"}
        for window_index, offsets in enumerate(offsets_by_window):
            model_inputs = {
                key: value[window_index:window_index + 1]
                for key, value in encoded.items()
                if key in model_input_keys
            }
            try:
                with torch.no_grad():
                    outputs = self.model(**model_inputs)
            except Exception as exc:
                logger.error(
                    "ner_inference_failed stage=model_forward window=%d windows=%d input_shapes=%s exception_type=%s",
                    window_index, len(offsets_by_window),
                    {key: tuple(value.shape) for key, value in model_inputs.items()},
                    type(exc).__name__,
                )
                raise
            predictions = outputs.logits[0].argmax(dim=-1).tolist()
            if len(predictions) != len(offsets):
                raise RuntimeError("NER model output does not match tokenizer offsets.")
            current_entity = None
            for token_id, offset in zip(predictions, offsets):
                start, end = offset
                if start == end:
                    continue

                label = id2label[token_id]
                if label == "O":
                    if current_entity is not None:
                        findings.append(current_entity)
                        current_entity = None
                    continue

                if "-" in label:
                    prefix, entity_type = label.split("-", 1)
                else:
                    prefix, entity_type = "B", label

                if prefix == "B" or (
                    current_entity is not None
                    and current_entity["label"] != entity_type
                ):
                    if current_entity is not None:
                        findings.append(current_entity)
                    current_entity = {"label": entity_type, "start": start, "end": end}
                elif prefix == "I" and current_entity is not None:
                    current_entity["end"] = end
                elif prefix == "I":
                    current_entity = {"label": entity_type, "start": start, "end": end}

            if current_entity is not None:
                findings.append(current_entity)

        merged = []
        for finding in sorted(findings, key=lambda item: (item["start"], item["end"])):
            if (
                merged
                and merged[-1]["label"] == finding["label"]
                and finding["start"] < merged[-1]["end"]
            ):
                merged[-1]["end"] = max(merged[-1]["end"], finding["end"])
            else:
                merged.append(dict(finding))
        findings = merged

        # Récupérer le texte exact de chaque entité
        for finding in findings:
            finding["text"] = text[finding["start"]:finding["end"]]

        return findings
