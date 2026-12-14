import itertools

import pytest

from text_utils import chunk_text, find_verbatim, strip_ref_markers, truncate_excerpt


class TestChunkText:
    def test_empty_text_returns_no_chunks(self) -> None:
        assert chunk_text("   \n\t ") == []

    def test_short_text_is_single_chunk(self) -> None:
        assert chunk_text("Hola   mundo\n bonito") == ["Hola mundo bonito"]

    def test_respects_size_and_never_splits_words(self) -> None:
        words = [f"palabra{i}" for i in range(500)]
        chunks = chunk_text(" ".join(words), chunk_size=800, overlap=150)
        assert len(chunks) > 1
        assert all(len(c) <= 800 for c in chunks)
        vocabulary = set(words)
        assert all(w in vocabulary for c in chunks for w in c.split())

    def test_consecutive_chunks_overlap(self) -> None:
        text = " ".join(f"w{i}" for i in range(1000))
        chunks = chunk_text(text, chunk_size=300, overlap=60)
        for prev, nxt in itertools.pairwise(chunks):
            assert nxt.split()[0] in prev.split()

    def test_covers_all_words(self) -> None:
        words = [f"x{i}" for i in range(700)]
        chunks = chunk_text(" ".join(words), chunk_size=200, overlap=40)
        assert {w for c in chunks for w in c.split()} == set(words)

    def test_long_word_without_spaces_still_progresses(self) -> None:
        chunks = chunk_text("a" * 2000, chunk_size=800, overlap=150)
        assert "".join(chunks).count("a") >= 2000

    @pytest.mark.parametrize(("size", "overlap"), [(0, 0), (100, 100), (100, -1)])
    def test_invalid_parameters(self, size: int, overlap: int) -> None:
        with pytest.raises(ValueError):
            chunk_text("texto", chunk_size=size, overlap=overlap)


class TestFindVerbatim:
    CHUNK = "Cláusula 5: el preaviso de 30 días naturales es obligatorio."

    def test_finds_exact_quote_ignoring_case_and_spaces(self) -> None:
        assert find_verbatim("EL PREAVISO  de 30 días", self.CHUNK) == "el preaviso de 30 días"

    def test_strips_quotation_marks(self) -> None:
        assert find_verbatim("«preaviso de 30 días»", self.CHUNK) == "preaviso de 30 días"

    def test_rejects_paraphrase(self) -> None:
        assert find_verbatim("hay que avisar con un mes", self.CHUNK) is None

    def test_rejects_too_short_quotes(self) -> None:
        assert find_verbatim("de 30", self.CHUNK) is None


def test_truncate_excerpt_cuts_on_word_boundary() -> None:
    text = "uno dos tres cuatro cinco seis"
    assert truncate_excerpt(text, 12) == "uno dos…"
    assert truncate_excerpt(text, 100) == text


def test_strip_ref_markers() -> None:
    assert strip_ref_markers("Son 30 días [1] según el contrato [2].") == (
        "Son 30 días según el contrato."
    )
