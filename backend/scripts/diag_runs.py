"""One-off diagnostics for run/job/usage state."""
from sqlalchemy import create_engine, text

from app.config.settings import get_settings

get_settings.cache_clear()
engine = create_engine(get_settings().database_url)

with engine.connect() as conn:
    runs = conn.execute(
        text(
            """
            SELECT r.id::text, r.status, r.graph_version, r.created_at,
                   j.status AS job_status, j.locked_by
            FROM consultation_runs r
            LEFT JOIN run_jobs j ON j.run_id = r.id
            ORDER BY r.created_at DESC
            LIMIT 8
            """
        )
    ).fetchall()
    print("=== Recent runs ===")
    for row in runs:
        print(row)

    if not runs:
        raise SystemExit(0)

    rid = runs[0][0]
    ex = conn.execute(
        text(
            """
            SELECT agent_type, status,
                   LEFT(COALESCE(output_payload::text, ''), 100),
                   token_usage::text
            FROM agent_executions
            WHERE run_id = CAST(:rid AS uuid)
            ORDER BY sequence_order
            """
        ),
        {"rid": rid},
    ).fetchall()
    print(f"\n=== Executions for latest run {rid} ===")
    for row in ex:
        print(row)

    usage = conn.execute(
        text(
            """
            SELECT agent_type, provider, model_name, total_tokens, estimated_cost_usd
            FROM llm_usage
            WHERE run_id = CAST(:rid AS uuid)
            """
        ),
        {"rid": rid},
    ).fetchall()
    print("\n=== llm_usage ===")
    for row in usage:
        print(row)

    pending = conn.execute(
        text(
            """
            SELECT id::text, run_id::text, status, locked_by, last_error
            FROM run_jobs
            WHERE status IN ('pending', 'processing')
            ORDER BY created_at DESC
            LIMIT 10
            """
        )
    ).fetchall()
    print("\n=== Pending/processing jobs ===")
    for row in pending:
        print(row)
