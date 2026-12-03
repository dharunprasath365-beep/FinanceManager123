"""Local face-comparison provider interface.

The local model returns a raw similarity score only. It is not proof of identity
or document authenticity and never determines the final KYC decision.
"""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Any

import numpy as np

from app.core.config import get_settings
from app.core.errors import ApiError


class FaceMatchStatus(StrEnum):
    NOT_RUN = "not_run"
    DISABLED = "disabled"
    MANUAL_REVIEW_REQUIRED = "manual_review_required"
    POTENTIAL_MATCH = "potential_match"
    LOW_SIMILARITY = "low_similarity"
    INCONCLUSIVE = "inconclusive"
    FACE_NOT_DETECTED = "face_not_detected"
    IMAGE_QUALITY_INSUFFICIENT = "image_quality_insufficient"


@dataclass(frozen=True)
class FaceMatchResult:
    status: FaceMatchStatus
    score: Decimal | None
    provider: str
    details: dict[str, str]


class FaceMatchProvider:
    """Interface for local, disabled, or explicit manual-comparison providers."""

    name = "base"

    def compare(self, document_image: bytes, live_photo: bytes) -> FaceMatchResult:
        raise NotImplementedError


class DisabledProvider(FaceMatchProvider):
    name = "disabled"

    def compare(self, document_image: bytes, live_photo: bytes) -> FaceMatchResult:
        return FaceMatchResult(
            status=FaceMatchStatus.DISABLED,
            score=None,
            provider=self.name,
            details={"message": "Automated face comparison is not configured."},
        )


class ManualOnlyProvider(FaceMatchProvider):
    name = "manual-only"

    def compare(self, document_image: bytes, live_photo: bytes) -> FaceMatchResult:
        return FaceMatchResult(
            status=FaceMatchStatus.MANUAL_REVIEW_REQUIRED,
            score=None,
            provider=self.name,
            details={"message": "Administrator must compare the document and photograph manually."},
        )


_MODEL_LOCK = Lock()
_DETECTOR_MODEL = "face_detection_yunet_2023mar.onnx"
_RECOGNIZER_MODEL = "face_recognition_sface_2021dec.onnx"


@lru_cache(maxsize=1)
def _load_models(model_dir: str) -> tuple[Any, Any, Any]:
    try:
        import cv2
    except ImportError as exc:
        raise ApiError(
            503, "face_match_unavailable", "Local face comparison dependencies are unavailable"
        ) from exc

    detector_path = Path(model_dir) / _DETECTOR_MODEL
    recognizer_path = Path(model_dir) / _RECOGNIZER_MODEL
    if not detector_path.is_file() or not recognizer_path.is_file():
        raise ApiError(
            503,
            "face_match_models_missing",
            "Local face comparison models are unavailable; rebuild the backend image",
        )

    try:
        detector = cv2.FaceDetectorYN.create(
            model=str(detector_path),
            config="",
            input_size=(320, 320),
            score_threshold=0.9,
            nms_threshold=0.3,
            top_k=5000,
            backend_id=cv2.dnn.DNN_BACKEND_OPENCV,
            target_id=cv2.dnn.DNN_TARGET_CPU,
        )
        recognizer = cv2.FaceRecognizerSF.create(
            model=str(recognizer_path),
            config="",
            backend_id=cv2.dnn.DNN_BACKEND_OPENCV,
            target_id=cv2.dnn.DNN_TARGET_CPU,
        )
    except cv2.error as exc:
        raise ApiError(
            503, "face_match_models_invalid", "Local face comparison models could not be loaded"
        ) from exc
    return cv2, detector, recognizer


def _decode_image(content: bytes, cv2: Any) -> Any | None:
    if not content or content.startswith(b"%PDF-"):
        return None
    image = cv2.imdecode(np.frombuffer(content, dtype=np.uint8), cv2.IMREAD_COLOR)
    return image


def _extract_feature(image: Any, detector: Any, recognizer: Any) -> tuple[str | None, Any | None]:
    detector.setInputSize((image.shape[1], image.shape[0]))
    faces = detector.detect(image)[1]
    if faces is None or len(faces) == 0:
        return FaceMatchStatus.FACE_NOT_DETECTED.value, None
    if len(faces) != 1:
        return FaceMatchStatus.INCONCLUSIVE.value, None
    aligned_face = recognizer.alignCrop(image, faces[0])
    return None, recognizer.feature(aligned_face)


class LocalFaceMatchProvider(FaceMatchProvider):
    """CPU-only YuNet detection and SFace cosine similarity; never makes decisions."""

    name = "opencv-yunet-sface-cpu"

    def compare(self, document_image: bytes, live_photo: bytes) -> FaceMatchResult:
        cv2, detector, recognizer = _load_models(str(get_settings().face_match_model_dir))
        document = _decode_image(document_image, cv2)
        photo = _decode_image(live_photo, cv2)
        if document is None or photo is None:
            return FaceMatchResult(
                status=FaceMatchStatus.INCONCLUSIVE,
                score=None,
                provider=self.name,
                details={
                    "message": (
                        "Comparison requires readable JPEG, PNG, or WebP images. "
                        "PDF identity documents cannot be compared."
                    )
                },
            )

        with _MODEL_LOCK:
            document_status, document_feature = _extract_feature(document, detector, recognizer)
            photo_status, photo_feature = _extract_feature(photo, detector, recognizer)
            if document_status or photo_status:
                status = (
                    FaceMatchStatus.FACE_NOT_DETECTED
                    if FaceMatchStatus.FACE_NOT_DETECTED.value
                    in {document_status, photo_status}
                    else FaceMatchStatus.INCONCLUSIVE
                )
                return FaceMatchResult(
                    status=status,
                    score=None,
                    provider=self.name,
                    details={
                        "message": (
                            "Exactly one clear face is required in both images. "
                            "A reviewer must complete verification."
                        )
                    },
                )

            score = float(
                recognizer.match(
                    document_feature,
                    photo_feature,
                    cv2.FaceRecognizerSF_FR_COSINE,
                )
            )

        if not np.isfinite(score):
            return FaceMatchResult(
                status=FaceMatchStatus.INCONCLUSIVE,
                score=None,
                provider=self.name,
                details={"message": "The local model did not return a usable comparison score."},
            )

        return FaceMatchResult(
            status=FaceMatchStatus.MANUAL_REVIEW_REQUIRED,
            score=Decimal(str(round(score, 4))),
            provider=self.name,
            details={
                "message": (
                    "Raw cosine similarity only; it is not a probability, liveness check, or "
                    "identity decision. A human reviewer must decide."
                )
            },
        )


def get_provider() -> FaceMatchProvider:
    configured = get_settings().face_match_provider.strip().lower()
    if configured == "local-cpu":
        return LocalFaceMatchProvider()
    if configured == "manual-only":
        return ManualOnlyProvider()
    if configured == "disabled":
        return DisabledProvider()
    raise ApiError(
        503,
        "face_match_provider_unavailable",
        "FACE_MATCH_PROVIDER must be local-cpu, manual-only, or disabled",
    )
