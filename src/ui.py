import os
import uuid
import pandas as pd
import streamlit as st

from sqlalchemy import create_engine
from src import config
from src.audit import write_audit_log

# Configure the web page
st.set_page_config(
    page_title="Cold-Chain Dispatch",
    page_icon="🧊",
    layout="wide"
)


# Load and reuse the agent across Streamlit reruns
@st.cache_resource
def load_agent():
    from src.agent import build_agent
    return build_agent()


# Database engine for viewing audit logs
@st.cache_resource
def admin_engine():
    return create_engine(config.ADMIN_DB_URL)


agent = load_agent()


# Create a unique ID for each Streamlit session
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

    # Store displayed chat messages
    st.session_state.history = []

# Create two tabs
chat_tab, audit_tab = st.tabs([
    "💬 Dispatch Console",
    "📋 Audit Log"
])


with chat_tab:

    # Display previous messages
    for role, past_text in st.session_state.history:
        st.chat_message(role).markdown(past_text)

    # Receive a new question
    if question := st.chat_input(
        "Ask about shipments, weather or SOP rules..."
    ):

        sid = st.session_state.thread_id

        # Display and log the user question
        st.chat_message("user").markdown(question)
        write_audit_log(sid, "USER_PROMPT", question)

        answer = ""

        with st.chat_message("assistant"):

            with st.status("Thinking...", expanded=True) as status:

                # Execute the LangGraph agent
                for update in agent.stream(
                    {"messages": [("user", question)]},
                    {"configurable": {"thread_id": sid}},
                    stream_mode="updates"
                ):

                    for node, data in update.items():

                        # Handle tool results
                        if node == "tools":
                            for m in data["messages"]:
                                st.caption(f"✅ {m.name} result")
                                st.text(str(m.content)[:500])

                                write_audit_log(
                                    sid, "TOOL_RESULT",
                                    m.content, m.name
                                )
                            continue

                        msg = data["messages"][-1]

                        # Handle requested tool calls
                        if msg.tool_calls:
                            for call in msg.tool_calls:
                                st.write(f"🔧 {call['name']}")

                                write_audit_log(
                                    sid, "TOOL_CALL",
                                    call["args"], call["name"]
                                )

                        # Extract only readable answer text
                        else:
                            answer = msg.text

                status.update(
                    label="Done",
                    state="complete",
                    expanded=False
                )

            st.markdown(answer)

        # Record the final answer
        write_audit_log(sid, "FINAL_ANSWER", answer)

        # Preserve chat history
        st.session_state.history += [
            ("user", question),
            ("assistant", answer)
        ]



with audit_tab:

    # Request the administrator password
    pw = st.text_input(
        "Admin password",
        type="password"
    )

    if pw and pw == os.getenv("SQL_ADMIN_PASSWORD"):

        # Retrieve the latest 100 audit records
        df = pd.read_sql(
            """
            SELECT TOP 100 *
            FROM AUDIT.AgentAuditLog
            ORDER BY LogID DESC
            """,
            admin_engine()
        )

        # Display records as a table
        st.dataframe(df)

    elif pw:
        st.error("Wrong password")