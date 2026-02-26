-- RedefineTables
PRAGMA defer_foreign_keys=ON;
PRAGMA foreign_keys=OFF;
CREATE TABLE "new_TradeDecision" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "tradeId" TEXT,
    "dataLogId" TEXT,
    "context" TEXT,
    "decidedAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "TradeDecision_tradeId_fkey" FOREIGN KEY ("tradeId") REFERENCES "Trade" ("id") ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT "TradeDecision_dataLogId_fkey" FOREIGN KEY ("dataLogId") REFERENCES "DataLog" ("id") ON DELETE SET NULL ON UPDATE CASCADE
);
INSERT INTO "new_TradeDecision" ("context", "dataLogId", "decidedAt", "id", "tradeId") SELECT "context", "dataLogId", "decidedAt", "id", "tradeId" FROM "TradeDecision";
DROP TABLE "TradeDecision";
ALTER TABLE "new_TradeDecision" RENAME TO "TradeDecision";
PRAGMA foreign_keys=ON;
PRAGMA defer_foreign_keys=OFF;
