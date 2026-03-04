"""Tests for RIS and BibTeX citation export utilities."""

from datetime import datetime, timezone
from types import SimpleNamespace

from app.utils.citation_export import paper_to_bibtex, paper_to_ris


def _make_full_paper():
    """Create a mock paper with all fields populated."""
    return SimpleNamespace(
        title="Test Paper Title",
        authors=[{"name": "John Smith"}, {"name": "Jane Doe"}],
        abstract="This is a test abstract.",
        doi="10.1234/test.5678",
        url="https://example.com/paper",
        published_at=datetime(2024, 6, 15, tzinfo=timezone.utc),
    )


def _make_minimal_paper():
    """Create a mock paper with only a title (all other fields empty/None)."""
    return SimpleNamespace(
        title="Minimal Paper",
        authors=None,
        abstract=None,
        doi=None,
        url=None,
        published_at=None,
    )


def test_paper_to_ris():
    """Full paper converts to RIS with all expected tags."""
    paper = _make_full_paper()
    ris = paper_to_ris(paper)

    assert "TY  - JOUR" in ris
    assert "TI  - Test Paper Title" in ris
    assert "AU  - John Smith" in ris
    assert "AU  - Jane Doe" in ris
    assert "AB  - This is a test abstract." in ris
    assert "DO  - 10.1234/test.5678" in ris
    assert "UR  - https://example.com/paper" in ris
    assert "PY  - 2024" in ris
    assert "DA  - 2024/06/15" in ris
    assert "ER  - " in ris


def test_paper_to_bibtex():
    """Full paper converts to BibTeX with all expected fields."""
    paper = _make_full_paper()
    bib = paper_to_bibtex(paper)

    assert bib.startswith("@article{smith2024,")
    assert "title = {Test Paper Title}" in bib
    assert "author = {John Smith and Jane Doe}" in bib
    assert "abstract = {This is a test abstract.}" in bib
    assert "doi = {10.1234/test.5678}" in bib
    assert "url = {https://example.com/paper}" in bib
    assert "year = {2024}" in bib
    assert bib.endswith("}")


def test_paper_to_ris_minimal():
    """Paper with only a title still produces valid RIS output."""
    paper = _make_minimal_paper()
    ris = paper_to_ris(paper)

    assert "TY  - JOUR" in ris
    assert "TI  - Minimal Paper" in ris
    assert "ER  - " in ris
    # Should NOT contain optional tags
    assert "AU  -" not in ris
    assert "AB  -" not in ris
    assert "DO  -" not in ris
    assert "UR  -" not in ris
    assert "PY  -" not in ris
    assert "DA  -" not in ris


def test_paper_to_bibtex_minimal():
    """Paper with only a title still produces valid BibTeX output."""
    paper = _make_minimal_paper()
    bib = paper_to_bibtex(paper)

    assert bib.startswith("@article{unknown,")
    assert "title = {Minimal Paper}" in bib
    # Should NOT contain optional fields
    assert "author =" not in bib
    assert "abstract =" not in bib
    assert "doi =" not in bib
    assert "url =" not in bib
    assert "year =" not in bib
    assert bib.endswith("}")
