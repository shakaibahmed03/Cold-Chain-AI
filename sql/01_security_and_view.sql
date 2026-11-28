-- 1. Create a schema to organize agent-facing views
IF SCHEMA_ID('FDE_VIEWS') IS NULL
    EXEC('CREATE SCHEMA FDE_VIEWS');
GO

-- 2. Create a view with readable column names
CREATE OR ALTER VIEW FDE_VIEWS.VW_ACTIVE_FLEET AS
SELECT
    TS_UTC AS [Timestamp],
    V_LAT AS [Latitude],
    V_LON AS [Longitude],
    CAST(IOT_TEMP_VAL_C AS FLOAT) AS [Current_Temperature_C],
    CGO_COND_CD AS [Cargo_Condition_Code],
    RISK_CLS_TXT AS [Risk_Classification],
    DELAY_PROB_DEC AS [Delay_Probability],
    PRT_CNG_LVL AS [Port_Congestion_Level],
    RT_RSK_IDX AS [Route_Risk_Index]
FROM dbo.fleet_history;
GO

-- 3. Create a login to connect to SQL Server
IF SUSER_ID('USR_FDE_RO') IS NULL
    CREATE LOGIN USR_FDE_RO 
    WITH PASSWORD = '$(AGENT_PW)';

-- 4. Create a user inside the database
IF USER_ID('USR_FDE_RO') IS NULL
    CREATE USER USR_FDE_RO FOR LOGIN USR_FDE_RO;
GO

-- 5. Allow the agent to read the view
GRANT SELECT ON FDE_VIEWS.VW_ACTIVE_FLEET
TO USR_FDE_RO;

-- 6. Block direct access to the raw table
DENY SELECT ON dbo.fleet_history
TO USR_FDE_RO;

-- 7. Block modifications in the dbo schema
DENY INSERT, UPDATE, DELETE, ALTER
ON SCHEMA::dbo TO USR_FDE_RO;
GO