import { motion } from "framer-motion";
import { useState, useEffect } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Clock, Zap } from "lucide-react";

const API_BASE = "http://localhost:8000";

interface Trade {
  id: string;
  pair: string;
  type: "BUY" | "SELL";
  entryPrice: string;
  sl: string;
  tp: string;
  rr: number;
  pnl: number;
  lotSize: string;
  duration: string;
}

const TradeRow = ({ trade, isActive }: { trade: Trade; isActive: boolean }) => {
  const pnlPositive = trade.pnl >= 0;
  
  return (
    <tr className="border-b border-border/50 transition-colors hover:bg-secondary/50">
      <td className="px-4 py-3 font-mono text-xs text-muted-foreground">{trade.id}</td>
      <td className="px-4 py-3 font-semibold text-foreground">{trade.pair}</td>
      <td className="px-4 py-3">
        <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${
          trade.type === "BUY" ? "bg-trading-green\/10 text-trading-green" : "bg-trading-red\/10 text-trading-red"
        }`}>
          {trade.type}
        </span>
      </td>
      <td className="px-4 py-3 font-mono text-muted-foreground">{trade.entryPrice}</td>
      <td className="px-4 py-3 font-mono text-muted-foreground">{trade.sl}</td>
      <td className="px-4 py-3 font-mono text-muted-foreground">{trade.tp}</td>
      <td className="px-4 py-3 font-mono text-foreground">{trade.rr.toFixed(1)}R</td>
      <td className={`px-4 py-3 font-mono font-semibold ${pnlPositive ? "text-trading-green" : "text-trading-red"}`}>
        {pnlPositive ? "+" : ""}${Math.abs(trade.pnl).toFixed(2)}
      </td>
      <td className="px-4 py-3 font-mono text-xs text-muted-foreground">{trade.lotSize}</td>
      <td className="px-4 py-3 text-xs text-muted-foreground flex items-center gap-1">
        <Clock className="h-3 w-3" /> {trade.duration}
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center gap-1">
          <Zap className={`h-3 w-3 ${trade.confidence >= 70 ? "text-trading-green" : "text-trading-yellow"}`} />
          <span className="font-mono text-xs text-muted-foreground">{trade.confidence}</span>
        </div>
      </td>
      <td className="px-4 py-3 text-xs text-muted-foreground">{trade.strategy}</td>
    </tr>
  );
};

const TradeTable = ({ trades, isActive }: { trades: Trade[]; isActive: boolean }) => (
  <div className="overflow-x-auto">
    <table className="w-full text-sm">
      <thead>
        <tr className="border-b border-border text-left">
          {["ID", "Pair", "Type", "Entry", "SL", "TP", "RR", "P&L", "Lots", "Duration", "Score", "Strategy"].map((h) => (
            <th key={h} className="px-4 py-2.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {trades.map((trade) => (
          <TradeRow key={trade.id} trade={trade} isActive={isActive} />
        ))}
      </tbody>
    </table>
    {trades.length === 0 && (
      <div className="py-8 text-center text-sm text-muted-foreground">No trades to display</div>
    )}
  </div>
);

const TradeActivity = () => {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: 0.4 }}
      className="rounded-lg border border-border bg-card glow-card"
    >
      <Tabs defaultValue="active" className="w-full">
        <div className="flex items-center justify-between border-b border-border px-4 py-2">
          <h2 className="text-sm font-semibold text-foreground">Trade Activity</h2>
          <TabsList className="bg-secondary h-8">
            <TabsTrigger value="active" className="text-xs h-6 data-[state=active]:bg-primary data-[state=active]:text-primary-foreground">
              Active ({activeTrades.length})
            </TabsTrigger>
            <TabsTrigger value="closed" className="text-xs h-6 data-[state=active]:bg-primary data-[state=active]:text-primary-foreground">
              Recent Closed
            </TabsTrigger>
          </TabsList>
        </div>
        <TabsContent value="active" className="mt-0">
          <TradeTable trades={activeTrades} isActive={true} />
        </TabsContent>
        <TabsContent value="closed" className="mt-0">
          <TradeTable trades={recentClosedTrades} isActive={false} />
        </TabsContent>
      </Tabs>
    </motion.div>
  );
};

export default TradeActivity;
