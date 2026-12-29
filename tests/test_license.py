import json

import pytest

from mdc_audit.auditor import (
    generate_csv_report,
    generate_dataset_card,
    generate_html_report,
    generate_json_report,
    generate_markdown_report,
    get_license_info,
)

REPORTS = [generate_markdown_report, generate_html_report, generate_dataset_card]


@pytest.mark.parametrize(
    ("name", "expected"), 
    [
        ("CC0-1.0", "CC0-1.0"),
        ("cc0", "CC0-1.0"),
        (" cc-by-4.0 ", "CC-BY-4.0"),
        ("CC-BY-SA-4.0", "CC-BY-SA-4.0"),
        ("NOODL-1.0", "NOODL-1.0"),
    ],
)
def test_recognized_licenses(name, expected):
    info = get_license_info(name)
    assert info.status == "recognized"
    assert info.license_id == expected
    assert info.reminders
    assert info.warning is None


@pytest.mark.parametrize(
    "name", [None, "", "unknown", "Unverified", "Verify on Mozilla Data Collective"]
)
def test_unverified_licenses(name):
    info = get_license_info(name)
    assert info.status == "unverified"
    assert info.license_id is None
    assert info.warning


@pytest.mark.parametrize("name", ["CC-BY", "My Custom License"])
def test_unrecognized_licenses_are_not_guessed(name):
    info = get_license_info(name)
    assert info.status == "unrecognized"
    assert info.license_id is None
    assert info.warning


def test_share_alike_only_where_required():
    assert "Share-alike" in " ".join(get_license_info("CC-BY-SA-4.0").reminders)
    assert "Share-alike" not in " ".join(get_license_info("CC-BY-4.0").reminders)


@pytest.mark.parametrize("render", REPORTS)
def test_text_reports_show_reminders(render):
    report = render("demo", license_name="CC-BY-SA-4.0")
    assert "Attribution required" in report
    assert "Share-alike" in report
    assert "unknown or unverified" not in report


@pytest.mark.parametrize("render", REPORTS)
def test_text_reports_warn_when_unknown(render):
    assert "unknown or unverified" in render("demo", license_name="unknown")


def test_json_report_includes_license_info():
    data = json.loads(generate_json_report("demo", license_name="unknown"))
    assert data["license_info"]["status"] == "unverified"
    assert any("unverified" in warning for warning in data["warnings"])


def test_csv_report_includes_license_info():
    report = generate_csv_report("demo", license_name="CC-BY-4.0")
    assert "license,status,recognized" in report
    assert "Attribution required" in report
