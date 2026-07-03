"""Renderer unit tests — pure, no HTTP or GCP."""

from __future__ import annotations

from app.config.settings import get_settings
from app.renderer.engine import PDFRenderer
from app.renderer.template_loader import TemplateLoader


def _loader() -> TemplateLoader:
    return TemplateLoader(get_settings().templates_dir)


def test_default_template_renders_pdf():
    loader = _loader()
    loaded = loader.load("default")
    renderer = PDFRenderer()
    context = {
        "student_name": "Alice Johnson",
        "course": "Generative AI",
        "university": "Sandip University",
        "date_range": "13th April 2026 to 18th April 2026",
        "collaborator": "Sixladders",
        "certificate_id": "ABC123DEF456",
        "verification_url": "https://ladder1.ai/verify/ABC123DEF456",
    }
    pdf = renderer.render(loaded.config, loaded.background, context)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


def test_missing_placeholder_becomes_empty_string():
    loader = _loader()
    loaded = loader.load("workshop")  # uses {organization}
    renderer = PDFRenderer()
    # organization intentionally omitted; must not raise.
    pdf = renderer.render(
        loaded.config,
        loaded.background,
        {"student_name": "Bob", "course": "Docker 101"},
    )
    assert pdf.startswith(b"%PDF")


def test_all_bundled_templates_are_valid():
    loader = _loader()
    names = loader.available()
    assert {"default", "corporate", "workshop"} <= set(names)
    for name in names:
        loaded = loader.load(name)
        assert loaded.config.name == name
