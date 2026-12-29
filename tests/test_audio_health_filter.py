"""Tests for interactive failure-category filtering and filename search in Audio Health tab."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from mdc_audit.auditor import (
    AUDIO_FAILURE_CATEGORIES,
    AudioFileMetrics,
    filter_audio_metrics_df,
)

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def _sample_metrics_df() -> pd.DataFrame:
    rows = [
        AudioFileMetrics(
            filename="clean_001.wav",
            duration_sec=2.0,
            sample_rate=16000,
            channels=1,
            rms_db=-18.0,
            peak_amplitude=0.45,
            is_clipped=False,
            silence_ratio=0.10,
            dc_offset=0.001,
            zero_crossing_rate=0.08,
            snr_db=32.0,
            snr_flag=None,
            edge_silence_flag=False,
        ),
        AudioFileMetrics(
            filename="Clipped_002.wav",
            duration_sec=2.5,
            sample_rate=16000,
            channels=1,
            rms_db=-2.0,
            peak_amplitude=1.0,
            is_clipped=True,
            silence_ratio=0.05,
            dc_offset=0.002,
            zero_crossing_rate=0.10,
            snr_db=28.0,
            snr_flag=None,
            edge_silence_flag=False,
        ),
        AudioFileMetrics(
            filename="silent_003.wav",
            duration_sec=3.0,
            sample_rate=16000,
            channels=1,
            rms_db=-40.0,
            peak_amplitude=0.20,
            is_clipped=False,
            silence_ratio=0.65,
            dc_offset=0.001,
            zero_crossing_rate=0.02,
            snr_db=25.0,
            snr_flag=None,
            edge_silence_flag=False,
        ),
        AudioFileMetrics(
            filename="noisy_(take1).wav",
            duration_sec=2.2,
            sample_rate=16000,
            channels=1,
            rms_db=-14.0,
            peak_amplitude=0.60,
            is_clipped=False,
            silence_ratio=0.12,
            dc_offset=0.003,
            zero_crossing_rate=0.22,
            snr_db=11.5,
            snr_flag="noisy",
            edge_silence_flag=False,
        ),
        AudioFileMetrics(
            filename="dc_bias_005.wav",
            duration_sec=1.8,
            sample_rate=16000,
            channels=1,
            rms_db=-16.0,
            peak_amplitude=0.55,
            is_clipped=False,
            silence_ratio=0.08,
            dc_offset=0.025,
            zero_crossing_rate=0.07,
            snr_db=29.0,
            snr_flag=None,
            edge_silence_flag=False,
        ),
        AudioFileMetrics(
            filename="trailing_edge_006.wav",
            duration_sec=3.5,
            sample_rate=16000,
            channels=1,
            rms_db=-20.0,
            peak_amplitude=0.50,
            is_clipped=False,
            silence_ratio=0.45,
            dc_offset=0.001,
            zero_crossing_rate=0.06,
            snr_db=27.0,
            snr_flag=None,
            leading_silence_sec=0.1,
            trailing_silence_sec=1.8,
            edge_silence_flag=True,
        ),
    ]
    return pd.DataFrame([vars(item) for item in rows])


def test_supported_failure_categories_match_issue_contract():
    assert AUDIO_FAILURE_CATEGORIES == (
        "clipped",
        "high_silence",
        "noisy_snr",
        "high_dc_offset",
        "edge_silence",
    )


@pytest.mark.parametrize(
    ("category", "expected_filenames"),
    [
        ("clipped", ["Clipped_002.wav"]),
        ("high_silence", ["silent_003.wav"]),
        ("noisy_snr", ["noisy_(take1).wav"]),
        ("high_dc_offset", ["dc_bias_005.wav"]),
        ("edge_silence", ["trailing_edge_006.wav"]),
    ],
)
def test_each_individual_failure_category_isolates_matching_clips(category, expected_filenames):
    df = _sample_metrics_df()
    filtered = filter_audio_metrics_df(df, failure_categories=[category])
    assert filtered["filename"].tolist() == expected_filenames


def test_multiple_failure_categories_combine_as_union_and_intersect_with_search():
    df = _sample_metrics_df()
    union_df = filter_audio_metrics_df(
        df,
        failure_categories=["clipped", "edge_silence", "high_dc_offset"],
    )
    assert union_df["filename"].tolist() == [
        "Clipped_002.wav",
        "dc_bias_005.wav",
        "trailing_edge_006.wav",
    ]

    narrowed = filter_audio_metrics_df(
        df,
        failure_categories=["clipped", "edge_silence"],
        filename_query="  CLIPPED  ",
    )
    assert narrowed["filename"].tolist() == ["Clipped_002.wav"]


def test_filename_search_is_case_insensitive_and_treats_regex_characters_literally():
    df = _sample_metrics_df()
    matched = filter_audio_metrics_df(df, filename_query="(TAKE1)")
    assert matched["filename"].tolist() == ["noisy_(take1).wav"]

    no_match = filter_audio_metrics_df(df, filename_query="missing_clip.wav")
    assert no_match.empty
    assert list(no_match.columns) == list(df.columns)


def test_empty_dataframe_and_unknown_category_handling():
    empty_df = _sample_metrics_df().iloc[0:0].copy()
    res = filter_audio_metrics_df(
        empty_df,
        failure_categories=["clipped"],
        filename_query="abc",
    )
    assert res.empty

    with pytest.raises(ValueError, match="Unsupported audio failure category"):
        filter_audio_metrics_df(_sample_metrics_df(), failure_categories=["not_a_category"])


def test_audio_health_tab_interactive_filter_and_search_widgets(monkeypatch):
    try:
        import rpds  # noqa: F401
    except ImportError:
        # Local Windows environments blocking unsigned rpds.pyd inside st.line_chart
        monkeypatch.setattr(st, "line_chart", lambda *args, **kwargs: None)

    at = AppTest.from_file(str(APP_PATH), default_timeout=60)
    at.run()
    assert not at.exception

    assert (
        tuple(at.multiselect(key="audio_health_failure_filter").options)
        == AUDIO_FAILURE_CATEGORIES
    )
    assert at.text_input(key="audio_health_filename_search").value == ""
    assert any("Showing 24 of 24 clip(s)." in c.value for c in at.caption)

    # Built-in sample dataset intentionally clips sample_clip_002.wav and sample_clip_011.wav
    at.multiselect(key="audio_health_failure_filter").set_value(["clipped"]).run()
    assert not at.exception
    assert any("Showing 2 of 24 clip(s)." in c.value for c in at.caption)

    # Combine failure filter with filename substring search
    at.text_input(key="audio_health_filename_search").set_value("011").run()
    assert not at.exception
    assert any("Showing 1 of 24 clip(s)." in c.value for c in at.caption)
    matched_frames = [
        frame.value
        for frame in at.dataframe
        if "filename" in frame.value.columns and len(frame.value) == 1
    ]
    assert len(matched_frames) == 1
    assert matched_frames[0]["filename"].tolist() == ["sample_clip_011.wav"]

    # Zero-match state displays clear info message without throwing
    at.text_input(key="audio_health_filename_search").set_value("does_not_exist").run()
    assert not at.exception
    assert any("Showing 0 of 24 clip(s)." in c.value for c in at.caption)
    assert any("No clips match" in info.value for info in at.info)
