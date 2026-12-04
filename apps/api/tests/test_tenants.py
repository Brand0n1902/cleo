from pathlib import Path

import pytest

from cleo.infrastructure.tenants import TenantConfigError, read_tenant_file
from tests.factories import DEMO_TENANT_FILE


def test_shipped_cobranzas_demo_seed_file_is_valid() -> None:
    raw, faq_file = read_tenant_file(DEMO_TENANT_FILE)

    assert raw.display_name == "Cobranzas Demo"
    assert raw.assistant_name == "Cléo"
    assert raw.chat_color == "#1D4ED8"
    assert len(raw.payment_methods) == 3
    assert faq_file.read_text(encoding="utf-8").startswith("# Preguntas frecuentes")


def copy_without(tmp_path: Path, line_start: str) -> Path:
    lines = DEMO_TENANT_FILE.read_text(encoding="utf-8").splitlines(keepends=True)
    (tmp_path / "cobranzas-demo.faq.md").write_text("# FAQ\n\nContenido.\n", encoding="utf-8")
    kept, skipping = [], False
    for line in lines:
        if line.startswith(line_start):
            skipping = True
            continue
        if skipping and line.startswith((" ", "-")):
            continue
        skipping = False
        kept.append(line)
    path = tmp_path / "tenant.yaml"
    path.write_text("".join(kept), encoding="utf-8")
    return path


def test_missing_payment_methods_names_the_field(tmp_path: Path) -> None:
    path = copy_without(tmp_path, "payment_methods:")

    with pytest.raises(TenantConfigError, match="payment_methods"):
        read_tenant_file(path)


def test_missing_faq_file_is_named(tmp_path: Path) -> None:
    path = tmp_path / "tenant.yaml"
    path.write_text(DEMO_TENANT_FILE.read_text(encoding="utf-8"), encoding="utf-8")

    with pytest.raises(TenantConfigError, match=r"cobranzas-demo\.faq\.md"):
        read_tenant_file(path)
