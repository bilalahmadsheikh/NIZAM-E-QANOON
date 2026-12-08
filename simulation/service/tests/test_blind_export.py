from evaluation.blind_export import anonymize


def test_blind_export_removes_condition_and_model_metadata():
    rows = anonymize([{
        "response_id": "probe::judge_v1",
        "condition": "valid_correction",
        "prompt_version": "judge_v1",
        "model_digest": "secret",
        "response": {"text": "Response", "citations": [{"id": "CRPC-423"}]},
    }], "test-salt")
    assert set(rows[0]) == {"response_id", "response_text", "authority_markers"}
    assert rows[0]["response_text"] == "Response"
    assert "judge_v1" not in str(rows[0])
