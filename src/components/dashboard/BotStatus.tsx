import { motion } from "framer-motion";
import { Power, Pause, Shield, Clock, Zap } from "lucide-react";
import { useState, useEffect } from "react";

interface BotStatusData {
  is_running: boolean;
  session: string;
  state: {
    trades_today: number;
  };
  config: {
    max_trades_per_day: number;
  };
  open_trades: number;
}

const BotStatus = () => {
  const [isActive, setIsActive] = useState(false);
  const [isKillSwitch, setIsKillSwitch] = useState(false);
  const [loading, setLoading] = useState(false);
  const [session, setSession] = useState("CLOSED");
  const [openTrades, setOpenTrades] = useState(0);
  const [maxTrades, setMaxTrades] = useState(5);

  // Fetch bot status
  useEffect(() => {
    const fetchStatus = async () => {
      try {
        const response = await fetch("http://localhost:8000/api/bot/status");
        if (response.ok) {
          const data: BotStatusData = await response.json();
          setIsActive(data.is_running);
          setSession(data.session);
          setOpenTrades(data.open_trades || 0);
          setMaxTrades(data.config?.max_trades_per_day || 5);
          setIsKillSwitch(false); // Reset kill switch from API state
        }
      } catch (error) {
        console.error("Failed to fetch bot status:", error);
      }
    };

    fetchStatus();
    const interval = setInterval(fetchStatus, 5000);
    return () => clearInterval(interval);
  }, []);

  const toggleBot = async () => {
    setLoading(true);
    try {
      const endpoint = isActive ? "/api/bot/stop" : "/api/bot/start";
      const response = await fetch(`http://localhost:8000${endpoint}`, {
        method: "POST",
      });
      if (response.ok) {
        setIsActive(!isActive);
        setIsKillSwitch(false);
      }
    } catch (error) {
      console.error("Failed to toggle bot:", error);
    } finally {
      setLoading(false);
    }
  };

  const toggleKillSwitch = async () => {
    setLoading(true);
    try {
      const response = await fetch("http://localhost:8000/api/bot/kill-switch", {
        method: "POST",
      });
      if (response.ok) {
        setIsKillSwitch(!isKillSwitch);
        setIsActive(false);
      }
    } catch (error) {
      console.error("Failed to toggle kill switch:", error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: 0.05 }}
      className="flex items-center gap-3 rounded-lg border border-border bg-card px-4 py-3 glow-card"
    >
      <div className="flex items-center gap-2">
        <div className={`h-2.5 w-2.5 rounded-full ${isActive && !isKillSwitch ? "bg-trading-green animate-pulse-subtle" : "bg-trading-red"}`} />
        <span className="text-sm font-semibold text-foreground">
          {isKillSwitch ? "KILL SWITCH ON" : isActive ? "BOT ACTIVE" : "BOT PAUSED"}
        </span>
      </div>

      <div className="flex items-center gap-1.5 ml-auto">
        <button
          onClick={toggleBot}
          disabled={loading}
          className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors disabled:opacity-50 ${
            isActive
              ? "bg-trading-green\/10 text-trading-green hover:bg-trading-green\/20"
              : "bg-secondary text-muted-foreground hover:bg-secondary/80"
          }`}
        >
          {isActive ? <Pause className="h-3 w-3" /> : <Power className="h-3 w-3" />}
          {isActive ? "Pause" : "Start"}
        </button>

        <button
          onClick={toggleKillSwitch}
          disabled={loading}
          className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors disabled:opacity-50 ${
            isKillSwitch
              ? "bg-trading-red\/10 text-trading-red hover:bg-trading-red\/20"
              : "bg-secondary text-muted-foreground hover:bg-secondary/80"
          }`}
        >
          <Shield className="h-3 w-3" />
          Kill Switch
        </button>
      </div>

      <div className="hidden sm:flex items-center gap-4 ml-4 border-l border-border pl-4">
        <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
          <Clock className="h-3 w-3" />
          <span>{session} Session</span>
        </div>
        <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
          <Zap className="h-3 w-3 text-trading-green" />
          <span className="font-mono">{openTrades}/{maxTrades * 3} trades open</span>
        </div>
      </div>
    </motion.div>
  );
};

export default BotStatus;
