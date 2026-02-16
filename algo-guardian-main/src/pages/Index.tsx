import React, { useState } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { BarChart3, Activity, LineChart, Bot, Sun, Moon, Zap, Settings, FileText } from "lucide-react";
import { useTheme } from "next-themes";
import AccountOverview from "@/components/dashboard/AccountOverview";
import MarketOverview from "@/components/dashboard/MarketOverview";
import TradeActivity from "@/components/dashboard/TradeActivity";
import AnalyticsPanel from "@/components/dashboard/AnalyticsPanel";
import StrategySignalsPanel from "@/components/dashboard/StrategySignalsPanel";
import BotStatus from "@/components/dashboard/BotStatus";
import { SettingsPanel } from "@/components/dashboard/SettingsPanel";
import { LogsPanel } from "@/components/dashboard/LogsPanel";

const Index = () => {
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  React.useEffect(() => {
    setMounted(true);
  }, []);

  React.useEffect(() => {
    // Apply theme to both html and body elements
    if (mounted && theme) {
      const isDark = theme === "dark";
      if (isDark) {
        document.documentElement.classList.add("dark");
        document.body.classList.add("dark");
      } else {
        document.documentElement.classList.remove("dark");
        document.body.classList.remove("dark");
      }
      localStorage.setItem("jibu-theme", theme);
    }
  }, [theme, mounted]);

  const handleThemeChange = () => {
    const newTheme = theme === "dark" ? "light" : "dark";
    setTheme(newTheme);
  };

  return (
    <div className="w-full h-screen flex flex-col bg-background text-foreground overflow-hidden">
      {/* Header */}
      <header className="border-b border-border bg-card/50 backdrop-blur-sm sticky top-0 z-50 flex-shrink-0">
        <div className="mx-auto max-w-[1440px] px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2">
              <Bot className="h-6 w-6 text-primary" />
              <h1 className="text-lg font-bold text-foreground tracking-tight">JIBU<span className="text-primary">FX</span></h1>
            </div>
            <span className="hidden sm:inline-block text-[10px] font-mono uppercase tracking-widest text-muted-foreground bg-secondary px-2 py-0.5 rounded">v2.4.1</span>
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={handleThemeChange}
              className="flex items-center justify-center h-8 w-8 rounded-md bg-secondary text-foreground hover:bg-secondary/80 transition-colors"
              aria-label="Toggle theme"
            >
              {mounted && theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <div className="flex items-center gap-2 text-xs text-muted-foreground font-mono">
              <div className="h-2 w-2 rounded-full bg-trading-green animate-pulse-subtle" />
              <span>MT5 Connected</span>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto mx-auto max-w-[1440px] px-4 py-4 space-y-4 w-full">
        <BotStatus />

        <Tabs defaultValue="dashboard" className="w-full">
          <TabsList className="bg-card border border-border h-9 mb-4">
            <TabsTrigger value="dashboard" className="text-xs gap-1.5 data-[state=active]:bg-primary data-[state=active]:text-primary-foreground">
              <BarChart3 className="h-3.5 w-3.5" />
              Dashboard
            </TabsTrigger>
            <TabsTrigger value="strategies" className="text-xs gap-1.5 data-[state=active]:bg-primary data-[state=active]:text-primary-foreground">
              <Zap className="h-3.5 w-3.5" />
              Strategies
            </TabsTrigger>
            <TabsTrigger value="analytics" className="text-xs gap-1.5 data-[state=active]:bg-primary data-[state=active]:text-primary-foreground">
              <LineChart className="h-3.5 w-3.5" />
              Analytics
            </TabsTrigger>
            <TabsTrigger value="settings" className="text-xs gap-1.5 data-[state=active]:bg-primary data-[state=active]:text-primary-foreground">
              <Settings className="h-3.5 w-3.5" />
              Settings
            </TabsTrigger>
            <TabsTrigger value="logs" className="text-xs gap-1.5 data-[state=active]:bg-primary data-[state=active]:text-primary-foreground">
              <FileText className="h-3.5 w-3.5" />
              Logs
            </TabsTrigger>
          </TabsList>

          <TabsContent value="dashboard" className="mt-0 space-y-4">
            <AccountOverview />
            <MarketOverview />
            <TradeActivity />
          </TabsContent>

          <TabsContent value="strategies" className="mt-0">
            <StrategySignalsPanel />
          </TabsContent>

          <TabsContent value="analytics" className="mt-0">
            <AnalyticsPanel />
          </TabsContent>

          <TabsContent value="settings" className="mt-0">
            <SettingsPanel />
          </TabsContent>

          <TabsContent value="logs" className="mt-0">
            <LogsPanel />
          </TabsContent>
        </Tabs>
      </main>

      {/* Footer */}
      <footer className="border-t border-border py-3 flex-shrink-0 bg-card/50 backdrop-blur-sm">
        <div className="mx-auto max-w-[1440px] px-4 flex items-center justify-between text-[10px] text-muted-foreground font-mono">
          <span>JIBU FX Trading System</span>
          <span>Latency: 12ms • Uptime: 99.97%</span>
        </div>
      </footer>
    </div>
  );
};

export default Index;
