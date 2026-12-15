"""Tests for data/loader.py."""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import pytest

from data.loader import DataLoadError, load_marketing_data

CSV_TEXT = (
    "date,campaign,channel,impressions,clicks,ad_spend,conversions,revenue\n"
    "2026-01-05,Spring Sale,Google Ads,1000,50,100.5,5,400\n"
    "2026-01-06,Spring Sale,Facebook,2000,40,80,2,120\n"
)


class FakeUpload:
    """Behaves like a Streamlit UploadedFile: has .name and .getvalue()."""

    def __init__(self, name: str, content: bytes):
        self.name = name
        self._content = content

    def getvalue(self) -> bytes:
        return self._content


def test_load_csv_from_path(tmp_path: Path):
    path = tmp_path / "data.csv"
    path.write_text(CSV_TEXT, encoding="utf-8")
    df = load_marketing_data(path)
    assert df.shape == (2, 8)
    assert df.loc[0, "ad_spend"] == 100.5


def test_load_csv_from_string_path(tmp_path: Path):
    path = tmp_path / "data.csv"
    path.write_text(CSV_TEXT, encoding="utf-8")
    assert len(load_marketing_data(str(path))) == 2


def test_load_xlsx(tmp_path: Path):
    original = pd.read_csv(io.StringIO(CSV_TEXT))
    path = tmp_path / "data.xlsx"
    original.to_excel(path, index=False)
    df = load_marketing_data(path)
    assert list(df.columns) == list(original.columns)
    assert df["clicks"].tolist() == [50, 40]


def test_load_uploaded_file_object():
    upload = FakeUpload("campaigns.CSV", CSV_TEXT.encode("utf-8"))  # extension in capitals is fine
    df = load_marketing_data(upload)
    assert len(df) == 2


def test_load_bytesio_with_name():
    buffer = io.BytesIO(CSV_TEXT.encode("utf-8"))
    buffer.name = "data.csv"
    assert len(load_marketing_data(buffer)) == 2


def test_semicolon_csv_with_decimal_comma():
    text = "date;campaign;channel;impressions;clicks;ad_spend;conversions;revenue\n05.01.2026;Sale;Google;1000;50;100,5;5;400,25\n"
    df = load_marketing_data(FakeUpload("ru.csv", text.encode("utf-8")))
    assert df.loc[0, "ad_spend"] == pytest.approx(100.5)
    assert df.loc[0, "revenue"] == pytest.approx(400.25)


def test_csv_in_windows_cyrillic_encoding():
    text = CSV_TEXT.replace("Spring Sale", "Весенняя распродажа")
    df = load_marketing_data(FakeUpload("cp1251.csv", text.encode("cp1251")))
    assert df.loc[0, "campaign"] == "Весенняя распродажа"


def test_csv_with_utf8_bom():
    df = load_marketing_data(FakeUpload("bom.csv", CSV_TEXT.encode("utf-8-sig")))
    assert df.columns[0] == "date"  # BOM must not stick to the first column name


def test_empty_rows_and_columns_are_removed():
    text = CSV_TEXT + ",,,,,,,\n"
    df = load_marketing_data(FakeUpload("data.csv", text.encode("utf-8")))
    assert len(df) == 2


@pytest.mark.parametrize("name", ["data.txt", "data.pdf", "data.xls", "data"])
def test_unsupported_extension(name):
    with pytest.raises(DataLoadError, match="unsupported format"):
        load_marketing_data(FakeUpload(name, b"anything"))


def test_empty_file():
    with pytest.raises(DataLoadError, match="empty"):
        load_marketing_data(FakeUpload("empty.csv", b""))


def test_header_only_file():
    header = CSV_TEXT.splitlines()[0] + "\n"
    with pytest.raises(DataLoadError, match="no data rows"):
        load_marketing_data(FakeUpload("header.csv", header.encode("utf-8")))


def test_broken_excel_file():
    with pytest.raises(DataLoadError, match="Excel"):
        load_marketing_data(FakeUpload("broken.xlsx", b"this is not an excel file"))


def test_missing_file(tmp_path: Path):
    with pytest.raises(DataLoadError, match="not found"):
        load_marketing_data(tmp_path / "nope.csv")


def test_loader_does_not_validate():
    """Loader returns the raw table: wrong columns are the validator's job."""
    df = load_marketing_data(FakeUpload("other.csv", b"a,b\n1,2\n"))
    assert list(df.columns) == ["a", "b"]
