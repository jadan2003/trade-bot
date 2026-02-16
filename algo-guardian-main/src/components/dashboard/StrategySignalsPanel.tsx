import { motion } from "framer-motion";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { TrendingUp, TrendingDown, AlertCircle, Check, ArrowUp, ArrowDown, Zap } from "lucide-react";
import { useState, useEffect } from "react";

const API_BASE = "http://localhost:8000";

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

const ScoreBar = ({ score, max, label }: { score: number; max: number; label: string }) => (
  <div className="space-y-1">
    <div className="flex justify-between text-xs">
      <span className="text-muted-foreground">{label}</span>
      <span className="font-mono font-semibold text-foreground">{score.toFixed(1)}/{max}</span>
    </div>
    <div className="w-full bg-secondary rounded-full h-2 overflow-hidden">
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${(score / max) * 100}%` }}
        transition={{ duration: 0.8 }}
        className="h-full bg-gradient-to-r from-trading-green to-blue-500"
      />
    </div>
  </div>
);

const SignalCard = ({ signal }: { signal: BotSignal }) => {
  const isLong = signal.direction === "BUY";
  
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className={`rounded-lg border-2 ${isLong ? 'border-trading-green/70 bg-trading-green/5' : 'border-trading-red/70 bg-trading-red/5'} p-4 space-y-3 glow-card`}
    >
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <div className="flex items-center gap-2 mb-1">
            <span className="font-bold text-lg text-foreground">{signal.pair}</span>
            <span className={`text-xs font-semibold px-2 py-1 rounded ${isLong ? "bg-trading-green/20 text-trading-green" : "bg-trading-red/20 text-trading-red"}`}>
              {isLong ? "BUY" : "SELL"}
            </span>
          </div>
          <p className="text-xs text-muted-foreground">Bot Signal</p>
        </div>
        
        {/* Confidence Score */}
        <div className="text-right">
          <p className="text-2xl font-bold text-foreground">{signal.confidence.toFixed(0)}</p>
          <p className="text-xs text-muted-foreground">/ 100</p>
        </div>
      </div>

      {/* Recommendation */}
      <div className={`px-3 py-2 rounded font-semibold text-center text-sm ${
        signal.confidence > 70 ? "text-trading-green" : "text-muted-foreground"
      }`}>
        {signal.confidence > 70 ? "STRONG " : ""}{isLong ? "BUY" : "SELL"}
      </div>

      {/* Multi-Timeframe Status */}
      <div className="grid grid-cols-2 gap-2">
        <div className="bg-secondary/50 rounded p-2">
          <div className="text-xs text-muted-foreground mb-1">H1 Trend</div>
          <div className="flex items-center gap-1 font-semibold">
            {signal.h1_bias === "UP" ? (
              <>
                <ArrowUp className="h-4 w-4 text-trading-green" />
                <span className="text-trading-green">UPTREND</span>
              </>
            ) : signal.h1_bias === "DOWN" ? (
              <>
                <ArrowDown className="h-4 w-4 text-trading-red" />
                <span className="text-trading-red">DOWNTREND</span>
              </>
            ) : (
              <span className="text-muted-foreground">NEUTRAL</span>
            )}
          </div>
        </div>
        
        <div className="bg-secondary/50 rounded p-2">
          <div className="text-xs text-muted-foreground mb-1">M5 Signal</div>
          <div className="flex items-center gap-1 font-semibold">
            {signal.m5_setup === "BREAKOUT" ? (
              <>
                <Zap className="h-4 w-4 text-trading-green" />
                <span className="text-trading-green">BREAKOUT</span>
              </>
            ) : signal.m5_setup === "REJECTION" ? (
              <>
                <Zap className="h-4 w-4 text-trading-red" />
                <span className="text-trading-red">REJECTION</span>
              </>
            ) : (
              <span className="text-muted-foreground">WAIT</span>
            )}
          </div>
        </div>
      </div>

      {/* Market Regime */}
      <div className="bg-secondary/50 rounded p-2">
        <div className="text-xs text-muted-foreground mb-1">Market Status</div>
        <p className="font-semibold capitalize text-foreground">{signal.components.rsi_status || "NEUTRAL"}</p>
      </div>

      {/* Component Scores - Confluence Breakdown */}
      <div className="space-y-2 pt-2 border-t border-border">
        <p className="text-xs font-semibold text-muted-foreground">CONFLUENCE BREAKDOWN</p>
        <ScoreBar score={signal.components.h1_trend_score} max={signal.components.h1_trend_max} label="H1 Trend" />
        <ScoreBar score={signal.components.m5_breakout_score} max={signal.components.m5_breakout_max} label="M5 Breakout" />
        <ScoreBar score={signal.components.rsi_score} max={signal.components.rsi_max} label="RSI" />
        <ScoreBar score={signal.components.volatility_score} max={signal.components.volatility_max} label="Volatility" />
      </div>

      {/* Status Indicator */}
      <div className="flex items-center gap-2 pt-2">
        <Check className="h-4 w-4 text-trading-green" />
        <span className="text-xs text-muted-foreground">Signal generated at {new Date(signal.timestamp || '').toLocaleTimeString()}</span>
      </div>
    </motion.div>
  );
};

const StrategySignalsPanel = () => {
  const [signals, setSignals] = useState<BotSignal[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [minConfluence, setMinConfluence] = useState(60);

  useEffect(() => {
    const fetchSignals = async () => {
      try {
        const response = await fetch(`${API_BASE}/api/bot/signals?limit=10`);
        if (!response.ok) {
          setSignals([]);
          setError(null);
          return;
        }
        const data = await response.json();
        const signalsList = Array.isArray(data) ? data : [];
        // Filter by confidence threshold
        const filtered = signalsList.filter(s => s.confidence >= minConfluence);
        setSignals(filtered);
        setError(null);
      } catch (err) {
        console.error("Signals fetch error:", err);
        setError(err instanceof Error ? err.message : "Unknown error");
      } finally {
        setLoading(false);
      }
    };

    fetchSignals();
    const interval = setInterval(fetchSignals, 5000); // Refresh every 5s
    return () => clearInterval(interval);
  }, [minConfluence]);

  if (loading) {
    return (
      <div className="space-y-4">
        {[...Array(3)].map((_, i) => (
          <div key={i} className="h-64 rounded-lg bg-secondary animate-pulse" />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header with Filters */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-foreground">Strategy Signals</h2>
          <p className="text-sm text-muted-foreground">Multi-Timeframe Confluence Analysis</p>
        </div>
        
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <label className="text-sm text-muted-foreground">Min Confluence:</label>
            <input
              type="range"
              min="30"
              max="100"
              step="5"
              value={minConfluence}
              onChange={(e) => setMinConfluence(Number(e.target.value))}
              className="w-24"
            />
            <span className="font-mono font-semibold text-foreground w-8">{minConfluence}</span>
          </div>
        </div>
      </div>

      {/* Info Box */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="bg-secondary/50 border border-border rounded-lg p-4"
      >
        <div className="grid grid-cols-1 md:grid-cols-5 gap-4 text-sm">
          <div>
            <p className="text-muted-foreground text-xs">H1 Confirmation</p>
            <p className="font-semibold text-foreground">+ M5 Entry</p>
          </div>
          <div>
            <p className="text-muted-foreground text-xs">RSI Status</p>
            <p className="font-semibold text-foreground">Momentum Check</p>
          </div>
          <div>
            <p className="text-muted-foreground text-xs">Confluence</p>
            <p className="font-semibold text-foreground">0-100 Score</p>
          </div>
          <div>
            <p className="text-muted-foreground text-xs">4 Factors</p>
            <p className="font-semibold text-foreground">Analyzed</p>
          </div>
          <div>
            <p className="text-muted-foreground text-xs">Active Signals</p>
            <p className="font-semibold text-trading-green">{signals.length}</p>
          </div>
        </div>
      </motion.div>

      {/* Signals */}
      {signals.length > 0 ? (
        <div className="grid gap-4 grid-cols-1 lg:grid-cols-2">
          {signals.map((signal, idx) => (
            <SignalCard key={`${signal.symbol}-${idx}`} signal={signal} />
          ))}
        </div>
      ) : error ? (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="bg-secondary/50 border border-border rounded-lg p-8 text-center"
        >
          <AlertCircle className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
          <p className="text-muted-foreground">{error}</p>
        </motion.div>
      ) : (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="bg-secondary/50 border border-border rounded-lg p-8 text-center"
        >
          <AlertCircle className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
          <p className="text-muted-foreground">No signals above {minConfluence} confluence threshold</p>
          <p className="text-xs text-muted-foreground mt-2">Waiting for setups with higher confluence scores...</p>
        </motion.div>
      )}

      {/* Strategy Guide */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.2 }}
        className="rounded-lg border border-border bg-card p-4 glow-card"
      >
        <h3 className="text-sm font-semibold text-foreground mb-3">Confluence Scoring Guide</h3>
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs">
          <div className="bg-trading-green/10 border border-trading-green/30 rounded p-2">
            <p className="font-semibold text-trading-green">85-100</p>
            <p className="text-muted-foreground">STRONG<br/>BUY/SELL</p>
          </div>
          <div className="bg-trading-green/5 border border-trading-green/20 rounded p-2">
            <p className="font-semibold text-trading-green">70-84</p>
            <p className="text-muted-foreground">BUY/SELL<br/>Recommended</p>
          </div>
          <div className="bg-secondary border border-border rounded p-2">
            <p className="font-semibold text-foreground">50-69</p>
            <p className="text-muted-foreground">NEUTRAL<br/>Mixed signals</p>
          </div>
          <div className="bg-trading-red/5 border border-trading-red/20 rounded p-2">
            <p className="font-semibold text-trading-red">35-49</p>
            <p className="text-muted-foreground">WEAK<br/>Avoid unless high R/R</p>
          </div>
          <div className="bg-trading-red/10 border border-trading-red/30 rounded p-2">
            <p className="font-semibold text-trading-red">0-34</p>
            <p className="text-muted-foreground">NO TRADE<br/>Insufficient confluence</p>
          </div>
        </div>
        
        <div className="mt-4 pt-4 border-t border-border space-y-2 text-xs">
          <p className="text-muted-foreground"><strong>Scoring Factors (each 0-20 pts):</strong></p>
          <div className="grid grid-cols-1 md:grid-cols-5 gap-2">
            <span className="text-muted-foreground">• Trend Alignment (25%)</span>
            <span className="text-muted-foreground">• Structure Break (25%)</span>
            <span className="text-muted-foreground">• Volatility (20%)</span>
            <span className="text-muted-foreground">• Volume (15%)</span>
            <span className="text-muted-foreground">• Session (15%)</span>
          </div>
        </div>
      </motion.div>
    </div>
  );
};

export default StrategySignalsPanel;
