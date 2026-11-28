import os
import urllib.parse
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)

# Centralized model and Pinecone configuration
OPENAI_MODEL = os.getenv("OPENAI_MODEL")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
PINECONE_INDEX = os.getenv("PINECONE_INDEX", "cold-chain-sop")


# Reusable function to build a database connection URL
def sql_url(user: str, password: str) -> str:
    """Build a SQLAlchemy connection URL for SQL Server."""

    conn_str = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={os.getenv('SQL_SERVER')};"
        f"DATABASE={os.getenv('SQL_DATABASE')};"
        f"UID={user};PWD={password};"
        "Encrypt=yes;TrustServerCertificate=yes;"
    )

    # Encode the connection string into a valid URL
    return "mssql+pyodbc:///?odbc_connect=" + urllib.parse.quote_plus(conn_str)


# Read-only connection for the AI agent
AGENT_DB_URL = sql_url(
    os.getenv("SQL_AGENT_USER"),
    os.getenv("SQL_AGENT_PASSWORD")
)

# Admin connection for future audit logging
ADMIN_DB_URL = sql_url(
    os.getenv("SQL_ADMIN_USER"),
    os.getenv("SQL_ADMIN_PASSWORD")
)