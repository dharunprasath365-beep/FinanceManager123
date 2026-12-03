"""Download pinned OpenCV Zoo face models and retain their license notices."""

import argparse
import hashlib
import os
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

MODEL_REVISION = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
MODEL_ASSETS = {
    "face_detection_yunet_2023mar.onnx": (
        "models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
        232589,
    ),
    "face_recognition_sface_2021dec.onnx": (
        "models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
        38696353,
    ),
}
MODEL_LICENSES = {
    "LICENSE-YUNET.txt": "models/face_detection_yunet/LICENSE",
    "LICENSE-SFACE.txt": "models/face_recognition_sface/LICENSE",
}


def _request(url: str) -> Request:
    return Request(url, headers={"User-Agent": "FinanceManager-model-installer"})


def _download_model(
    name: str,
    relative_url: str,
    expected_hash: str,
    expected_size: int,
    dest: Path,
) -> None:
    target = dest / name
    if target.is_file():
        existing_hash = hashlib.sha256(target.read_bytes()).hexdigest()
        if existing_hash == expected_hash:
            return

    url = f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{MODEL_REVISION}/{relative_url}"
    temporary_path = None
    try:
        digest = hashlib.sha256()
        size = 0
        with urlopen(_request(url), timeout=120) as response:
            with tempfile.NamedTemporaryFile(dir=dest, prefix=f".{name}.", delete=False) as output:
                temporary_path = Path(output.name)
                while chunk := response.read(1024 * 1024):
                    output.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
        if size != expected_size or digest.hexdigest() != expected_hash:
            raise RuntimeError(f"Downloaded model failed integrity verification: {name}")
        os.replace(temporary_path, target)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _download_license(name: str, relative_url: str, dest: Path) -> None:
    url = f"https://raw.githubusercontent.com/opencv/opencv_zoo/{MODEL_REVISION}/{relative_url}"
    with urlopen(_request(url), timeout=30) as response:
        content = response.read()
    if not content:
        raise RuntimeError(f"Downloaded license is empty: {name}")
    (dest / name).write_bytes(content)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--destination",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "models",
    )
    destination = parser.parse_args().destination
    destination.mkdir(parents=True, exist_ok=True)

    for name, (relative_url, expected_hash, expected_size) in MODEL_ASSETS.items():
        _download_model(name, relative_url, expected_hash, expected_size, destination)
    for name, relative_url in MODEL_LICENSES.items():
        _download_license(name, relative_url, destination)
    print(f"Installed and verified {len(MODEL_ASSETS)} local face models in {destination}")


if __name__ == "__main__":
    main()
