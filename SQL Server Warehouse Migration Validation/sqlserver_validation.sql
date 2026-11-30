/*
  Public synthetic demonstration only. Run in a test SQL Server session.
  Temporary tables are used; no persistent objects or production connection.
*/
CREATE TABLE #SourceSnapshot (
    business_key int NOT NULL,
    status varchar(20) NULL,
    amount decimal(12,2) NULL,
    city nvarchar(80) NULL
);
CREATE TABLE #TargetSnapshot (
    business_key int NOT NULL,
    status varchar(20) NULL,
    amount decimal(12,2) NULL,
    city nvarchar(80) NULL
);

INSERT INTO #SourceSnapshot VALUES
 (1001, 'ACTIVE', 120.00, N'Edmonton'),
 (1002, 'ACTIVE', 250.00, N'Calgary'),
 (1003, 'INACTIVE', 90.00, N'Red Deer'),
 (1004, 'ACTIVE', 75.00, N'Lethbridge');
INSERT INTO #TargetSnapshot VALUES
 (1001, 'ACTIVE', 120.00, N'Edmonton'),
 (1002, 'ACTIVE', 255.00, N'Calgary'),
 (1003, 'INACTIVE', 90.00, N'Red Deer'),
 (1003, 'INACTIVE', 90.00, N'Red Deer'), -- deliberate duplicate
 (1005, 'ACTIVE', 33.00, N'Grande Prairie'); -- target-only row

-- Snapshot counts; duplicate keys are separately visible below.
SELECT 'source' AS side, COUNT_BIG(*) AS record_count FROM #SourceSnapshot
UNION ALL
SELECT 'target', COUNT_BIG(*) FROM #TargetSnapshot;

-- Key coverage and duplicate detection.
SELECT business_key, 'DUPLICATE_SOURCE_KEY' AS reason_code
FROM #SourceSnapshot GROUP BY business_key HAVING COUNT_BIG(*) > 1
UNION ALL
SELECT business_key, 'DUPLICATE_TARGET_KEY'
FROM #TargetSnapshot GROUP BY business_key HAVING COUNT_BIG(*) > 1;

SELECT s.business_key, 'MISSING_TARGET_RECORD' AS reason_code
FROM #SourceSnapshot AS s
WHERE NOT EXISTS (SELECT 1 FROM #TargetSnapshot AS t WHERE t.business_key = s.business_key)
UNION ALL
SELECT t.business_key, 'TARGET_ONLY_RECORD'
FROM #TargetSnapshot AS t
WHERE NOT EXISTS (SELECT 1 FROM #SourceSnapshot AS s WHERE s.business_key = t.business_key);

-- Field comparisons and null checks; comparisons use a single row per key after duplicates are surfaced.
WITH TargetOne AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY business_key ORDER BY business_key) AS rn
    FROM #TargetSnapshot
)
SELECT s.business_key, 'FIELD_MISMATCH' AS reason_code, 'amount' AS field_name
FROM #SourceSnapshot AS s
JOIN TargetOne AS t ON t.business_key = s.business_key AND t.rn = 1
WHERE s.amount <> t.amount
UNION ALL
SELECT s.business_key, 'TARGET_NULL', 'city'
FROM #SourceSnapshot AS s
JOIN TargetOne AS t ON t.business_key = s.business_key AND t.rn = 1
WHERE t.city IS NULL;

DROP TABLE #TargetSnapshot;
DROP TABLE #SourceSnapshot;
