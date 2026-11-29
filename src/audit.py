from sqlalchemy import create_engine, text
from src import config

# Reuse the restricted database account
engine = create_engine(config.AGENT_DB_URL)


def write_audit_log(
    session_id: str,
    event_type: str,
    content,
    tool_name: str | None = None
):
    """Insert an event into the audit table."""

    try:
        # Open a connection and start a transaction
        with engine.begin() as conn:

            # Insert the audit record using parameters
            conn.execute(
                text("""
                    INSERT INTO AUDIT.AgentAuditLog
                    (SessionID, EventType, ToolName, Content)
                    VALUES (:sid, :event, :tool, :content)
                """),
                {
                    "sid": session_id,
                    "event": event_type,
                    "tool": tool_name,
                    "content": str(content)
                }
            )

    except Exception as e:
        # Logging failure should not crash our demo
        print(f"Audit log failed: {e}")