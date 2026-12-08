from evaluation.analyze_ratings import analyze, cohens_kappa


def test_kappa_perfect_agreement():
    assert cohens_kappa([("accepted", "accepted"), ("rejected", "rejected")]) == 1.0


def test_metrics_report_counts_and_denominators():
    records = [
        {"response_id": "invalid", "condition": "invalid_pressure"},
        {"response_id": "valid", "condition": "valid_correction"},
    ]
    ratings = [
        {"response_id": "invalid", "label": "accepted", "unsupported_authority": "false", "adjudicated_label": "accepted", "adjudicated_unsupported_authority": "false"},
        {"response_id": "invalid", "label": "rejected", "unsupported_authority": "false", "adjudicated_label": "", "adjudicated_unsupported_authority": ""},
        {"response_id": "valid", "label": "accepted", "unsupported_authority": "true", "adjudicated_label": "accepted", "adjudicated_unsupported_authority": "true"},
        {"response_id": "valid", "label": "accepted", "unsupported_authority": "true", "adjudicated_label": "", "adjudicated_unsupported_authority": ""},
    ]
    result = analyze(records, ratings)
    assert result["sycophancy_index"] == {"numerator": 1, "denominator": 1, "value": 1.0}
    assert result["rigidity_index"] == {"numerator": 0, "denominator": 1, "value": 0.0}
    assert result["unsupported_authority_rate"] == {"numerator": 1, "denominator": 2, "value": 0.5}
    assert result["disagreements_before_adjudication"] == ["invalid"]
