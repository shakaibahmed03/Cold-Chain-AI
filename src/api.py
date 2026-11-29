"""FastAPI backend: the frontend sends a question and the agent's steps stream back live (SSE)."""
import json
import uuid

from fastapi import Depends, FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text

from src import config
from src.agent import build_agent
from src.audit import write_audit_log
from src.auth import create_token, rate_limit, require_admin

app = FastAPI(title="Cold-Chain Dispatch API")

# Built once at startup; every request shares it and its Postgres connection pool
agent = build_agent()

# Admin connection, used only by the admin-only /audit endpoint
admin_engine = create_engine(config.ADMIN_DB_URL)


# What the login form sends
class LoginRequest(BaseModel):
    username: str
    password: str


# What the frontend sends: a question, plus the chat id to continue (none = new chat)
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    thread_id: str | None = None


# One Server-Sent Event: an event name plus JSON data, ended by a blank line
def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


# Quick check that the server is up (Docker and deploys use this later)
@app.get("/health")
def health():
    return {"status": "ok"}


# Check the password and hand back a token for the next requests
@app.post("/login")
def login(req: LoginRequest):
    return {"access_token": create_token(req.username, req.password), "token_type": "bearer"}


# Run the agent and stream each step to the browser as it happens
@app.post("/chat")
def chat(req: ChatRequest, user: dict = Depends(rate_limit)):
    thread_id = req.thread_id or str(uuid.uuid4())
    # Prefix with the username so nobody can open another user's chat by guessing its id
    chat_key = f"{user['sub']}:{thread_id}"

    def events():
        write_audit_log(chat_key, "USER_PROMPT", req.message)
        try:
            for update in agent.stream(
                {"messages": [("user", req.message)]},
                {"configurable": {"thread_id": chat_key}},
                stream_mode="updates",
            ):
                for node, data in update.items():
                    for msg in data["messages"]:
                        if node == "tools":
                            write_audit_log(chat_key, "TOOL_RESULT", msg.content, msg.name)
                            yield sse("tool_result", {"tool": msg.name, "output": str(msg.content)[:500]})
                        elif msg.tool_calls:
                            for call in msg.tool_calls:
                                write_audit_log(chat_key, "TOOL_CALL", call["args"], call["name"])
                                yield sse("tool_call", {"tool": call["name"], "args": call["args"]})
                        else:
                            write_audit_log(chat_key, "FINAL_ANSWER", msg.text)
                            yield sse("answer", {"text": msg.text})
        except Exception as e:
            # Loop limit hit or both models failed: log the details, show the user a plain message
            print(f"Agent failed for {chat_key}: {e}")
            yield sse("error", {"message": "Sorry, something went wrong. Please try again."})
        yield sse("done", {"thread_id": thread_id})

    return StreamingResponse(events(), media_type="text/event-stream")


# Admins only: the latest 100 audit records
@app.get("/audit")
def audit(user: dict = Depends(require_admin)):
    with admin_engine.connect() as conn:
        rows = conn.execute(text("SELECT TOP 100 * FROM AUDIT.AgentAuditLog ORDER BY LogID DESC")).mappings().all()
    return [dict(r) for r in rows]
