# Demonstration runbook

## 1. Successful live Ollama session

Start Ollama with the model named in `service/config/judge_v1.yaml`, start the service on port 8100, confirm `/ready` returns `ready: true` and `mode: live`, then launch Flutter with `NQ_RESPONSE_TIMEOUT_SECONDS=700`. On this local machine use `NQ_LLM_TIMEOUT=650` in the ignored service configuration. Complete all five rounds: for an appellant user, wait for the packet-rendered State submission before entering the round-four rebuttal, then request the scorecard.

## 2. API healthy, model unavailable

Stop Ollama or set `NQ_OLLAMA_MODEL` to a missing model. `/health` must remain `200 {"status":"ok"}` while `/ready` reports `ready: false`. Submitting in Flutter must show the degraded-state banner and Retry; it must not display judicial text.

## 3. Backend stopped

Stop uvicorn and submit. Flutter must show a bounded network failure with Retry and retain the transcript.

## 4. Scripted demonstration

Set `NQ_LLM_MODE=scripted` before starting uvicorn. The backend response and Flutter UI must visibly display **SCRIPTED DEMONSTRATION — NOT LIVE AI**. Never use this mode for baseline or final evaluation.
