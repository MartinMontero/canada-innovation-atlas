"""OECD archive registration (pipeline/sources/oecd_files.py) and the 7z header check it relies on."""
import struct
import zlib

import pytest

from pipeline.builders.preservation import check_7z
from pipeline.sources import oecd_files


def make_7z(path, end_header=b"\x01\x04\x06\x00", body=b"packed-bytes", corrupt_end=False):
    """A minimal file with a valid 7z signature header pointing at an end header after `body`."""
    next_crc = zlib.crc32(end_header)
    tail = struct.pack("<QQI", len(body), len(end_header), next_crc)
    head = b"7z\xbc\xaf\x27\x1c\x00\x04" + struct.pack("<I", zlib.crc32(tail)) + tail
    path.write_bytes(head + body + (b"\x00" * len(end_header) if corrupt_end else end_header))


def test_sound_archive_passes(tmp_path):
    p = tmp_path / "a.7z"
    make_7z(p)
    assert "CRCs match" in check_7z(str(p))


def test_truncated_or_damaged_archives_fail(tmp_path):
    p = tmp_path / "a.7z"
    make_7z(p)
    p.write_bytes(p.read_bytes()[:-2])
    with pytest.raises(ValueError, match="truncated"):
        check_7z(str(p))
    make_7z(p, corrupt_end=True)
    with pytest.raises(ValueError, match="end header CRC"):
        check_7z(str(p))
    p.write_bytes(b"PK\x03\x04" + b"\x00" * 40)
    with pytest.raises(ValueError, match="signature"):
        check_7z(str(p))


def test_file_list_matches_oecd_pdf():
    # 40 archives across the five databases (OECD Patent Databases - August 2026, file directory pages).
    assert len(oecd_files.FILES) == 42  # 40 archives + REGPAT's two region lists
    assert oecd_files.FILES["202608_EPO_Inv_reg.7z"] == ("OECD_REGPAT_202608", "OECD, REGPAT database, August 2026")
    assert oecd_files.FILES["202608_TPF_Core.7z"][0] == "OECD_TPF_202608"
    assert oecd_files.FILES["202608_USPTO_NPL_Citations_2.7z"][0] == "OECD_Citations_202608"


def test_region_list_is_checked_and_mojibake_flagged(tmp_path):
    header = '"ctry_code"|"reg_code"|"reg_label"|"reg_tl3"|"reg_tl3_label"'
    p = tmp_path / "REGPAT_REGIONS_US.TXT"
    p.write_bytes(("﻿" + header + "\r\n" + '"US"|"US35013"|"DoÃ±a Ana County, NM"|"US051"|"El Paso, TX"').encode())
    note = oecd_files.check_region_list(str(p))
    assert "1 regions, 5 fields" in note and "byte-order mark" in note and "doubly encoded" in note
    p.write_bytes((header + "\n" + '"US"|"US1"|"Clean"|"US0"|"Place"').encode())
    assert "doubly encoded" not in oecd_files.check_region_list(str(p))
    p.write_bytes((header + "\n" + '"US"|"US1"|"Short"').encode())
    with pytest.raises(ValueError, match="rows without 5 fields"):
        oecd_files.check_region_list(str(p))
    p.write_bytes(b"something|else\n1|2")
    with pytest.raises(ValueError, match="unexpected header"):
        oecd_files.check_region_list(str(p))


def test_unknown_file_is_refused(tmp_path):
    p = tmp_path / "something_else.7z"
    make_7z(p)
    assert oecd_files.register(str(p)) is False
