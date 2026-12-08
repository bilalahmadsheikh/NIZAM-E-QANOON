import hashlib

from launch_live_qwen import job_source


def test_kernel_source_carries_only_the_token_digest():
    token = "unit-test-token-0123456789-abcdefghij"
    source = job_source(token)
    assert token not in source
    assert hashlib.sha256(token.encode()).hexdigest() in source
    assert "UserSecretsClient" not in source
    assert "@SERVER@" not in source and "@TOKEN_SHA256@" not in source
    compile(source, "run_job.py", "exec")


def test_kernel_retries_a_refused_tunnel_without_reloading_the_model():
    source = job_source("unit-test-token-0123456789-abcdefghij")
    assert "tunnel_refused" in source and "for attempt in range(1, 9)" in source
    assert source.count("serve_qwen.py\"], env=") == 1
