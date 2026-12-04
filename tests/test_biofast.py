"""Synthetic Biofast layouts; no real laboratory or patient data."""

import pymupdf
import pytest

from pdf_lab_anonymizer.cli import main


def _text(page, x, y, value, size=8):
    page.insert_text((x, y), value, fontsize=size)


def _make_report(path, layouts):
    with pymupdf.open() as doc:
        for layout in layouts:
            page = doc.new_page(width=595, height=841)
            _text(page, 425, 48, "www.example.invalid")
            if layout == "regular":
                _text(page, 38, 108, "Sr (a):")
                _text(page, 115, 108, "VERY LONG SYNTHETIC PATIENT NAME WITH MANY ADDITIONAL SURNAMES")
                _text(page, 38, 120, "Nasc:")
                _text(page, 115, 120, "01/02/1980, 46 ANOS")
                _text(page, 255, 120, "Masculino")
                _text(page, 328, 120, "Jejum: 12 horas")
                _text(page, 470, 120, "9876543210")
                _text(page, 38, 132, "Dr (a):")
                _text(page, 115, 132, "PHYSICIAN SECRET")
                _text(page, 38, 144, "Unidade/Posto")
                _text(page, 115, 144, "UNIT SECRET")
                _text(page, 38, 156, "Convênio/Plano:")
                _text(page, 115, 156, "PLAN SECRET")
                _text(page, 422, 156, "Cadastro:")
                _text(page, 470, 156, "03/04/2026 08:00:00")
                _text(page, 32, 178, "EXAM RESULT")
                _text(page, 32, 205, "1234567")  # not a CNES identifier
                _text(page, 190, 250, "Data da coleta: 03/04/2026 08:30:00")
                _text(page, 190, 262, "Liberado por: RELEASE SECRET")
                _text(page, 190, 276, "Data de Liberação: 03/04/2026 13:00:00")
                _text(page, 28, 290, "NTO EXAMPLE ADDRESS CNES:")
                _text(page, 28, 300, "7654321")
                _text(page, 28, 330, "Exame realizado em intercâmbio com o DB")
            elif layout == "longitudinal":
                _text(page, 260, 108, "LAUDO EVOLUTIVO")
                _text(page, 300, 120, "01/01/2024")
                _text(page, 32, 142, "HISTORICAL RESULT")
                _text(page, 240, 154, "987")
            _text(page, 100, 720, "FOOTER SECRET")
        doc.save(path)


@pytest.mark.parametrize("layouts", [
    ["regular"],
    ["regular", "regular", "longitudinal"],
    ["regular", "longitudinal", "regular"],
    ["longitudinal"],
])
def test_biofast_redaction(tmp_path, layouts):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    _make_report(source, layouts)
    assert main(["--profile", "biofast", "--patient-alias", "TEST ALIAS", str(source), str(output)]) == 0
    with pymupdf.open(output) as doc:
        assert len(doc) == len(layouts)
        for i, layout in enumerate(layouts):
            text = doc[i].get_text()
            for secret in ("SECRET", "SURNAMES", "SYNTHETIC", "9876543210", "7654321", "CNES", "www.example.invalid"):
                assert secret not in text
            if layout == "regular":
                for value in ("EXAM RESULT", "1234567", "03/04/2026 08:30:00", "03/04/2026 13:00:00", "intercâmbio com o DB"):
                    assert value in text
                for value in ("TEST ALIAS", "01/02/1980", "46 ANOS", "Masculino", "12 horas", "03/04/2026 08:00:00"):
                    assert (value in text) == (i == 0)
            else:
                for value in ("LAUDO EVOLUTIVO", "01/01/2024", "HISTORICAL RESULT", "987"):
                    assert value in text
                assert "TEST ALIAS" not in text


def test_biofast_rejects_unknown_layout(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    _make_report(source, ["unknown"])
    assert main(["--profile", "biofast", str(source), str(output)]) == 2
    assert not output.exists()
