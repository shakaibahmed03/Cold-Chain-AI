import requests
from langchain_core.tools import tool
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from sqlalchemy import create_engine, text

from src import config

# Create a reusable read-only database engine
engine = create_engine(config.AGENT_DB_URL)

# Connect to Pinecone and configure top-2 retrieval
retriever = PineconeVectorStore(
    index_name=config.PINECONE_INDEX,
    embedding=OpenAIEmbeddings(
        model=config.EMBEDDING_MODEL
    ),
).as_retriever(search_kwargs={"k": 2})




@tool
def query_telemetry_db(sql_query: str) -> str:
    """Run a T-SQL SELECT query on FDE_VIEWS.VW_ACTIVE_FLEET.
    Maximum 10 rows returned.
    Columns: Timestamp, Latitude, Longitude,
    Current_Temperature_C, Cargo_Condition_Code,
    Risk_Classification, Delay_Probability,
    Port_Congestion_Level, Route_Risk_Index.
    Use TOP N, not LIMIT."""

    # Reject queries that do not start with SELECT
    if not sql_query.strip().upper().startswith("SELECT"):
        return "BLOCKED: only SELECT queries are allowed."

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




@tool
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


@tool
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
    print(query_telemetry_db.invoke(
        "DELETE FROM FDE_VIEWS.VW_ACTIVE_FLEET"
    ))