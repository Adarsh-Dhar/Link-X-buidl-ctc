/*
  Warnings:

  - You are about to drop the `DataLog` table. If the table is not empty, all the data it contains will be lost.
  - You are about to drop the column `logId` on the `LogRating` table. All the data in the column will be lost.
  - You are about to drop the column `dataLogId` on the `TradeDecision` table. All the data in the column will be lost.
  - Added the required column `txId` to the `LogRating` table without a default value. This is not possible if the table is not empty.

*/
-- DropTable
PRAGMA foreign_keys=off;
DROP TABLE "DataLog";
PRAGMA foreign_keys=on;

-- RedefineTables
PRAGMA defer_foreign_keys=ON;
PRAGMA foreign_keys=OFF;
CREATE TABLE "new_LogRating" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "txId" TEXT NOT NULL,
    "rating" INTEGER NOT NULL,
    "comment" TEXT,
    "createdAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "LogRating_txId_fkey" FOREIGN KEY ("txId") REFERENCES "NodePurchaseTransaction" ("id") ON DELETE RESTRICT ON UPDATE CASCADE
);
INSERT INTO "new_LogRating" ("comment", "createdAt", "id", "rating") SELECT "comment", "createdAt", "id", "rating" FROM "LogRating";
DROP TABLE "LogRating";
ALTER TABLE "new_LogRating" RENAME TO "LogRating";
CREATE UNIQUE INDEX "LogRating_txId_key" ON "LogRating"("txId");
CREATE TABLE "new_NodePurchaseTransaction" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "txHash" TEXT NOT NULL,
    "nodeName" TEXT NOT NULL,
    "pricePaid" REAL NOT NULL,
    "timestamp" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "nodeId" TEXT,
    "status" TEXT NOT NULL DEFAULT 'CONFIRMED',
    "toAddress" TEXT,
    "metadata" TEXT,
    "data" TEXT,
    "fetchedAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "createdAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" DATETIME NOT NULL,
    CONSTRAINT "NodePurchaseTransaction_nodeId_fkey" FOREIGN KEY ("nodeId") REFERENCES "AlphaNode" ("id") ON DELETE SET NULL ON UPDATE CASCADE
);
INSERT INTO "new_NodePurchaseTransaction" ("createdAt", "id", "metadata", "nodeId", "nodeName", "pricePaid", "status", "timestamp", "toAddress", "txHash", "updatedAt") SELECT "createdAt", "id", "metadata", "nodeId", "nodeName", "pricePaid", "status", "timestamp", "toAddress", "txHash", "updatedAt" FROM "NodePurchaseTransaction";
DROP TABLE "NodePurchaseTransaction";
ALTER TABLE "new_NodePurchaseTransaction" RENAME TO "NodePurchaseTransaction";
CREATE UNIQUE INDEX "NodePurchaseTransaction_txHash_key" ON "NodePurchaseTransaction"("txHash");
CREATE INDEX "NodePurchaseTransaction_nodeName_timestamp_idx" ON "NodePurchaseTransaction"("nodeName", "timestamp");
CREATE INDEX "NodePurchaseTransaction_timestamp_idx" ON "NodePurchaseTransaction"("timestamp");
CREATE TABLE "new_TradeDecision" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "tradeId" TEXT,
    "txId" TEXT,
    "context" TEXT,
    "decidedAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "TradeDecision_tradeId_fkey" FOREIGN KEY ("tradeId") REFERENCES "Trade" ("id") ON DELETE SET NULL ON UPDATE CASCADE
);
INSERT INTO "new_TradeDecision" ("context", "decidedAt", "id", "tradeId") SELECT "context", "decidedAt", "id", "tradeId" FROM "TradeDecision";
DROP TABLE "TradeDecision";
ALTER TABLE "new_TradeDecision" RENAME TO "TradeDecision";
PRAGMA foreign_keys=ON;
PRAGMA defer_foreign_keys=OFF;
