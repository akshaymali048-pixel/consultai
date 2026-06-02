"""Local ops snapshot: DB connectivity, run counts, LLM client type."""
from sqlalchemy import create_engine, text

from app.config.settings import get_settings

def main() -> None:
    s = get_settings()
    print("agent_mode", s.agent_execution_mode)
    print("graph", s.graph_version)
    print("openai_model", s.openai_model)
    try:
        e = create_engine(s.database_url)
        with e.connect() as c:
            c.execute(text("SELECT 1"))
            print("db", "ok")
            for row in c.execute(
                text(
                    "SELECT status::text, count(*) FROM consultation_runs "
                    "GROUP BY status ORDER BY 1"
                )
            ):
                print("run_status", row[0], row[1])
            row = c.execute(
                text(
                    "SELECT id::text, status::text, error_summary "
                    "FROM consultation_runs ORDER BY created_at DESC LIMIT 5"
                )
            ).fetchall()
            print("recent_runs")
            for r in row:
                print(" ", r)
            row = c.execute(
                text(
                    "SELECT status::text, count(*) FROM run_jobs GROUP BY status"
                )
            ).fetchall()
            print("run_jobs", row)
            stub = c.execute(
                text(
                    "SELECT provider, count(*) FROM llm_usage "
                    "GROUP BY provider ORDER BY count(*) DESC LIMIT 5"
                )
            ).fetchall()
            print("llm_providers", stub)
            active = c.execute(
                text(
                    "SELECT id::text, project_id::text, status::text "
                    "FROM consultation_runs "
                    "WHERE status::text IN ('pending','queued','running') "
                    "ORDER BY created_at DESC LIMIT 10"
                )
            ).fetchall()
            print("active_runs", active)
    except Exception as ex:
        print("db", "fail", ex)

    from app.infrastructure.llm.factory import get_llm_client

    client = get_llm_client()
    print("llm_client", type(client).__name__, getattr(client, "provider", None))


if __name__ == "__main__":
    main()
