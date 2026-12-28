import hashlib
from pathlib import Path
from uuid import uuid4

import pytest

from app.documents.exceptions import InvalidDocumentError
from app.documents.validators import (
    DocumentValidator,
    ValidatedDocument,
)


@pytest.fixture
def validator() -> DocumentValidator:
    return DocumentValidator(max_file_size=1024)


@pytest.fixture
def sample_file(tmp_path: Path) -> Path:
    file_path = tmp_path / "sample.txt"

    file_path.write_text(
        "Sample Academy provides JEE and NEET coaching.",
        encoding="utf-8",
    )

    return file_path


@pytest.mark.parametrize(
    "filename",
    [
        "sample.pdf",
        "sample.docx",
        "sample.txt",
        "sample.md",
        "sample.xlsx",
        "Course Fees.PDF",
    ],
)
def test_supported_filenames(validator, filename):

    assert validator.validate_filename(filename) == filename


@pytest.mark.parametrize(
    "filename",
    [
        "",
        "   ",
        ".",
        "..",
        "../sample.pdf",
        "folder/sample.pdf",
        "folder\\sample.pdf",
        "sample?.pdf",
        "sample*.pdf",
        "sample\x00.pdf",
        "sample\n.pdf",
        "sample.pdf.",
        "a" * 256 + ".pdf",
    ],
)
def test_invalid_filenames(validator, filename):

    with pytest.raises(InvalidDocumentError):
        validator.validate_filename(filename)


@pytest.mark.parametrize(
    "filename",
    [
        "sample.exe",
        "sample.zip",
        "sample.png",
        "sample",
        "sample.csv",
    ],
)
def test_unsupported_extensions(validator, filename):

    with pytest.raises(
        InvalidDocumentError,
        match="Unsupported document format",
    ):
        validator.validate_filename(filename)


def test_validate_document(validator, sample_file):

    result = validator.validate(sample_file)

    assert isinstance(result, ValidatedDocument)
    assert result.filename == "sample.txt"
    assert result.content_type == "text/plain"
    assert result.file_size == sample_file.stat().st_size

    expected_hash = hashlib.sha256(
        sample_file.read_bytes()
    ).hexdigest()

    assert result.file_hash == expected_hash


def test_original_filename_preserved(validator, sample_file):

    result = validator.validate(
        file_path=sample_file,
        filename="original_document.txt",
    )

    assert result.filename == "original_document.txt"


def test_filename_extension_mismatch(validator, sample_file):

    with pytest.raises(
        InvalidDocumentError,
        match="extension does not match",
    ):
        validator.validate(
            file_path=sample_file,
            filename="original_document.pdf",
        )


def test_missing_file(validator, tmp_path):

    with pytest.raises(
        InvalidDocumentError,
        match="does not exist",
    ):
        validator.validate(tmp_path / "missing.txt")


def test_empty_file(validator, tmp_path):

    file_path = tmp_path / "empty.txt"
    file_path.touch()

    with pytest.raises(
        InvalidDocumentError,
        match="cannot be empty",
    ):
        validator.validate(file_path)


def test_file_size_limit_exceeded(validator, tmp_path):

    file_path = tmp_path / "large.txt"
    file_path.write_bytes(b"a" * 1025)

    with pytest.raises(
        InvalidDocumentError,
        match="maximum allowed size",
    ):
        validator.validate(file_path)


def test_file_size_exact_limit(validator, tmp_path):

    file_path = tmp_path / "boundary.txt"
    file_path.write_bytes(b"a" * 1024)

    result = validator.validate(file_path)

    assert result.file_size == 1024


def test_identical_content_produces_same_hash(
    validator,
    tmp_path,
):

    first_file = tmp_path / "first.txt"
    second_file = tmp_path / "second.txt"

    content = b"Identical document content."

    first_file.write_bytes(content)
    second_file.write_bytes(content)

    first_result = validator.validate(first_file)
    second_result = validator.validate(second_file)

    assert first_result.file_hash == second_result.file_hash


def test_different_content_produces_different_hash(
    validator,
    tmp_path,
):

    first_file = tmp_path / "first.txt"
    second_file = tmp_path / "second.txt"

    first_file.write_bytes(b"First document")
    second_file.write_bytes(b"Second document")

    first_result = validator.validate(first_file)
    second_result = validator.validate(second_file)

    assert first_result.file_hash != second_result.file_hash


def test_incremental_hashing(tmp_path):

    file_path = tmp_path / "large_document.txt"

    content = b"a" * (2 * 1024 * 1024 + 123)

    file_path.write_bytes(content)

    validator = DocumentValidator(
        max_file_size=3 * 1024 * 1024,
    )

    result = validator.validate(file_path)

    assert result.file_size == len(content)

    assert result.file_hash == hashlib.sha256(
        content
    ).hexdigest()


def test_generate_object_key(validator):

    document_id = uuid4()

    object_key = validator.generate_object_key(
        document_id=document_id,
        filename="sample.pdf",
    )

    assert object_key == (
        f"knowledge/{document_id}/sample.pdf"
    )


def test_object_keys_are_unique(validator):

    first_key = validator.generate_object_key(
        document_id=uuid4(),
        filename="sample.pdf",
    )

    second_key = validator.generate_object_key(
        document_id=uuid4(),
        filename="sample.pdf",
    )

    assert first_key != second_key


def test_object_key_rejects_unsafe_filename(validator):

    with pytest.raises(InvalidDocumentError):
        validator.generate_object_key(
            document_id=uuid4(),
            filename="../sample.pdf",
        )


def test_object_key_rejects_invalid_uuid(validator):

    with pytest.raises(TypeError):
        validator.generate_object_key(
            document_id="invalid-uuid",
            filename="sample.pdf",
        )


@pytest.mark.parametrize(
    "invalid_size",
    [0, -1, True, 10.5, "1024"],
)
def test_invalid_max_file_size(invalid_size):

    with pytest.raises(ValueError):
        DocumentValidator(
            max_file_size=invalid_size,
        )