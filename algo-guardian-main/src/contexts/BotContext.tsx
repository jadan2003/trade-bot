import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';

interface BotContextType {
  isActive: boolean;
  isKillSwitch: boolean;
  isPaused: boolean;
  session: string;
  trades_today: number;
  daily_pnl: number;
  open_trades: number;
  
  setIsActive: (value: boolean) => void;
  setIsKillSwitch: (value: boolean) => void;
  setPaused: (value: boolean) => void;
  
  toggleBot: () => void;
  startBot: () => Promise<void>;
  stopBot: () => Promise<void>;
  pauseBot: () => Promise<void>;
  resumeBot: () => Promise<void>;
  activateKillSwitch: () => Promise<void>;
  deactivateKillSwitch: () => Promise<void>;
  refreshBotStatus: () => Promise<void>;
}

const BotContext = createContext<BotContextType | undefined>(undefined);

export function BotProvider({ children }: { children: React.ReactNode }) {
  const [isActive, setIsActive] = useState(false);
  const [isKillSwitch, setIsKillSwitch] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [session, setSession] = useState('CLOSED');
  const [trades_today, setTradesToday] = useState(0);
  const [daily_pnl, setDailyPnL] = useState(0);
  const [open_trades, setOpenTrades] = useState(0);

  // Load bot state from API on mount and poll periodically
  useEffect(() => {
    const loadBotState = async () => {
      try {
        const response = await fetch('http://localhost:8000/api/bot/status');
        if (response.ok) {
          const data = await response.json();
          setIsActive(data.is_running || false);
          setSession(data.session || 'CLOSED');
          setTradesToday(data.state?.trades_today || 0);
          setDailyPnL(data.state?.daily_pnl || 0);
          setOpenTrades(data.open_trades || 0);
        }
      } catch (err) {
        console.error('Failed to load bot state:', err);
      }
    };

    loadBotState();
    
    // Poll every 5 seconds
    const pollInterval = setInterval(loadBotState, 5000);
    return () => clearInterval(pollInterval);
  }, []);

  const refreshBotStatus = useCallback(async () => {
    try {
      const response = await fetch('http://localhost:8000/api/bot/status');
      if (response.ok) {
        const data = await response.json();
        setIsActive(data.is_running || false);
        setSession(data.session || 'CLOSED');
        setTradesToday(data.state?.trades_today || 0);
        setDailyPnL(data.state?.daily_pnl || 0);
        setOpenTrades(data.open_trades || 0);
      }
    } catch (err) {
      console.error('Failed to refresh bot status:', err);
    }
  }, []);

  const startBot = async () => {
    try {
      await fetch('http://localhost:8000/api/bot/start', { method: 'POST' });
      setIsActive(true);
      setIsKillSwitch(false);
      setIsPaused(false);
      await refreshBotStatus();
    } catch (err) {
      console.error('Failed to start bot:', err);
    }
  };

  const stopBot = async () => {
    try {
      await fetch('http://localhost:8000/api/bot/stop', { method: 'POST' });
      setIsActive(false);
      setIsPaused(false);
      await refreshBotStatus();
    } catch (err) {
      console.error('Failed to stop bot:', err);
    }
  };

  const pauseBot = async () => {
    try {
      await fetch('http://localhost:8000/api/bot/pause', { method: 'POST' });
      setIsPaused(true);
      await refreshBotStatus();
    } catch (err) {
      console.error('Failed to pause bot:', err);
    }
  };

  const resumeBot = async () => {
    try {
      await fetch('http://localhost:8000/api/bot/resume', { method: 'POST' });
      setIsPaused(false);
      await refreshBotStatus();
    } catch (err) {
      console.error('Failed to resume bot:', err);
    }
  };

  const toggleBot = async () => {
    if (isActive) {
      await stopBot();
    } else {
      await startBot();
    }
  };

  const activateKillSwitch = async () => {
    try {
      await fetch('http://localhost:8000/api/bot/kill-switch', { method: 'POST' });
      setIsKillSwitch(true);
      setIsActive(false);
      setIsPaused(false);
      await refreshBotStatus();
    } catch (err) {
      console.error('Failed to activate kill switch:', err);
    }
  };

  const deactivateKillSwitch = async () => {
    setIsKillSwitch(false);
  };

  return (
    <BotContext.Provider
      value={{
        isActive,
        isKillSwitch,
        isPaused,
        session,
        trades_today,
        daily_pnl,
        open_trades,
        setIsActive,
        setIsKillSwitch,
        setPaused: setIsPaused,
        toggleBot,
        startBot,
        stopBot,
        pauseBot,
        resumeBot,
        activateKillSwitch,
        deactivateKillSwitch,
        refreshBotStatus,
      }}
    >
      {children}
    </BotContext.Provider>
  );
}

export function useBotContext() {
  const context = useContext(BotContext);
  if (context === undefined) {
    throw new Error('useBotContext must be used within a BotProvider');
  }
  return context;
}
