import React, { useState, useEffect } from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Sparkles, TrendingUp, TrendingDown, Clock, Download, X } from 'lucide-react';

interface BotSignal {
  pair: string;
  direction: 'BUY' | 'SELL';
  confidence: number;
  h1_bias: string;
  m5_setup: string;
  components: {
    h1_trend_score: number;
    h1_trend_max: number;
    m5_breakout_score: number;
    m5_breakout_max: number;
    rsi_score: number;
    rsi_max: number;
    volatility_score: number;
    volatility_max: number;
    rsi_status: string;
  };
  timestamp?: string;
}

interface BotTrade {
  ticket: number;
  pair: string;
  direction: 'BUY' | 'SELL';
  volume: number;
  entry_price: number;
  current_price: number;
  sl: number;
  tp: number;
  pnl: number;
  pnl_percent: number;
}

interface SessionInfo {
  is_trading: boolean;
  current_session: string;
  current_time_utc: string;
  time_remaining_in_session?: string;
  next_session_start: string;
  time_until_next_session: string;
  london_hours: string;
  ny_hours: string;
}

export function LogsPanel() {
  const [signals, setSignals] = useState<BotSignal[]>([]);
  const [trades, setTrades] = useState<BotTrade[]>([]);
  const [closedTrades, setClosedTrades] = useState<BotTrade[]>([]);
  const [sessionInfo, setSessionInfo] = useState<SessionInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [minConfidence, setMinConfidence] = useState(60);

  // Load bot data
  useEffect(() => {
    const loadBotData = async () => {
      try {
        const [signalsRes, tradesRes, closedRes, sessionRes] = await Promise.all([
          fetch('http://localhost:8000/api/bot/signals?limit=10'),
          fetch('http://localhost:8000/api/bot/trades'),
          fetch('http://localhost:8000/api/bot/trades/closed?limit=10'),
          fetch('http://localhost:8000/api/bot/session-info'),
        ]);

        // Load signals - no mock fallback
        if (signalsRes.ok) {
          const data = await signalsRes.json();
          const signalsList = Array.isArray(data) ? data : [];
          // Filter by confidence threshold
          const filtered = signalsList.filter(s => s.confidence >= minConfidence);
          setSignals(filtered);
        } else {
          setSignals([]);
        }

        // Load trades
        if (tradesRes.ok) {
          const data = await tradesRes.json();
          setTrades(data.trades || []);
        }

        // Load closed trades
        if (closedRes.ok) {
          const data = await closedRes.json();
          setClosedTrades(data.trades || []);
        }

        // Load session info
        if (sessionRes.ok) {
          const data = await sessionRes.json();
          setSessionInfo(data);
        }
      } catch (error) {
        console.error('Failed to load bot data:', error);
        setSignals([]);
      } finally {
        setLoading(false);
      }
    };

    loadBotData();

    // Poll every 5 seconds
    const interval = setInterval(loadBotData, 5000);
    return () => clearInterval(interval);
  }, [minConfidence]);

  const handleDownloadLogs = async () => {
    try {
      const response = await fetch('http://localhost:8000/api/logs/export');
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `bot-logs-${new Date().toISOString()}.csv`;
      a.click();
    } catch (error) {
      console.error('Failed to download logs:', error);
    }
  };

  const handleCloseTrade = async (ticket: number) => {
    try {
      console.log(`[LogsPanel] Closing trade ${ticket}`);
      const response = await fetch(`http://localhost:8000/api/bot/trades/${ticket}/close`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      
      const data = await response.json();
      console.log(`[LogsPanel] Close response:`, data);
      
      if (response.ok) {
        console.log(`[LogsPanel] Trade ${ticket} closed successfully`);
        // Reload trades
        setTrades(trades.filter(t => t.ticket !== ticket));
      } else {
        console.error(`[LogsPanel] Failed to close trade: ${data.detail}`);
        alert(`Failed to close trade: ${data.detail}`);
      }
    } catch (error) {
      console.error(`[LogsPanel] Exception closing trade ${ticket}:`, error);
      alert(`Error closing trade: ${String(error)}`);
    }
  };

  if (loading) {
    return <div className="text-center text-muted-foreground">Loading...</div>;
  }

  const totalSignals = signals.length;
  const totalTrades = trades.length;
  const avgConfidence = signals.length > 0
    ? (signals.reduce((sum, s) => sum + s.confidence, 0) / signals.length).toFixed(0)
    : 0;
  const totalPnL = trades.reduce((sum, t) => sum + t.pnl, 0);
  const winningTrades = trades.filter(t => t.pnl > 0).length;
  const winRate = trades.length > 0 ? ((winningTrades / trades.length) * 100).toFixed(1) : 0;

  return (
    <div className="w-full space-y-4">
      {/* Session Info Card */}
      {sessionInfo && (
        <Card className="p-4 bg-card border-border">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <p className="text-xs text-muted-foreground">Current Session</p>
              <p className="text-lg font-bold text-foreground">
                {sessionInfo.is_trading ? (
                  <span className="text-trading-green">{sessionInfo.current_session}</span>
                ) : (
                  <span className="text-muted-foreground">CLOSED</span>
                )}
              </p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Current Time (UTC)</p>
              <p className="text-sm font-mono text-foreground">{new Date(sessionInfo.current_time_utc).toLocaleTimeString()}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Next Session</p>
              <p className="text-sm font-mono text-accent">{sessionInfo.time_until_next_session}</p>
            </div>
          </div>
        </Card>
      )}

      {/* Key Metrics */}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <MetricCard
          title="Signals"
          value={totalSignals.toString()}
          icon={Sparkles}
          color="cyan"
        />
        <MetricCard
          title="Avg Confidence"
          value={`${avgConfidence}%`}
          icon={TrendingUp}
          color="yellow"
        />
        <MetricCard
          title="Active Trades"
          value={totalTrades.toString()}
          icon={TrendingUp}
          color="green"
        />
        <MetricCard
          title="Win Rate"
          value={`${winRate}%`}
          icon={TrendingUp}
          color="trading-green"
        />
        <MetricCard
          title="Total P&L"
          value={`${totalPnL >= 0 ? '+' : ''}${totalPnL.toFixed(2)}`}
          icon={Clock}
          color={totalPnL >= 0 ? 'green' : 'red'}
        />
      </div>

      {/* Logs Tabs */}
      <Tabs defaultValue="signals" className="w-full">
        <div className="flex items-center justify-between mb-4">
          <TabsList className="bg-muted">
            <TabsTrigger value="signals">✨ Signals ({signals.length})</TabsTrigger>
            <TabsTrigger value="trades">📈 Trades ({trades.length})</TabsTrigger>
            <TabsTrigger value="closed">✅ Closed ({closedTrades.length})</TabsTrigger>
          </TabsList>
          <div className="flex gap-4 items-center">
            <div className="flex items-center gap-3">
              <label className="text-xs text-muted-foreground">Min Confidence:</label>
              <input
                type="range"
                min="0"
                max="100"
                value={minConfidence}
                onChange={(e) => setMinConfidence(Number(e.target.value))}
                className="w-24"
              />
              <span className="font-mono text-xs font-semibold w-8">{minConfidence}</span>
            </div>
            <Button size="sm" variant="outline" onClick={handleDownloadLogs} className="text-xs">
              <Download className="w-3 h-3 mr-1" />
              Export
            </Button>
          </div>
        </div>

        {/* Signals Tab */}
        <TabsContent value="signals" className="space-y-2">
          {signals.length === 0 ? (
            <Card className="p-8 bg-card border-border text-center">
              <p className="text-muted-foreground">No signals above {minConfidence} confidence threshold</p>
            </Card>
          ) : (
            <ScrollArea className="h-[500px] w-full rounded-lg border border-border bg-card">
              <div className="p-4 space-y-3">
                {signals.map((signal, idx) => (
                  <div
                    key={idx}
                    className="p-3 rounded border border-border bg-muted hover:bg-muted/80 transition"
                  >
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-sm font-semibold text-foreground">
                          {signal.pair}
                        </span>
                        <Badge className={signal.direction === 'BUY' ? 'bg-trading-green' : 'bg-trading-red'}>
                          {signal.direction}
                        </Badge>
                        <Badge className="bg-accent">
                          {signal.confidence}%
                        </Badge>
                      </div>
                      <span className="text-xs text-muted-foreground">{signal.h1_bias}</span>
                    </div>

                    <div className="grid grid-cols-2 gap-2 text-xs mb-2">
                      <div>
                        <span className="text-muted-foreground">Setup:</span> <span className="text-foreground font-mono">{signal.m5_setup}</span>
                      </div>
                      <div>
                        <span className="text-muted-foreground">RSI:</span> <span className="text-blue-400 font-mono">{signal.components.rsi_status}</span>
                      </div>
                    </div>

                    <div className="bg-secondary/50 rounded p-2 text-xs space-y-1">
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">H1 Trend:</span>
                        <span className="font-mono text-foreground">{signal.components.h1_trend_score || 0}/{signal.components.h1_trend_max || 40}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">M5 Breakout:</span>
                        <span className="font-mono text-foreground">{signal.components.m5_breakout_score || 0}/{signal.components.m5_breakout_max || 30}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">RSI:</span>
                        <span className="font-mono text-foreground">{signal.components.rsi_score || 0}/{signal.components.rsi_max || 20}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">Volatility:</span>
                        <span className="font-mono text-foreground">{signal.components.volatility_score || 0}/{signal.components.volatility_max || 10}</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </ScrollArea>
          )}
        </TabsContent>

        {/* Trades Tab */}
        <TabsContent value="trades" className="space-y-2">
          {trades.length === 0 ? (
            <Card className="p-8 bg-card border-border text-center">
              <p className="text-muted-foreground">No active trades</p>
            </Card>
          ) : (
            <ScrollArea className="h-[500px] w-full rounded-lg border border-border bg-card">
              <div className="p-4 space-y-2">
                {trades.map((trade) => (
                  <div
                    key={trade.ticket}
                    className="p-3 rounded border border-border bg-muted hover:bg-muted/80 transition"
                  >
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-sm font-semibold text-foreground">
                          #{trade.ticket} {trade.pair}
                        </span>
                        <Badge className={trade.direction === 'BUY' ? 'bg-trading-green' : 'bg-trading-red'}>
                          {trade.direction}
                        </Badge>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className={`font-bold ${trade.pnl >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                          {trade.pnl >= 0 ? '+' : ''}{trade.pnl.toFixed(2)} ({trade.pnl_percent >= 0 ? '+' : ''}{trade.pnl_percent.toFixed(2)}%)
                        </span>
                        <Button 
                          size="sm" 
                          className={`h-7 px-3 text-xs font-bold ${trade.direction === 'BUY' ? 'bg-red-500 hover:bg-red-600 text-white' : 'bg-green-500 hover:bg-green-600 text-white'}`}
                          onClick={() => handleCloseTrade(trade.ticket)}
                          title={`Click to ${trade.direction === 'BUY' ? 'SELL' : 'BUY'} and close trade`}
                        >
                          {trade.direction === 'BUY' ? '🔴 SELL' : '🟢 BUY'}
                        </Button>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-2 text-xs">
                      <div>
                        <span className="text-muted-foreground">Entry:</span> <span className="text-foreground font-mono">{trade.entry_price.toFixed(5)}</span>
                      </div>
                      <div>
                        <span className="text-muted-foreground">Current:</span> <span className="text-foreground font-mono">{trade.current_price.toFixed(5)}</span>
                      </div>
                      <div>
                        <span className="text-muted-foreground">SL:</span> <span className="text-trading-red font-mono">{trade.sl.toFixed(5)}</span>
                      </div>
                      <div>
                        <span className="text-muted-foreground">TP:</span> <span className="text-trading-green font-mono">{trade.tp.toFixed(5)}</span>
                      </div>
                      <div className="col-span-2">
                        <span className="text-muted-foreground">Size:</span> <span className="text-foreground font-mono">{trade.volume}L</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </ScrollArea>
          )}
        </TabsContent>

        {/* Closed Trades Tab */}
        <TabsContent value="closed" className="space-y-2">
          {closedTrades.length === 0 ? (
            <Card className="p-8 bg-card border-border text-center">
              <p className="text-muted-foreground">No closed trades</p>
            </Card>
          ) : (
            <ScrollArea className="h-[500px] w-full rounded-lg border border-border bg-card">
              <div className="p-4 space-y-2">
                {closedTrades.map((trade) => (
                  <div
                    key={trade.ticket}
                    className="p-3 rounded border border-border bg-muted/50 hover:bg-muted/80 transition opacity-75"
                  >
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-sm font-semibold text-foreground">
                          #{trade.ticket} {trade.pair}
                        </span>
                        <Badge className={trade.direction === 'BUY' ? 'bg-trading-green' : 'bg-trading-red'}>
                          {trade.direction}
                        </Badge>
                        <Badge variant="outline" className="text-xs">
                          {trade.status || 'CLOSED'}
                        </Badge>
                      </div>
                      <span className={`font-bold ${trade.pnl >= 0 ? 'text-trading-green' : 'text-trading-red'}`}>
                        {trade.pnl >= 0 ? '+' : ''}{trade.pnl.toFixed(2)} ({trade.pnl_percent >= 0 ? '+' : ''}{trade.pnl_percent.toFixed(2)}%)
                      </span>
                    </div>

                    <div className="grid grid-cols-2 gap-2 text-xs">
                      <div>
                        <span className="text-muted-foreground">Entry:</span> <span className="text-foreground font-mono">{trade.entry_price.toFixed(5)}</span>
                      </div>
                      <div>
                        <span className="text-muted-foreground">Exit:</span> <span className="text-foreground font-mono">{trade.current_price?.toFixed(5) || trade.exit_price?.toFixed(5) || 'N/A'}</span>
                      </div>
                      <div>
                        <span className="text-muted-foreground">SL:</span> <span className="text-trading-red font-mono">{trade.sl.toFixed(5)}</span>
                      </div>
                      <div>
                        <span className="text-muted-foreground">TP:</span> <span className="text-trading-green font-mono">{trade.tp.toFixed(5)}</span>
                      </div>
                      <div className="col-span-2">
                        <span className="text-muted-foreground">Size:</span> <span className="text-foreground font-mono">{trade.volume}L</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </ScrollArea>
          )}
        </TabsContent>
      </Tabs>

      {/* Live Status Indicator */}
      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        <div className="w-2 h-2 bg-trading-green rounded-full animate-pulse" />
        Bot data updated every 5 seconds
      </div>
    </div>
  );
}

// Helper Components
function MetricCard({ title, value, icon: Icon, color }: any) {
  const colorClasses: Record<string, string> = {
    blue: 'text-primary bg-primary/10',
    green: 'text-trading-green bg-trading-green/10',
    'trading-green': 'text-trading-green bg-trading-green/10',
    red: 'text-trading-red bg-trading-red/10',
    yellow: 'text-trading-yellow bg-trading-yellow/10',
    cyan: 'text-accent bg-accent/10',
  };

  return (
    <Card className={`p-3 border-border ${colorClasses[color]}`}>
      <div className="flex items-center gap-2">
        <Icon className="w-4 h-4" />
        <div>
          <p className="text-xs text-muted-foreground">{title}</p>
          <p className="text-sm font-bold text-foreground">{value}</p>
        </div>
      </div>
    </Card>
  );
}
