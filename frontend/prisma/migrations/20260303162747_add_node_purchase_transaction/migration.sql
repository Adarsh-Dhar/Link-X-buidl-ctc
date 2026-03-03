-- CreateTable
CREATE TABLE "NodePurchaseTransaction" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "txHash" TEXT NOT NULL,
    "nodeName" TEXT NOT NULL,
    "pricePaid" REAL NOT NULL,
    "timestamp" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "nodeId" TEXT,
    "status" TEXT NOT NULL DEFAULT 'CONFIRMED',
    "toAddress" TEXT,
    "metadata" TEXT,
    "createdAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" DATETIME NOT NULL
);

-- CreateIndex
CREATE UNIQUE INDEX "NodePurchaseTransaction_txHash_key" ON "NodePurchaseTransaction"("txHash");

-- CreateIndex
CREATE INDEX "NodePurchaseTransaction_nodeName_timestamp_idx" ON "NodePurchaseTransaction"("nodeName", "timestamp");

-- CreateIndex
CREATE INDEX "NodePurchaseTransaction_timestamp_idx" ON "NodePurchaseTransaction"("timestamp");
