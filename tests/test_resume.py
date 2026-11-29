import io

import pytest

from jobdraft import resume
from jobdraft.demo import samples


def test_text_file():
    assert "SAM RIVERA" in resume.extract_text("cv.txt", samples.RESUME.encode())


def test_word_file():
    from docx import Document

    document = Document()
    for line in samples.RESUME.splitlines():
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    assert "Kafka" in resume.extract_text("cv.docx", buffer.getvalue())


@pytest.mark.parametrize(
    "name, data",
    [("cv.exe", b"x" * 500), ("cv.pdf", b"not a pdf"), ("cv.txt", b""), ("cv.txt", b"too little"),
     ("cv.txt", b"x" * (6 * 1024 * 1024))],
)
def test_unusable_files_are_explained(name, data):
    with pytest.raises(resume.ResumeError):
        resume.extract_text(name, data)
