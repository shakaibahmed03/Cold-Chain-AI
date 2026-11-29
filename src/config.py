import os
import urllib.parse
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)

# Centralized model and Pinecone configuration
OPENAI_MODEL = os.getenv("OPENAI_MODEL")
# Backup model used when the main one keeps failing (optional).
# Any OpenAI-compatible provider works (e.g. Groq): set its address and key.
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL")
FALLBACK_BASE_URL = os.getenv("FALLBACK_BASE_URL")
FALLBACK_API_KEY = os.getenv("FALLBACK_API_KEY")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
PINECONE_INDEX = os.getenv("PINECONE_INDEX", "cold-chain-sop")
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
POSTGRES_URL = os.getenv("POSTGRES_URL")
# Login: secret used to sign tokens, and the two demo account passwords
JWT_SECRET = os.getenv("JWT_SECRET")
DISPATCHER_PASSWORD = os.getenv("DISPATCHER_PASSWORD")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")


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