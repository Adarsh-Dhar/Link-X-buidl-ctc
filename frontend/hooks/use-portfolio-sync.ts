"use client"

import { useEffect, useCallback } from "react"
import { useWallet } from "./use-wallet"

interface PortfolioData {
  wctcBalance: number
  usdcBalance: number
  wctcPrice: number
  totalValueUsd: number
}

export function usePortfolioSync() {
  const wallet = useWallet()

  const fetchServerBalances = useCallback(async () => {
    try {
      const res = await fetch("/api/wallet/balances", { cache: "no-store" })
      if (res.ok) {
        const data = await res.json()
        return {
          wctcBalance: Number(data.wctcBalance || 0),
          usdcBalance: Number(data.usdcBalance || 0),
        }
      }
    } catch (error) {
      console.warn("Could not fetch server wallet balances:", error)
    }
    return null
  }, [])

  // Fetch current WCTC/USDC price
  const fetchWctcPrice = useCallback(async (): Promise<number> => {
    try {
      // Try to get price from price endpoint
      const res = await fetch("/api/market/price/WCTC-USDC", {
        cache: "no-store",
      })
      if (res.ok) {
        const data = await res.json()
        return data.price || 0.06
      }
    } catch (error) {
      console.warn("Could not fetch WCTC price:", error)
    }

    // Try to get latest price from chart data
    try {
      const res = await fetch("/api/dashboard/chart", {
        cache: "no-store",
      })
      if (res.ok) {
        const data = await res.json()
        if (data.length > 0) {
          const latest = data[data.length - 1]
          if (latest.wctcBalance > 0 && latest.usdcBalance > 0) {
            return latest.usdcBalance / latest.wctcBalance
          }
        }
      }
    } catch (error) {
      console.warn("Could not get price from chart:", error)
    }

    // Fallback
    return 0.06
  }, [])

  // Save portfolio snapshot
  const savePortfolioSnapshot = useCallback(
    async (wctcBalance: number, usdcBalance: number, wctcPrice: number) => {
      try {
        const res = await fetch("/api/dashboard/save-snapshot", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            wctcBalance,
            usdcBalance,
            wctcPrice,
          }),
        })

        if (res.ok) {
          const data = await res.json()
          return data.snapshot
        }
      } catch (error) {
        console.error("Failed to save portfolio snapshot:", error)
      }
      return null
    },
    []
  )

  // Sync portfolio data and save snapshots
  const syncPortfolio = useCallback(async (): Promise<PortfolioData | null> => {
    try {
      let wctcBalance = 0
      let usdcBalance = 0
      let hasReliableBalances = false

      const walletWctc = wallet.balance ? parseFloat(wallet.balance) : 0
      const walletUsdc = wallet.usdcBalance ? parseFloat(wallet.usdcBalance) : 0

      if (wallet.isConnected && (walletWctc > 0 || walletUsdc > 0)) {
        wctcBalance = walletWctc
        usdcBalance = walletUsdc
        hasReliableBalances = true
      } else {
        const serverBalances = await fetchServerBalances()
        if (serverBalances) {
          wctcBalance = serverBalances.wctcBalance
          usdcBalance = serverBalances.usdcBalance
          hasReliableBalances = true
        }
      }

      if (!hasReliableBalances) {
        return null
      }

      const wctcPrice = await fetchWctcPrice()
      if (!Number.isFinite(wctcPrice) || wctcPrice <= 0) {
        return null
      }

      // Prevent transient zero spikes from failed balance reads
      if (wctcBalance === 0 && usdcBalance === 0) {
        return null
      }

      const totalValueUsd = wctcBalance * wctcPrice + usdcBalance

      // Save snapshot to database
      await savePortfolioSnapshot(wctcBalance, usdcBalance, wctcPrice)

      return {
        wctcBalance,
        usdcBalance,
        wctcPrice,
        totalValueUsd,
      }
    } catch (error) {
      console.error("Portfolio sync error:", error)
      return null
    }
  }, [wallet, fetchWctcPrice, savePortfolioSnapshot, fetchServerBalances])

  // Set up periodic sync every minute
  useEffect(() => {
    // Sync immediately on mount if wallet connected
    if (wallet.isConnected) {
      syncPortfolio()
    }

    // Then sync every 60 seconds
    const interval = setInterval(() => {
      if (wallet.isConnected) {
        syncPortfolio()
      }
    }, 60000)

    return () => clearInterval(interval)
  }, [wallet.isConnected, syncPortfolio])

  return { syncPortfolio }
}
