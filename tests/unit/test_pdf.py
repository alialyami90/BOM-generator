"""PDF export of the issued sheets (plan M78, ADR 0039): the built-in renderer draws the
written workbook with its print settings; Excel on the PC is the exact alternative."""

import dataclasses
import subprocess
import sys
import zipfile
from pathlib import Path

import pypdf
import pytest
from openpyxl import Workbook
from PIL import Image
from pypdf.generic import ContentStream

from bomgen import pdf
from bomgen.build import build_substation
from bomgen.io.loader import load_substation
from bomgen.models.sheet import (
    Cell,
    CellRange,
    HeaderFooter,
    HFZone,
    PrintSetup,
    SheetModel,
    WorkbookModel,
)
from bomgen.writer import write_workbook

EXAMPLE = Path(__file__).parents[2] / "examples" / "substations" / "gis01" / "substation.yaml"
A4 = (595, 842)
CM = 72 / 2.54


@pytest.fixture(scope="module")
def workbook(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("pdf") / "issued.xlsx"
    build_substation(load_substation(EXAMPLE), out)
    return out


@pytest.fixture(scope="module")
def pages(workbook: Path) -> list[pypdf.PageObject]:
    out = workbook.with_suffix(".pdf")
    count = pdf.render_pdf(workbook, out)
    reader = pypdf.PdfReader(out)
    assert count == len(reader.pages)
    return list(reader.pages)


def size(page: pypdf.PageObject) -> tuple[int, int]:
    return round(float(page.mediabox.width)), round(float(page.mediabox.height))


def test_every_visible_sheet_is_drawn_in_order_on_its_paper(pages: list[pypdf.PageObject]) -> None:
    first = pages[0].extract_text()
    assert "PSA1-FOPP-CCR-A01" in first
    assert size(pages[0]) == A4  # BOM sheets are A4 portrait (OUT-7)
    assert size(pages[-1]) == A4[::-1]  # Heat Calculations is landscape
    assert "Heat Calculations" in pages[-1].extract_text()


def test_the_page_header_and_footer_are_printed_with_page_numbers(
    pages: list[pypdf.PageObject],
) -> None:
    first = pages[0].extract_text()
    assert "Rev : 02" in first
    assert "Bill of Materials for 861-GIS01-PSA-0001" in first
    assert "Page 1 of" in first
    assert "&P" not in first


def test_title_rows_repeat_on_each_page_of_a_sheet(pages: list[pypdf.PageObject]) -> None:
    second = pages[1].extract_text()
    assert "Bill of Materials for 861-GIS01-PSA-0001" in second  # still sheet 1
    assert "Page 2 of" in second
    assert "SR.NO" in second
    assert "ITEM DESIGNATION" in second


def test_hidden_columns_are_left_out(pages: list[pypdf.PageObject]) -> None:
    assert "HWIO" not in pages[0].extract_text()  # OUT-4: the HWIO column is hidden


def test_formulas_print_the_results_written_with_them(pages: list[pypdf.PageObject]) -> None:
    text = "".join(p.extract_text() for p in pages)
    assert "2,177.5" in text or "2177.5" in text  # the DC power total


def logo_workbook(tmp_path: Path, pixels: tuple[int, int]) -> Path:
    """A one-sheet workbook printed at 50 % with a ``pixels`` logo (96 dpi) in the header's
    left zone; the logo file is deleted once written, as the PDF is drawn from the workbook."""
    logo = tmp_path / "logo.png"
    Image.new("RGB", pixels, (200, 30, 30)).save(logo, dpi=(96, 96))
    sheet = SheetModel(
        name="1",
        cells={(1, 1): Cell(value="x")},
        print_setup=PrintSetup(
            scale=50, print_area=CellRange(first_row=1, first_col=1, last_row=1, last_col=1)
        ),
        header_footer=HeaderFooter(header_left=HFZone(image=logo)),
    )
    out = write_workbook(WorkbookModel(sheets=(sheet,)), tmp_path / "logo.xlsx")
    logo.unlink()
    return out


def pictures(page: pypdf.PageObject) -> list[tuple[float, float, float, float]]:
    """Each picture drawn on ``page`` as (left, bottom, width, height) in points."""
    placed = []
    matrix: list[float] = []
    for operands, operator in ContentStream(page.get_contents(), page.pdf).operations:
        if operator == b"cm":
            matrix = [float(x) for x in operands]
        elif operator == b"Do":
            placed.append((matrix[4], matrix[5], matrix[0], matrix[3]))
    return placed


def test_the_header_logo_is_drawn_in_its_zone_at_its_printed_size(tmp_path: Path) -> None:
    out = tmp_path / "logo.pdf"
    pdf.render_pdf(logo_workbook(tmp_path, (300, 100)), out)
    page = pypdf.PdfReader(out).pages[0]
    assert len(page.images) == 1
    # 300 x 100 px at 96 dpi prints 225 x 75 pt; the header scales with the sheet (50 %).
    # Left zone: at the left margin (1 cm), its top at the header margin (0.8 cm).
    (left, bottom, width, height) = pictures(page)[0]
    assert left == pytest.approx(1 * CM)
    assert (width, height) == pytest.approx((112.5, 37.5))
    assert bottom + height == pytest.approx(float(page.mediabox.height) - 0.8 * CM)


def test_the_project_logo_is_drawn_on_every_page_of_every_sheet(tmp_path: Path) -> None:
    logo = tmp_path / "company-logo.png"
    Image.new("RGB", (300, 100), (200, 30, 30)).save(logo, dpi=(96, 96))
    issued = tmp_path / "issued.xlsx"
    build_substation(dataclasses.replace(load_substation(EXAMPLE), logo=logo), issued)
    out = tmp_path / "issued.pdf"
    pdf.render_pdf(issued, out)
    assert all(len(page.images) == 1 for page in pypdf.PdfReader(out).pages)


def test_a_logo_taller_than_the_header_is_shrunk_to_fit_keeping_its_shape(
    tmp_path: Path,
) -> None:
    out = tmp_path / "logo.pdf"
    pdf.render_pdf(logo_workbook(tmp_path, (100, 1000)), out)
    page = pypdf.PdfReader(out).pages[0]
    (_, bottom, width, height) = pictures(page)[0]
    band = (3.0 - 0.8) * CM  # between the header margin and the top margin
    assert height == pytest.approx(band)
    assert width == pytest.approx(band / 10)
    assert bottom == pytest.approx(float(page.mediabox.height) - 3.0 * CM)


def test_a_logo_missing_from_the_workbook_is_left_out_and_the_pdf_still_written(
    tmp_path: Path,
) -> None:
    whole = logo_workbook(tmp_path, (300, 100))
    broken = tmp_path / "broken.xlsx"
    with zipfile.ZipFile(whole) as source, zipfile.ZipFile(broken, "w") as target:
        for item in source.infolist():
            if not item.filename.startswith("xl/media/"):
                target.writestr(item, source.read(item))
    out = tmp_path / "broken.pdf"
    assert pdf.render_pdf(broken, out) == 1
    assert not pypdf.PdfReader(out).pages[0].images


def test_no_picture_is_drawn_without_a_logo(pages: list[pypdf.PageObject]) -> None:
    assert all(not page.images for page in pages)  # the example project has no logo


def test_only_the_chosen_sheets_are_drawn(workbook: Path, tmp_path: Path) -> None:
    out = tmp_path / "loose.pdf"
    count = pdf.render_pdf(workbook, out, ["Loose Material"])
    reader = pypdf.PdfReader(out)
    assert count == len(reader.pages) == 1
    text = reader.pages[0].extract_text()
    assert "Bill of Materials for Loose Material" in text
    assert "PSA1-FOPP" not in text


def test_an_unknown_sheet_is_refused(workbook: Path, tmp_path: Path) -> None:
    with pytest.raises(pdf.PdfError, match="no sheet 'Nope'"):
        pdf.render_pdf(workbook, tmp_path / "x.pdf", ["Nope"])
    assert not (tmp_path / "x.pdf").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="the refusal is for other systems")
def test_excel_is_refused_off_windows() -> None:
    assert pdf.excel_refusal() == "Export with Excel needs Windows with Excel installed."


def test_the_excel_script_selects_the_chosen_sheets_and_exports_them() -> None:
    script = pdf.excel_script(Path("C:/p/it's.xlsx"), Path("C:/p/out.pdf"), ["1", "Loose Material"])
    assert "New-Object -ComObject Excel.Application" in script
    assert "Workbooks.Open('C:/p/it''s.xlsx', 0, $true)" in script
    assert "Worksheets.Item('1').Select($true)" in script
    assert "Worksheets.Item('Loose Material').Select($false)" in script
    assert "ActiveSheet.ExportAsFixedFormat(0, 'C:/p/out.pdf')" in script
    assert "$excel.Quit()" in script


def test_an_excel_failure_is_reported(workbook: Path, tmp_path: Path) -> None:
    def failed(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        assert args[:2] == ["powershell", "-NoProfile"]
        return subprocess.CompletedProcess(args, 1, "", "Exception calling Open")

    with pytest.raises(pdf.PdfError, match="Excel did not write the PDF: Exception calling Open"):
        pdf.excel_pdf(workbook, tmp_path / "x.pdf", ["1"], run=failed)


def test_a_sheet_with_no_print_area_is_laid_out_over_its_used_cells() -> None:
    """Gap closure L11: openpyxl gives "" for a sheet with no print area, and the layout took
    that for a range. Every sheet the writers make has one, so this could not happen yet."""
    sheet = Workbook().active
    assert sheet is not None
    sheet["A1"], sheet["B2"] = "x", "y"
    assert sheet.print_area == ""

    laid_out = pdf._Sheet(sheet, {})

    assert (laid_out.cols, laid_out.rows) == ([1, 2], [1, 2])
