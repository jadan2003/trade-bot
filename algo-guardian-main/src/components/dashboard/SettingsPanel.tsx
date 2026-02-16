import React, { useState, useEffect } from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Switch } from '@/components/ui/switch';
import { Slider } from '@/components/ui/slider';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Label } from '@/components/ui/label';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Settings, Save, AlertCircle, Play, StopCircle, Pause, AlertTriangle } from 'lucide-react';
import { useBotContext } from '@/contexts/BotContext';

interface BotConfig {
  is_active: boolean;
  risk_per_trade: number;
  max_trades_per_day: number;
  max_daily_loss: number;
  max_drawdown: number;
  confluence_threshold: number;
  trading_pairs: string[];
  allow_london: boolean;
  allow_ny: boolean;
  demo_mode: boolean;
}

export function SettingsPanel() {
  const { isActive, isPaused, session, startBot, stopBot, pauseBot, resumeBot, refreshBotStatus } = useBotContext();
  
  const [config, setConfig] = useState<BotConfig>({
    is_active: false,
    risk_per_trade: 1.0,
    max_trades_per_day: 3,
    max_daily_loss: 3.0,
    max_drawdown: 5.0,
    confluence_threshold: 60,
    trading_pairs: ['EURUSD', 'GBPUSD', 'USDJPY'],
    allow_london: true,
    allow_ny: true,
    demo_mode: false,
  });

  const [unsavedChanges, setUnsavedChanges] = useState(false);
  const [saveStatus, setSaveStatus] = useState<'idle' | 'saving' | 'saved'>('idle');
  const [loading, setLoading] = useState(true);

  // Load bot config from backend
  const loadConfig = async () => {
    try {
      const response = await fetch('http://localhost:8000/api/bot/config');
      if (response.ok) {
        const data = await response.json();
        // Merge with defaults to ensure all fields are defined
        setConfig(prev => ({
          ...prev,
          ...data,
          demo_mode: data.demo_mode ?? false, // Ensure demo_mode is always boolean
        }));
      }
    } catch (error) {
      console.error('Failed to load bot config:', error);
    } finally {
      setLoading(false);
    }
  };

  // Load config on mount only
  useEffect(() => {
    loadConfig();
  }, []);

  const handleConfigChange = (key: keyof BotConfig, value: any) => {
    setConfig(prev => ({ ...prev, [key]: value }));
    setUnsavedChanges(true);
  };

  // Auto-save demo_mode immediately when toggled
  const handleDemoModeChange = async (value: boolean) => {
    setConfig(prev => ({ ...prev, demo_mode: value }));
    
    try {
      const response = await fetch('http://localhost:8000/api/bot/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ demo_mode: value }),
      });
      if (response.ok) {
        setUnsavedChanges(false);
      }
    } catch (error) {
      console.error('Failed to save demo_mode:', error);
    }
  };

  const handleSave = async () => {
    setSaveStatus('saving');
    try {
      const updatePayload: any = {};
      
      // Only send changed fields
      if (config.risk_per_trade !== undefined) updatePayload.risk_per_trade = config.risk_per_trade;
      if (config.max_trades_per_day !== undefined) updatePayload.max_trades_per_day = config.max_trades_per_day;
      if (config.max_daily_loss !== undefined) updatePayload.max_daily_loss = config.max_daily_loss;
      if (config.max_drawdown !== undefined) updatePayload.max_drawdown = config.max_drawdown;
      if (config.confluence_threshold !== undefined) updatePayload.confluence_threshold = config.confluence_threshold;
      if (config.trading_pairs !== undefined) updatePayload.trading_pairs = config.trading_pairs;
      if (config.allow_london !== undefined) updatePayload.allow_london = config.allow_london;
      if (config.allow_ny !== undefined) updatePayload.allow_ny = config.allow_ny;
      if (config.demo_mode !== undefined) updatePayload.demo_mode = config.demo_mode;

      const response = await fetch('http://localhost:8000/api/bot/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(updatePayload),
      });

      if (response.ok) {
        setSaveStatus('saved');
        setUnsavedChanges(false);
        setTimeout(() => setSaveStatus('idle'), 3000);
      }
    } catch (error) {
      console.error('Failed to save config:', error);
      setSaveStatus('idle');
    }
  };

  if (loading) {
    return <div className="text-center text-muted-foreground">Loading...</div>;
  }

  return (
    <div className="w-full space-y-4">
      {/* Bot Control Status */}
      <Card className="p-4 bg-card border-border">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3">
            <Settings className="w-5 h-5 text-primary" />
            <div>
              <h3 className="font-semibold text-foreground">Bot Control</h3>
              <p className="text-sm text-muted-foreground">
                {isActive ? (
                  <>
                    🟢 Bot is {isPaused ? 'PAUSED' : 'RUNNING'} - {session} Session
                  </>
                ) : (
                  '🔴 Bot is STOPPED'
                )}
              </p>
            </div>
          </div>
        </div>

        {/* Bot Control Buttons */}
        <div className="flex gap-2 flex-wrap">
          <Button
            onClick={startBot}
            disabled={isActive}
            className="flex items-center gap-2 bg-trading-green hover:bg-trading-green/90 disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            Start
          </Button>
          
          <Button
            onClick={pauseBot}
            disabled={!isActive || isPaused}
            className="flex items-center gap-2 bg-trading-yellow hover:bg-trading-yellow/90 disabled:opacity-50"
          >
            <Pause className="w-4 h-4" />
            Pause
          </Button>

          <Button
            onClick={resumeBot}
            disabled={!isActive || !isPaused}
            className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            Resume
          </Button>

          <Button
            onClick={stopBot}
            disabled={!isActive}
            className="flex items-center gap-2 bg-trading-red hover:bg-trading-red/90 disabled:opacity-50"
          >
            <StopCircle className="w-4 h-4" />
            Stop
          </Button>
        </div>
      </Card>

      {/* Configuration Tabs */}
      <Tabs defaultValue="risk" className="w-full">
        <TabsList className="grid w-full grid-cols-3 bg-muted">
          <TabsTrigger value="risk">💰 Risk</TabsTrigger>
          <TabsTrigger value="trading">📊 Trading</TabsTrigger>
          <TabsTrigger value="quality">🎯 Quality</TabsTrigger>
        </TabsList>

        {/* Risk Tab */}
        <TabsContent value="risk" className="space-y-6">
          <Card className="p-6 bg-card border-border">
            {/* Risk Per Trade */}
            <div className="space-y-3 mb-6">
              <div className="flex items-center justify-between">
                <div>
                  <Label className="text-foreground font-semibold">Risk Per Trade (%)</Label>
                  <p className="text-xs text-muted-foreground">Percentage of balance risked per trade</p>
                </div>
                <span className="text-2xl font-bold text-primary">{config.risk_per_trade.toFixed(2)}%</span>
              </div>
              <Slider
                value={[config.risk_per_trade]}
                onValueChange={(value) => handleConfigChange('risk_per_trade', value[0])}
                min={0.1}
                max={5}
                step={0.1}
                className="w-full"
              />
            </div>

            {/* Max Daily Loss */}
            <div className="space-y-3 mb-6">
              <div className="flex items-center justify-between">
                <div>
                  <Label className="text-foreground font-semibold">Max Daily Loss (%)</Label>
                  <p className="text-xs text-muted-foreground">Stop trading if daily loss exceeds this</p>
                </div>
                <span className="text-2xl font-bold text-trading-red">{config.max_daily_loss.toFixed(1)}%</span>
              </div>
              <Slider
                value={[config.max_daily_loss]}
                onValueChange={(value) => handleConfigChange('max_daily_loss', value[0])}
                min={1}
                max={10}
                step={0.5}
                className="w-full"
              />
            </div>

            {/* Max Drawdown */}
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <Label className="text-foreground font-semibold">Max Drawdown (%)</Label>
                  <p className="text-xs text-muted-foreground">Maximum allowed account drawdown</p>
                </div>
                <span className="text-2xl font-bold text-accent">{config.max_drawdown.toFixed(1)}%</span>
              </div>
              <Slider
                value={[config.max_drawdown]}
                onValueChange={(value) => handleConfigChange('max_drawdown', value[0])}
                min={2}
                max={20}
                step={0.5}
                className="w-full"
              />
            </div>
          </Card>
        </TabsContent>

        {/* Trading Tab */}
        <TabsContent value="trading" className="space-y-6">
          <Card className="p-6 bg-card border-border">
            {/* Max Trades Per Day */}
            <div className="space-y-3 mb-6">
              <div className="flex items-center justify-between">
                <div>
                  <Label className="text-foreground font-semibold">Max Trades Per Day</Label>
                  <p className="text-xs text-muted-foreground">Prevent overtrading</p>
                </div>
                <span className="text-2xl font-bold text-primary">{config.max_trades_per_day}</span>
              </div>
              <Slider
                value={[config.max_trades_per_day]}
                onValueChange={(value) => handleConfigChange('max_trades_per_day', Math.round(value[0]))}
                min={1}
                max={10}
                step={1}
                className="w-full"
              />
            </div>

            {/* Trading Pairs */}
            <div className="space-y-3 mb-6">
              <Label className="text-foreground font-semibold">Trading Pairs</Label>
              <div className="grid grid-cols-1 gap-2">
                {['EURUSD', 'GBPUSD', 'USDJPY'].map(pair => (
                  <div key={pair} className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      id={pair}
                      checked={config.trading_pairs.includes(pair)}
                      onChange={(e) => {
                        if (e.target.checked) {
                          handleConfigChange('trading_pairs', [...config.trading_pairs, pair]);
                        } else {
                          handleConfigChange('trading_pairs', config.trading_pairs.filter(p => p !== pair));
                        }
                      }}
                      className="w-4 h-4 accent-primary rounded"
                    />
                    <label htmlFor={pair} className="text-sm text-foreground cursor-pointer">{pair}</label>
                  </div>
                ))}
              </div>
            </div>

            {/* Sessions */}
            <div className="space-y-3">
              <Label className="text-foreground font-semibold">Trading Sessions</Label>
              <div className="space-y-2">
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id="london"
                    checked={config.allow_london}
                    onChange={(e) => handleConfigChange('allow_london', e.target.checked)}
                    className="w-4 h-4 accent-primary rounded"
                  />
                  <label htmlFor="london" className="text-sm text-foreground cursor-pointer">
                    🇬🇧 London (08:00-17:00 UTC)
                  </label>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id="ny"
                    checked={config.allow_ny}
                    onChange={(e) => handleConfigChange('allow_ny', e.target.checked)}
                    className="w-4 h-4 accent-primary rounded"
                  />
                  <label htmlFor="ny" className="text-sm text-foreground cursor-pointer">
                    🗽 New York (13:00-22:00 UTC)
                  </label>
                </div>
              </div>
            </div>

            {/* Demo Mode */}
            <div className="space-y-3 p-4 bg-secondary/20 rounded-lg border border-primary/20">
              <div className="flex items-center justify-between">
                <div>
                  <Label className="text-foreground font-semibold">🧪 Demo Mode</Label>
                  <p className="text-xs text-muted-foreground">Bypass session filter for testing (generates signals anytime)</p>
                </div>
                <input
                  type="checkbox"
                  id="demo_mode"
                  checked={config.demo_mode}
                  onChange={(e) => handleDemoModeChange(e.target.checked)}
                  className="w-5 h-5 accent-primary rounded"
                />
              </div>
              {config.demo_mode && (
                <Alert className="bg-warning/10 border-warning/30">
                  <AlertTriangle className="h-4 w-4 text-warning" />
                  <AlertDescription className="text-xs text-warning">
                    Demo Mode ACTIVE - Session filter disabled. Signals will be generated outside trading hours.
                  </AlertDescription>
                </Alert>
              )}
            </div>
          </Card>
        </TabsContent>

        {/* Quality Tab */}
        <TabsContent value="quality" className="space-y-6">
          <Card className="p-6 bg-card border-border">
            {/* Confluence Threshold */}
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <Label className="text-foreground font-semibold">Confluence Threshold</Label>
                  <p className="text-xs text-muted-foreground">Minimum signal confidence score (0-100)</p>
                </div>
                <span className="text-2xl font-bold text-accent">{config.confluence_threshold}</span>
              </div>
              <Slider
                value={[config.confluence_threshold]}
                onValueChange={(value) => handleConfigChange('confluence_threshold', Math.round(value[0]))}
                min={40}
                max={100}
                step={5}
                className="w-full"
              />
              <p className="text-xs text-muted-foreground mt-2">
                Higher = More selective signals = Higher win rate but fewer trades
              </p>
            </div>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Info Alert */}
      <Alert className="bg-primary/10 border-primary">
        <AlertCircle className="h-4 w-4 text-primary" />
        <AlertDescription className="text-foreground">
          Configuration changes apply immediately to the trading bot. Make changes only when you understand the impact.
        </AlertDescription>
      </Alert>

      {/* Save Button */}
      <div className="flex gap-2">
        <Button
          onClick={handleSave}
          disabled={!unsavedChanges}
          className={`flex-1 ${
            saveStatus === 'saved'
              ? 'bg-trading-green hover:bg-trading-green/90'
              : 'bg-primary hover:bg-primary/90'
          }`}
        >
          <Save className="w-4 h-4 mr-2" />
          {saveStatus === 'saving' ? 'Saving...' : saveStatus === 'saved' ? 'Saved ✓' : 'Save Configuration'}
        </Button>
      </div>
    </div>
  );
}
