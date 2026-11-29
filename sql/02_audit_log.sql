-- Create a separate schema for audit logs
IF SCHEMA_ID('AUDIT') IS NULL
    EXEC('CREATE SCHEMA AUDIT');
GO

-- Create the audit table if it doesn't exist
IF OBJECT_ID('AUDIT.AgentAuditLog') IS NULL
CREATE TABLE AUDIT.AgentAuditLog (
    LogID INT IDENTITY(1,1) PRIMARY KEY,
    LoggedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    SessionID NVARCHAR(100) NOT NULL,
    EventType NVARCHAR(50) NOT NULL,
    ToolName NVARCHAR(100) NULL,
    Content NVARCHAR(MAX) NULL
);
GO

-- Allow the application to insert audit records
GRANT INSERT ON AUDIT.AgentAuditLog TO USR_FDE_RO;
GO