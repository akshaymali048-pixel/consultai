# Backend scripts

Operational and validation utilities. Not imported by the API or worker.

| Script | Purpose |
|--------|---------|
| `health_check.py` | Local DB/LLM connectivity snapshot |
| `diag_runs.py` | Inspect recent runs and job queue state |
| `run_openai_validation_gate.py` | Discovery quality gate (LLM) |
| `run_implementation_validation_gate.py` | Implementation pipeline gate |
| `run_discovery_quality_gate.py` | Discovery scoring gate |

Run from `backend/` with `PYTHONPATH=.` or `python -m` after `pip install -e ".[dev]"`.
