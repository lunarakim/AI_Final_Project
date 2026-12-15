"""Tests for the evaluation test set and reference answers (owner: Akim Lunara).

No Gemini calls: only files, pandas and the input check of evaluation/run.py.
"""

from __future__ import annotations

import ast
import json
from collections import Counter

import pandas as pd
import pytest

from evaluation import make_references as mr
from evaluation import run


@pytest.fixture(scope="module")
def built():
    return mr.build(mr.load_demo_csv())


@pytest.fixture(scope="module")
def refs():
    return json.loads(mr.REFERENCES_PATH.read_text(encoding="utf-8"))


def test_committed_files_pass_the_evaluation_input_check():
    questions, references = run._load_inputs(mr.QUESTIONS_PATH.parent)
    assert len(questions) == 30 and len(references) == 30


def test_committed_files_match_the_generator(built):
    questions, references, _ = built
    assert json.loads(mr.QUESTIONS_PATH.read_text(encoding="utf-8")) == questions
    assert json.loads(mr.REFERENCES_PATH.read_text(encoding="utf-8")) == references


def test_question_mix(built):
    questions, references, _ = built
    assert Counter(q["lang"] for q in questions) == {"en": 20, "ru": 10}
    statuses = Counter(r["expected_status"] for r in references.values())
    assert statuses == {"ok": 25, "clarification": 2, "refusal": 3}
    for ref in references.values():
        if ref["expected_status"] == "ok":
            assert ref["expected_tools"] and ref["expected_values"]  # every factual question is checkable
        else:
            assert ref["expected_tools"] == [] and ref["expected_values"] == {}


def test_references_are_independent_of_analytics_and_agent():
    tree = ast.parse(mr.Path(mr.__file__).read_text(encoding="utf-8"))
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imported |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert not any(name.startswith(("analytics", "agent", "ui")) for name in imported)


@pytest.mark.parametrize("qid, name, expected", [
    ("Q01", "roas", 2.46),                     # data/DATASET.md: total ROAS 2.46
    ("Q02", "ad_spend", 160335.92),
    ("Q02", "revenue", 394624.95),
    ("Q04", "Email_roas", 8.98),
    ("Q05", "TikTok_roas", 0.98),
    ("Q06", "Brand Awareness_cpa", 158.75),
    ("Q14", "ad_spend_a", 41862.26),           # September spend
    ("Q14", "ad_spend_b", 66198.78),           # November spend
    ("Q15", "roas_2026-11-09", 1.81),          # weak week
    ("Q16", "roas_2026-09", 1.10),             # TikTok monthly ROAS 1.10 -> 1.01 -> 0.89
    ("Q16", "roas_2026-11", 0.89),
    ("Q17", "Instagram_roas_a", 1.53),         # Instagram 1.53 -> 0.20 in the week of 9 Nov
    ("Q26", "roas_a", 2.66),
    ("Q26", "roas_b", 2.31),
])
def test_references_match_dataset_documentation(refs, qid, name, expected):
    assert refs[qid]["expected_values"][name] == pytest.approx(expected, abs=0.005)


def test_facebook_conversion_rate_decline(refs):
    values = refs["Q13"]["expected_values"]
    assert values["conversion_rate_a"] == pytest.approx(0.0314, abs=5e-5)
    assert values["conversion_rate_b"] == pytest.approx(0.0230, abs=5e-5)


def test_totals_sum_first_and_handle_zero():
    rows = pd.DataFrame({"impressions": [100, 0], "clicks": [10, 0], "ad_spend": [20.0, 0.0],
                         "conversions": [0, 0], "revenue": [0.0, 0.0]})
    result = mr.totals(rows)
    assert result["ctr"] == 0.1 and result["cpc"] == 2.0
    assert result["cpa"] is None  # zero conversions -> no CPA
    assert mr.totals(rows.iloc[[1]])["roas"] is None


def test_contribution_formula():
    df = pd.DataFrame({
        "date": pd.to_datetime(["2026-01-01", "2026-01-01", "2026-01-08", "2026-01-08"]),
        "channel": ["A", "B", "A", "B"], "ad_spend": [50.0, 50.0, 50.0, 50.0], "revenue": [100.0, 100.0, 100.0, 0.0],
    })
    # A: share 0.5*ROAS 2 in both weeks -> 0; B: 0.5*0 - 0.5*2 = -1
    result = mr.contribution(df, ("2026-01-01", "2026-01-07"), ("2026-01-08", "2026-01-14"))
    assert result == {"A": 0.0, "B": -1.0}


@pytest.mark.parametrize("name, value, kept", [
    ("roas", 2.4612, True), ("Facebook_contribution", -0.2845, False),
    ("ctr", 0.01754, True), ("Google Ads_ctr", 0.04469, True), ("conversions", 630, True),
])
def test_rounding_filter(name, value, kept):
    assert mr.survives_rounding(name, value) is kept
