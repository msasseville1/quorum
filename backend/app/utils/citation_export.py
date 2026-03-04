"""RIS and BibTeX citation export utilities."""


def paper_to_ris(paper) -> str:
    """Convert a Paper object to RIS format string."""
    lines = [
        "TY  - JOUR",
        f"TI  - {paper.title}",
    ]
    if paper.authors:
        for author in paper.authors:
            lines.append(f"AU  - {author.get('name', '')}")
    if paper.abstract:
        lines.append(f"AB  - {paper.abstract}")
    if paper.doi:
        lines.append(f"DO  - {paper.doi}")
    if paper.url:
        lines.append(f"UR  - {paper.url}")
    if paper.published_at:
        lines.append(f"PY  - {paper.published_at.strftime('%Y')}")
        lines.append(f"DA  - {paper.published_at.strftime('%Y/%m/%d')}")
    lines.append("ER  - ")
    return "\n".join(lines)


def paper_to_bibtex(paper) -> str:
    """Convert a Paper object to BibTeX format string."""
    # Generate citation key from first author + year
    key = "unknown"
    if paper.authors and paper.authors[0].get("name"):
        last_name = paper.authors[0]["name"].split()[-1].lower()
        year = paper.published_at.strftime("%Y") if paper.published_at else "nd"
        key = f"{last_name}{year}"

    fields = [f"  title = {{{paper.title}}}"]
    if paper.authors:
        author_str = " and ".join(a.get("name", "") for a in paper.authors)
        fields.append(f"  author = {{{author_str}}}")
    if paper.abstract:
        fields.append(f"  abstract = {{{paper.abstract}}}")
    if paper.doi:
        fields.append(f"  doi = {{{paper.doi}}}")
    if paper.url:
        fields.append(f"  url = {{{paper.url}}}")
    if paper.published_at:
        fields.append(f"  year = {{{paper.published_at.strftime('%Y')}}}")

    return "@article{" + key + ",\n" + ",\n".join(fields) + "\n}"
