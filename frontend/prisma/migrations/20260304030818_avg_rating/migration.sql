-- RedefineTables
PRAGMA defer_foreign_keys=ON;
PRAGMA foreign_keys=OFF;
CREATE TABLE "new_LogRating" (
    "id" TEXT NOT NULL PRIMARY KEY,
    "txId" TEXT NOT NULL,
    "rating" INTEGER NOT NULL,
    "comment" TEXT,
    "createdAt" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" DATETIME NOT NULL,
    CONSTRAINT "LogRating_txId_fkey" FOREIGN KEY ("txId") REFERENCES "NodePurchaseTransaction" ("id") ON DELETE RESTRICT ON UPDATE CASCADE
);
INSERT INTO "new_LogRating" ("comment", "createdAt", "id", "rating", "txId", "updatedAt") SELECT "comment", "createdAt", "id", "rating", "txId", "updatedAt" FROM "LogRating";
DROP TABLE "LogRating";
ALTER TABLE "new_LogRating" RENAME TO "LogRating";
CREATE UNIQUE INDEX "LogRating_txId_key" ON "LogRating"("txId");
PRAGMA foreign_keys=ON;
PRAGMA defer_foreign_keys=OFF;
