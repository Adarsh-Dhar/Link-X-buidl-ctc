/*
  Warnings:

  - Added the required column `updatedAt` to the `LogRating` table without a default value. This is not possible if the table is not empty.

*/
-- CreateTable
CREATE TABLE "RatingHistory" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "nodeId" TEXT NOT NULL,
    "averageRating" REAL NOT NULL,
    "totalRatings" INTEGER NOT NULL,
    "timestamp" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- RedefineTables
PRAGMA defer_foreign_keys=ON;
PRAGMA foreign_keys=OFF;
CREATE TABLE "new_LogRating" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "txId" TEXT NOT NULL,
    "rating" INTEGER NOT NULL,
    "comment" TEXT,
    "createdAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "LogRating_txId_fkey" FOREIGN KEY ("txId") REFERENCES "NodePurchaseTransaction" ("id") ON DELETE RESTRICT ON UPDATE CASCADE
);
INSERT INTO "new_LogRating" ("comment", "createdAt", "id", "rating", "txId") SELECT "comment", "createdAt", "id", "rating", "txId" FROM "LogRating";
DROP TABLE "LogRating";
ALTER TABLE "new_LogRating" RENAME TO "LogRating";
CREATE UNIQUE INDEX "LogRating_txId_key" ON "LogRating"("txId");
PRAGMA foreign_keys=ON;
PRAGMA defer_foreign_keys=OFF;

-- CreateIndex
CREATE INDEX "RatingHistory_nodeId_timestamp_idx" ON "RatingHistory"("nodeId", "timestamp");
