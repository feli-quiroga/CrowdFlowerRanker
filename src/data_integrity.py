import hashlib
import hmac
import json
from pathlib import Path

from utils.constants import MANIFEST_FILES, MANIFEST_PATH, PROJECT_ROOT


def _sha256_file(file_path):
    digest = hashlib.sha256()
    with file_path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_manifest_file(relative_path):
    if not isinstance(relative_path, str):
        raise ValueError("Manifest file paths must be strings")
    candidate_path = Path(relative_path)
    if candidate_path.is_absolute() or ".." in candidate_path.parts:
        raise ValueError(f"Manifest path must be project-relative: {relative_path}")

    project_root = PROJECT_ROOT.resolve()
    resolved_path = (project_root / candidate_path).resolve()
    try:
        resolved_path.relative_to(project_root)
    except ValueError as error:
        raise ValueError(f"Manifest path escapes the project: {relative_path}") from error
    return resolved_path


def verify_manifest(manifest_path=MANIFEST_PATH):
    with manifest_path.open("r", encoding="utf-8") as file:
        manifest = json.load(file)
    if not isinstance(manifest, dict):
        raise ValueError(f"{manifest_path} must contain a JSON object")
    hash_algorithm = manifest.get("hash_algorithm")
    if not isinstance(hash_algorithm, str) or hash_algorithm.lower() != "sha256":
        raise ValueError(f"{manifest_path} must specify hash_algorithm as 'sha256'")

    file_hashes = manifest.get("files_sha256")
    if not isinstance(file_hashes, dict):
        raise ValueError(f"{manifest_path} must contain a files_sha256 object")

    all_match = True
    for required_path in MANIFEST_FILES:
        if required_path not in file_hashes:
            print(f"MISSING manifest signature: {required_path}")
            all_match = False

    for relative_path, expected_hash in file_hashes.items():
        if (
            not isinstance(expected_hash, str)
            or len(expected_hash) != 64
            or any(character not in "0123456789abcdefABCDEF" for character in expected_hash)
        ):
            raise ValueError(f"Invalid SHA-256 digest for {relative_path!r}")

        file_path = MANIFEST_FILES.get(relative_path)
        if file_path is None:
            file_path = _resolve_manifest_file(relative_path)
        try:
            actual_hash = _sha256_file(file_path)
        except FileNotFoundError:
            print(f"MISSING file: {relative_path}")
            all_match = False
            continue

        if hmac.compare_digest(actual_hash, expected_hash.lower()):
            print(f"OK {relative_path}")
        else:
            print(
                f"MISMATCH {relative_path}: "
                f"expected {expected_hash.lower()}, got {actual_hash}"
            )
            all_match = False

    if all_match:
        print("All raw and processed data signatures match the manifest.")
    else:
        print("Data verification failed.")
    return all_match
