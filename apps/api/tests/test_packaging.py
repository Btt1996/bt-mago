"""Static packaging regression: the API image must contain morphology tables.

Docker is not required (and may be unavailable) for these checks. They pin
the Dockerfile COPY source/destination to the path morphology.py resolves
from MAGO_CORPUS_DIR in the image, and simulate that copied layout on disk.
They do not prove an image build or a deployment.
"""
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import morphology  # noqa: E402
from app.morphology import MorphologyEngine  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                     "..", "..", ".."))
DOCKERFILE = os.path.join(REPO, "apps", "api", "Dockerfile")
DOCKERIGNORE = os.path.join(REPO, ".dockerignore")
TABLES_REL = os.path.join("corpus", "collection", "conjugation",
                          "tables.jsonl")


def _dockerfile_lines():
    with open(DOCKERFILE, encoding="utf-8") as handle:
        return [line.strip() for line in handle
                if line.strip() and not line.strip().startswith("#")]


def test_dockerfile_copies_only_morphology_tables_to_resolved_path():
    lines = _dockerfile_lines()
    assert "WORKDIR /app" in lines
    assert any(line.startswith("ENV ") and "MAGO_CORPUS_DIR=/app/corpus" in line
               for line in lines)

    copies = [line.split() for line in lines if line.startswith("COPY ")]
    table_copies = [parts for parts in copies
                    if "corpus/collection/conjugation/tables.jsonl" in parts]
    assert table_copies == [[
        "COPY", "corpus/collection/conjugation/tables.jsonl",
        "./corpus/collection/conjugation/"]]
    # No whole-corpus copy sneaking raw/private material into the image.
    assert not any(parts[1] in ("corpus", "corpus/", "./corpus",
                                "./corpus/") for parts in copies)


def test_dockerignore_does_not_exclude_morphology_tables():
    with open(DOCKERIGNORE, encoding="utf-8") as handle:
        patterns = [line.strip() for line in handle
                    if line.strip() and not line.strip().startswith("#")]
    for pattern in patterns:
        assert pattern not in (
            "corpus", "corpus/", "corpus/collection",
            "corpus/collection/conjugation",
            "corpus/collection/conjugation/tables.jsonl",
            "*.jsonl", "**/*.jsonl")


def test_simulated_image_layout_resolves_and_loads_tables(tmp_path,
                                                           monkeypatch):
    # Simulate WORKDIR /app + MAGO_CORPUS_DIR=/app/corpus + the COPY above.
    corpus_dir = tmp_path / "app" / "corpus"
    dest = corpus_dir / "collection" / "conjugation" / "tables.jsonl"
    dest.parent.mkdir(parents=True)
    shutil.copyfile(os.path.join(REPO, TABLES_REL), dest)

    monkeypatch.delenv("MAGO_MORPHOLOGY_TABLES", raising=False)
    monkeypatch.setenv("MAGO_CORPUS_DIR", str(corpus_dir))
    assert os.path.abspath(morphology._table_candidates()[0]) == str(dest)
    assert MorphologyEngine.from_path(str(dest)).counts == {
        "verbs": 180, "full": 135, "pattern_only": 45, "missing_slots": 9}
