import React, { useState, useEffect } from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { ScrollArea } from '@/components/ui/scroll-area';
import { AlertCircle, Zap, TrendingUp, TrendingDown, Clock, Trash2, Download } from 'lucide-react';

interface TradeLog {
  id: string;
  timestamp: string;
  symbol: string;
  side: 'BUY' | 'SELL';
  entryPrice: number;
  exitPrice?: number;
  spreadAtEntry: number;
  latency: number; // ms
  status: 'executed' | 'rejected' | 'partial';
  reason?: string;
  pnl?: number;
}

interface ErrorLog {
  id: string;
  timestamp: string;
  level: 'WARNING' | 'ERROR' | 'CRITICAL';
  component: string;
  message: string;
  details?: string;
}

interface LatencyStats {
  avg: number;
  min: number;
  max: number;
  p95: number;
  p99: number;
}

export function LogsPanel() {
  const [tradeLogs, setTradeLogs] = useState<TradeLog[]>([]);
  const [errorLogs, setErrorLogs] = useState<ErrorLog[]>([]);
  const [latencyStats, setLatencyStats] = useState<LatencyStats>({
    avg: 0,
    min: 0,
    max: 0,
    p95: 0,
    p99: 0,
  });
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<'all' | 'executed' | 'rejected'>('all');

  // Load logs from backend
  useEffect(() => {
    const loadLogs = async () => {
      try {
        const [tradesRes, errorsRes, statsRes] = await Promise.all([
          fetch('/api/logs/trades?limit=100'),
          fetch('/api/logs/errors?limit=50'),
          fetch('/api/logs/latency-stats'),
        ]);

        if (tradesRes.ok) {
          const trades = await tradesRes.json();
          setTradeLogs(trades.reverse()); // Most recent first
        }

        if (errorsRes.ok) {
          const errors = await errorsRes.json();
          setErrorLogs(errors.reverse());
        }

        if (statsRes.ok) {
          const stats = await statsRes.json();
          setLatencyStats(stats);
        }
      } catch (error) {
        console.error('Failed to load logs:', error);
      } finally {
        setLoading(false);
      }
    };

    loadLogs();

    // Poll for new logs every 5 seconds
    const interval = setInterval(loadLogs, 5000);
    return () => clearInterval(interval);
  }, []);

  const handleClearLogs = async () => {
    if (confirm('Clear all logs? This cannot be undone.')) {
      try {
        await fetch('/api/logs/clear', { method: 'POST' });
        setTradeLogs([]);
        setErrorLogs([]);
      } catch (error) {
        console.error('Failed to clear logs:', error);
      }
    }
  };

  const handleDownloadLogs = async () => {
    try {
      const response = await fetch('/api/logs/export');
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `trading-logs-${new Date().toISOString()}.csv`;
      a.click();
    } catch (error) {
      console.error('Failed to download logs:', error);
    }
  };

  const filteredTrades = filter === 'all' 
    ? tradeLogs 
    : tradeLogs.filter(t => t.status === filter);

  const executedCount = tradeLogs.filter(t => t.status === 'executed').length;
  const rejectedCount = tradeLogs.filter(t => t.status === 'rejected').length;
  const executionRate = tradeLogs.length > 0 ? ((executedCount / tradeLogs.length) * 100).toFixed(1) : 0;

  const avgSpread = tradeLogs.length > 0
    ? (tradeLogs.reduce((sum, t) => sum + t.spreadAtEntry, 0) / tradeLogs.length).toFixed(2)
    : 0;

  const criticalErrors = errorLogs.filter(e => e.level === 'CRITICAL').length;

  return (
    <div className="w-full space-y-4">
      {/* Key Metrics */}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <MetricCard 
          title="Execution Rate" 
          value={`${executionRate}%`} 
          icon={Zap} 
          color="blue"
        />
        <MetricCard 
          title="Executed" 
          value={executedCount.toString()} 
          icon={TrendingUp} 
          color="green"
        />
        <MetricCard 
          title="Rejected" 
          value={rejectedCount.toString()} 
          icon={TrendingDown} 
          color="red"
        />
        <MetricCard 
          title="Avg Spread" 
          value={`${avgSpread} pips`} 
          icon={TrendingUp} 
          color="yellow"
        />
        <MetricCard 
          title="Avg Latency" 
          value={`${latencyStats.avg.toFixed(0)} ms`} 
          icon={Clock} 
          color="cyan"
        />
      </div>

      {/* Latency Stats Card */}
      <Card className="p-4 bg-slate-900 border-slate-700">
        <h3 className="font-semibold text-white mb-3">Latency Statistics</h3>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
          <LatencyStat label="Min" value={`${latencyStats.min.toFixed(0)} ms`} />
          <LatencyStat label="P95" value={`${latencyStats.p95.toFixed(0)} ms`} />
          <LatencyStat label="Avg" value={`${latencyStats.avg.toFixed(0)} ms`} />
          <LatencyStat label="P99" value={`${latencyStats.p99.toFixed(0)} ms`} />
          <LatencyStat label="Max" value={`${latencyStats.max.toFixed(0)} ms`} />
        </div>
      </Card>

      {/* Logs Tabs */}
      <Tabs defaultValue="trades" className="w-full">
        <div className="flex items-center justify-between mb-4">
          <TabsList className="bg-slate-800">
            <TabsTrigger value="trades">📊 Execution Logs ({tradeLogs.length})</TabsTrigger>
            <TabsTrigger value="errors">
              ⚠️ Errors 
              {criticalErrors > 0 && <Badge className="ml-2 bg-red-600">{criticalErrors}</Badge>}
            </TabsTrigger>
          </TabsList>
          <div className="flex gap-2">
            <Button size="sm" variant="outline" onClick={handleDownloadLogs} className="text-xs">
              <Download className="w-3 h-3 mr-1" />
              Export
            </Button>
            <Button size="sm" variant="outline" onClick={handleClearLogs} className="text-xs text-red-400">
              <Trash2 className="w-3 h-3 mr-1" />
              Clear
            </Button>
          </div>
        </div>

        {/* Execution Logs Tab */}
        <TabsContent value="trades" className="space-y-2">
          {tradeLogs.length === 0 ? (
            <Card className="p-8 bg-slate-900 border-slate-700 text-center">
              <p className="text-slate-400">No execution logs yet</p>
            </Card>
          ) : (
            <>
              {/* Filter Buttons */}
              <div className="flex gap-2 mb-4">
                {(['all', 'executed', 'rejected'] as const).map(status => (
                  <Button
                    key={status}
                    size="sm"
                    variant={filter === status ? 'default' : 'outline'}
                    onClick={() => setFilter(status)}
                    className="text-xs"
                  >
                    {status === 'all' && '📋 All'}
                    {status === 'executed' && '✅ Executed'}
                    {status === 'rejected' && '❌ Rejected'}
                  </Button>
                ))}
              </div>

              {/* Logs List */}
              <ScrollArea className="h-[500px] w-full rounded-lg border border-slate-700 bg-slate-900">
                <div className="p-4 space-y-2">
                  {filteredTrades.map((log) => (
                    <div
                      key={log.id}
                      className="p-3 rounded border border-slate-700 bg-slate-800 hover:bg-slate-750 transition"
                    >
                      <div className="flex items-center justify-between mb-2">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-sm font-semibold text-white">
                            {log.symbol}
                          </span>
                          <Badge className={log.side === 'BUY' ? 'bg-green-600' : 'bg-red-600'}>
                            {log.side}
                          </Badge>
                          <Badge className={
                            log.status === 'executed' 
                              ? 'bg-blue-600'
                              : log.status === 'rejected'
                              ? 'bg-red-600'
                              : 'bg-yellow-600'
                          }>
                            {log.status}
                          </Badge>
                        </div>
                        <span className="text-xs text-slate-500">{log.timestamp}</span>
                      </div>

                      <div className="grid grid-cols-2 gap-2 text-xs mb-2">
                        <div>
                          <span className="text-slate-400">Entry:</span> <span className="text-white font-mono">{log.entryPrice.toFixed(5)}</span>
                        </div>
                        <div>
                          <span className="text-slate-400">Spread:</span> <span className="text-yellow-400 font-mono">{log.spreadAtEntry.toFixed(1)} pips</span>
                        </div>
                        <div>
                          <span className="text-slate-400">Latency:</span> <span className="text-cyan-400 font-mono">{log.latency} ms</span>
                        </div>
                        {log.pnl !== undefined && (
                          <div>
                            <span className="text-slate-400">P&L:</span> 
                            <span className={log.pnl >= 0 ? 'text-green-400' : 'text-red-400'} style={{ fontFamily: 'monospace' }}>
                              {log.pnl >= 0 ? '+' : ''}{log.pnl.toFixed(2)}
                            </span>
                          </div>
                        )}
                      </div>

                      {log.reason && (
                        <p className="text-xs text-slate-400 italic">Reason: {log.reason}</p>
                      )}
                    </div>
                  ))}
                </div>
              </ScrollArea>
            </>
          )}
        </TabsContent>

        {/* Error Logs Tab */}
        <TabsContent value="errors" className="space-y-2">
          {errorLogs.length === 0 ? (
            <Card className="p-8 bg-slate-900 border-slate-700 text-center">
              <p className="text-green-400">✅ No errors detected</p>
            </Card>
          ) : (
            <ScrollArea className="h-[500px] w-full rounded-lg border border-slate-700 bg-slate-900">
              <div className="p-4 space-y-2">
                {errorLogs.map((log) => (
                  <div
                    key={log.id}
                    className={`p-3 rounded border transition ${
                      log.level === 'CRITICAL'
                        ? 'bg-red-950 border-red-700'
                        : log.level === 'ERROR'
                        ? 'bg-red-900 border-red-700'
                        : 'bg-yellow-900 border-yellow-700'
                    }`}
                  >
                    <div className="flex items-center gap-2 mb-2">
                      <AlertCircle className="w-4 h-4" />
                      <Badge className={
                        log.level === 'CRITICAL'
                          ? 'bg-red-600'
                          : log.level === 'ERROR'
                          ? 'bg-red-600'
                          : 'bg-yellow-600'
                      }>
                        {log.level}
                      </Badge>
                      <span className="text-sm font-semibold text-white">{log.component}</span>
                      <span className="text-xs text-slate-400 ml-auto">{log.timestamp}</span>
                    </div>

                    <p className="text-sm text-white mb-1">{log.message}</p>

                    {log.details && (
                      <details className="mt-2">
                        <summary className="text-xs text-slate-400 cursor-pointer hover:text-slate-300">
                          Show details
                        </summary>
                        <pre className="mt-2 text-xs bg-black bg-opacity-30 p-2 rounded overflow-x-auto text-slate-300">
                          {log.details}
                        </pre>
                      </details>
                    )}
                  </div>
                ))}
              </div>
            </ScrollArea>
          )}
        </TabsContent>
      </Tabs>

      {/* Live Status Indicator */}
      <div className="flex items-center gap-2 text-xs text-slate-400">
        <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse" />
        Logs updated every 5 seconds
      </div>
    </div>
  );
}

// Helper Components
function MetricCard({ title, value, icon: Icon, color }: any) {
  const colorClasses = {
    blue: 'text-blue-400 bg-blue-950',
    green: 'text-green-400 bg-green-950',
    red: 'text-red-400 bg-red-950',
    yellow: 'text-yellow-400 bg-yellow-950',
    cyan: 'text-cyan-400 bg-cyan-950',
  };

  return (
    <Card className={`p-3 border-slate-700 ${colorClasses[color]}`}>
      <div className="flex items-center gap-2">
        <Icon className="w-4 h-4" />
        <div>
          <p className="text-xs text-slate-400">{title}</p>
          <p className="text-sm font-bold">{value}</p>
        </div>
      </div>
    </Card>
  );
}

function LatencyStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="text-center">
      <p className="text-xs text-slate-400 mb-1">{label}</p>
      <p className="text-sm font-bold text-cyan-400">{value}</p>
    </div>
  );
}
