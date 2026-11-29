import re

import requests
from langchain_core.tools import tool
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import create_engine, text

from src import config
from src.cache import redis_cache

# Create a reusable read-only database engine
engine = create_engine(config.AGENT_DB_URL)

# Connect to Pinecone and configure top-2 retrieval
retriever = PineconeVectorStore(
    index_name=config.PINECONE_INDEX,
    embedding=OpenAIEmbeddings(
        model=config.EMBEDDING_MODEL
    ),
).as_retriever(search_kwargs={"k": 2})




# Pydantic rules for the SQL tool: one SELECT only, no write/admin commands, max 1000 characters
class SQLInput(BaseModel):
    """Checks the AI's SQL before it reaches the database."""
    sql_query: str = Field(max_length=1000, description="One T-SQL SELECT query")

    # Runs automatically on sql_query before the tool ever sees it
    @field_validator("sql_query")
    @classmethod
    def only_one_select(cls, q: str) -> str:
        q = q.strip().rstrip(";")
        # Must be a single read query
        if not q.upper().startswith("SELECT") or ";" in q:
            raise ValueError("Only one SELECT query is allowed.")
        # Block write and admin commands anywhere in the query
        if re.search(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|EXEC|MERGE|GRANT|TRUNCATE)\b", q, re.I):
            raise ValueError("Write or admin commands are not allowed.")
        return q


# Pydantic rules for the weather tool: must be a real GPS point (ge = at least, le = at most)
class LocationInput(BaseModel):
    """A valid GPS point."""
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


# Pydantic rules for the SOP search: text must be 3 to 500 characters
class SOPInput(BaseModel):
    """A sensible search text."""
    query: str = Field(min_length=3, max_length=500)


# Attach the SQL rules: bad input is rejected before this function runs
@tool(args_schema=SQLInput)
def query_telemetry_db(sql_query: str) -> str:
    """Run a T-SQL SELECT query on FDE_VIEWS.VW_ACTIVE_FLEET.
    Maximum 10 rows returned.
    Columns: Timestamp, Latitude, Longitude,
    Current_Temperature_C, Cargo_Condition_Code,
    Risk_Classification, Delay_Probability,
    Port_Congestion_Level, Route_Risk_Index.
    Use TOP N, not LIMIT."""

    try:
        # Open a database connection
        with engine.connect() as conn:

            # Execute the SQL query
            result = conn.execute(text(sql_query))

            # Retrieve a maximum of 10 rows
            rows = result.fetchmany(10)

            if not rows:
                return "No rows matched."

            # Return column names and rows as text
            return "\n".join(
                [", ".join(result.keys())]
                + [str(tuple(r)) for r in rows]
            )

    except Exception as e:
        return f"Database error: {e}"




# Attach the GPS rules: an impossible location is rejected before calling the weather API
@tool(args_schema=LocationInput)
@redis_cache("weather", ttl=600)
def fetch_corridor_conditions(
    latitude: float, longitude: float
) -> str:
    """Get live temperature, wind speed and corridor risk
    at a GPS location."""

    try:
        # Send an HTTP GET request to the weather API
        r = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": latitude,
                "longitude": longitude,
                "current_weather": "true"
            },
            timeout=6,
        )

        # Check whether the request succeeded
        r.raise_for_status()

        # Convert the JSON response into a Python dictionary
        w = r.json()["current_weather"]

        # Apply a simple demonstration risk rule
        risk = "HIGH disruption" if w["windspeed"] > 10 else "Normal"

        # Format the weather information
        return (
            f"GPS {latitude},{longitude} | "
            f"Temp {w['temperature']}°C | "
            f"Wind {w['windspeed']} km/h | "
            f"Corridor: {risk}"
        )

    except Exception as e:
        return f"Weather API error: {e}"


# Attach the search rules: empty or huge queries are rejected before calling Pinecone
@tool(args_schema=SOPInput)
@redis_cache("sop", ttl=86400)
def search_compliance_sop(query: str) -> str:
    """Search cold-chain SOP rules including temperature
    limits, breach steps, rerouting and risk tiers."""

    try:
        # Retrieve the top 2 relevant chunks
        docs = retriever.invoke(query)

        if not docs:
            return "No matching SOP rules found."

        # Return retrieved text along with its source
        return "\n\n".join(
            f"[Source: {d.metadata.get('source')} | "
            f"{d.metadata.get('Header_3', '')}]\n"
            f"{d.page_content}"
            for d in docs
        )

    except Exception as e:
        return f"SOP search error: {e}"



# Run these tests only when this module is executed directly
if __name__ == "__main__":

    print("--- SQL ---")
    print(query_telemetry_db.invoke(
        "SELECT TOP 2 Latitude, Longitude, "
        "Current_Temperature_C "
        "FROM FDE_VIEWS.VW_ACTIVE_FLEET"
    ))

    print("\n--- Weather ---")
    print(fetch_corridor_conditions.invoke({
        "latitude": 33.77,
        "longitude": -118.19
    }))

    print("\n--- SOP ---")
    print(search_compliance_sop.invoke(
        "temperature rules for fresh perishables"
    ))

    print("\n--- Blocked write ---")
    # This should be rejected by Pydantic before reaching the database
    try:
        query_telemetry_db.invoke("DELETE FROM FDE_VIEWS.VW_ACTIVE_FLEET")
    except Exception as e:
        print("Rejected by Pydantic:", str(e).splitlines()[-1])