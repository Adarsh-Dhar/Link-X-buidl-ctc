"use client";

import { useEffect, useState } from "react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

export function DecisionLog() {
  const [decisions, setDecisions] = useState<any[]>([]);

  useEffect(() => {
    const fetchDecisions = async () => {
      try {
        const res = await fetch("/api/agent/decision-log");
        const data = await res.json();
        const logData = Array.isArray(data) ? data : (data.decisionLog || []);
        setDecisions(logData);
      } catch (e) {
        setDecisions([]);
      }
    };
    fetchDecisions();
    const interval = setInterval(fetchDecisions, 5000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="rounded-md border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Action</TableHead>
            <TableHead>Amount</TableHead>
            <TableHead className="text-right">Date and Time</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {decisions.length === 0 ? (
            <TableRow key="empty-row">
              <TableCell colSpan={3} className="text-center py-4 text-muted-foreground">
                No decisions yet.
              </TableCell>
            </TableRow>
          ) : (
            decisions.map((d, idx) => {
              let details = { action: "TRADE", amount: "N/A" };
              try {
                if (d.context && d.context.trim().startsWith('{')) {
                  const parsed = JSON.parse(d.context);
                  details.action = parsed.action || "TRADE";
                  details.amount = parsed.amount || "N/A";
                } else {
                  details.amount = d.context; // Fallback for old string logs
                }
              } catch (e) {}

              // Use d.id if present and stable, otherwise fallback to decidedAt+idx
              const key = d.id ? d.id : `${d.decidedAt || 'unknown'}-${idx}`;

              return (
                <TableRow key={key}>
                  <TableCell className="font-bold text-primary uppercase">{details.action}</TableCell>
                  <TableCell>{details.amount}</TableCell>
                  <TableCell className="text-right text-muted-foreground text-xs">
                    {new Date(d.decidedAt).toLocaleString()}
                  </TableCell>
                </TableRow>
              );
            })
          )}
        </TableBody>
      </Table>
    </div>
  );
}