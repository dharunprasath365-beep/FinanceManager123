from decimal import Decimal

import cv2
import numpy as np

from app.services import face_matching_service
from app.services.face_matching_service import FaceMatchStatus, LocalFaceMatchProvider


class StubDetector:
    def __init__(self, faces: np.ndarray) -> None:
        self.faces = faces

    def setInputSize(self, _input_size: tuple[int, int]) -> None:
        pass

    def detect(self, _image: np.ndarray) -> tuple[int, np.ndarray]:
        return 1, self.faces


class StubRecognizer:
    def alignCrop(self, image: np.ndarray, _face: np.ndarray) -> np.ndarray:
        return image

    def feature(self, _image: np.ndarray) -> np.ndarray:
        return np.ones((1, 2), dtype=np.float32)

    def match(self, _first: np.ndarray, _second: np.ndarray, _metric: int) -> float:
        return 0.731234


def _wire_fake_models(monkeypatch, faces: np.ndarray) -> None:
    image = np.zeros((64, 64, 3), dtype=np.uint8)
    monkeypatch.setattr(cv2, "imdecode", lambda *_args: image)
    monkeypatch.setattr(
        face_matching_service,
        "_load_models",
        lambda _model_dir: (cv2, StubDetector(faces), StubRecognizer()),
    )


def test_local_match_returns_raw_score_and_requires_human_review(monkeypatch) -> None:
    _wire_fake_models(monkeypatch, np.ones((1, 15), dtype=np.float32))

    result = LocalFaceMatchProvider().compare(b"document", b"photo")

    assert result.status is FaceMatchStatus.MANUAL_REVIEW_REQUIRED
    assert result.score == Decimal("0.7312")
    assert "not a probability" in result.details["message"]


def test_local_match_does_not_score_missing_or_ambiguous_faces(monkeypatch) -> None:
    _wire_fake_models(monkeypatch, np.empty((0, 15), dtype=np.float32))
    missing = LocalFaceMatchProvider().compare(b"document", b"photo")
    assert missing.status is FaceMatchStatus.FACE_NOT_DETECTED
    assert missing.score is None

    _wire_fake_models(monkeypatch, np.ones((2, 15), dtype=np.float32))
    ambiguous = LocalFaceMatchProvider().compare(b"document", b"photo")
    assert ambiguous.status is FaceMatchStatus.INCONCLUSIVE
    assert ambiguous.score is None


def test_local_match_rejects_pdf_without_returning_a_score(monkeypatch) -> None:
    _wire_fake_models(monkeypatch, np.ones((1, 15), dtype=np.float32))

    result = LocalFaceMatchProvider().compare(b"%PDF-1.7", b"photo")

    assert result.status is FaceMatchStatus.INCONCLUSIVE
    assert result.score is None
