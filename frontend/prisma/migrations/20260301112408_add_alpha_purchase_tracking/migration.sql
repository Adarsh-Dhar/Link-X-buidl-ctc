-- CreateTable
CREATE TABLE "AlphaPurchase" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "nodeId" TEXT NOT NULL,
    "walletAddress" TEXT NOT NULL,
    "pricePaid" REAL NOT NULL,
    "txHash" TEXT,
    "purchasedAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "AlphaPurchase_nodeId_fkey" FOREIGN KEY ("nodeId") REFERENCES "AlphaNode" ("id") ON DELETE RESTRICT ON UPDATE CASCADE
);
