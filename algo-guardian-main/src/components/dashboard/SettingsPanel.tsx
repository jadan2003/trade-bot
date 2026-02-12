import React, { useState, useEffect } from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Switch } from '@/components/ui/switch';
import { Slider } from '@/components/ui/slider';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Label } from '@/components/ui/label';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Settings, Save, AlertCircle } from 'lucide-react';

interface SettingsConfig {
  riskPercentage: number;
  rrRatio: number;
  maxTradesPerDay: number;
  sessionFilter: 'all' | 'london' | 'ny' | 'asia';
  strategyType: 'confluence' | 'multiframe' | 'breakout';
  botEnabled: boolean;
  stopLossType: 'fixed' | 'atr' | 'trailing';
  takeProfitMultiplier: number;
  spreadThreshold: number;
  slippageThreshold: number;
  latencyThreshold: number;
}

export function SettingsPanel() {
  const [settings, setSettings] = useState<SettingsConfig>({
    riskPercentage: 1.0,
    rrRatio: 1.5,
    maxTradesPerDay: 10,
    sessionFilter: 'all',
    strategyType: 'confluence',
    botEnabled: false,
    stopLossType: 'atr',
    takeProfitMultiplier: 2.0,
    spreadThreshold: 5.0,
    slippageThreshold: 2.0,
    latencyThreshold: 200,
  });

  const [unsavedChanges, setUnsavedChanges] = useState(false);
  const [saveStatus, setSaveStatus] = useState<'idle' | 'saving' | 'saved'>('idle');

  // Load settings from backend
  useEffect(() => {
    const loadSettings = async () => {
      try {
        const response = await fetch('/api/settings');
        if (response.ok) {
          const data = await response.json();
          setSettings(prev => ({ ...prev, ...data }));
        }
      } catch (error) {
        console.error('Failed to load settings:', error);
      }
    };

    loadSettings();
  }, []);

  const handleSettingChange = (key: keyof SettingsConfig, value: any) => {
    setSettings(prev => ({ ...prev, [key]: value }));
    setUnsavedChanges(true);
  };

  const handleSave = async () => {
    setSaveStatus('saving');
    try {
      const response = await fetch('/api/settings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(settings),
      });

      if (response.ok) {
        setSaveStatus('saved');
        setUnsavedChanges(false);
        setTimeout(() => setSaveStatus('idle'), 3000);
      }
    } catch (error) {
      console.error('Failed to save settings:', error);
      setSaveStatus('idle');
    }
  };

  const toggleBot = async () => {
    const newState = !settings.botEnabled;
    handleSettingChange('botEnabled', newState);

    try {
      await fetch('/api/bot/toggle', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: newState }),
      });
    } catch (error) {
      console.error('Failed to toggle bot:', error);
    }
  };

  return (
    <div className="w-full space-y-4">
      {/* Bot Status & Toggle */}
      <Card className="p-4 bg-gradient-to-r from-slate-900 to-slate-800 border-slate-700">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Settings className="w-5 h-5 text-blue-400" />
            <div>
              <h3 className="font-semibold text-white">Bot Control</h3>
              <p className="text-sm text-slate-400">
                {settings.botEnabled ? '🟢 Bot is RUNNING' : '🔴 Bot is STOPPED'}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-4">
            {unsavedChanges && (
              <div className="text-xs text-yellow-400 font-medium">Unsaved changes</div>
            )}
            <Switch
              checked={settings.botEnabled}
              onCheckedChange={toggleBot}
              className="scale-125"
            />
          </div>
        </div>
      </Card>

      {/* Settings Tabs */}
      <Tabs defaultValue="risk" className="w-full">
        <TabsList className="grid w-full grid-cols-3 bg-slate-800">
          <TabsTrigger value="risk">Risk & R/R</TabsTrigger>
          <TabsTrigger value="trading">Trading</TabsTrigger>
          <TabsTrigger value="quality">Quality</TabsTrigger>
        </TabsList>

        {/* Risk & Reward Tab */}
        <TabsContent value="risk" className="space-y-6">
          <Card className="p-6 bg-slate-900 border-slate-700">
            {/* Risk % */}
            <div className="space-y-2 mb-6">
              <div className="flex items-center justify-between">
                <Label className="text-slate-300">Risk Per Trade (%)</Label>
                <span className="text-lg font-bold text-blue-400">{settings.riskPercentage.toFixed(2)}%</span>
              </div>
              <Slider
                value={[settings.riskPercentage]}
                onValueChange={(value) => handleSettingChange('riskPercentage', value[0])}
                min={0.1}
                max={5}
                step={0.1}
                className="w-full"
              />
              <p className="text-xs text-slate-500">Maximum risk per trade (0.1% - 5%)</p>
            </div>

            {/* R/R Ratio */}
            <div className="space-y-2 mb-6">
              <div className="flex items-center justify-between">
                <Label className="text-slate-300">Risk/Reward Ratio</Label>
                <span className="text-lg font-bold text-green-400">1:{settings.rrRatio.toFixed(2)}</span>
              </div>
              <Slider
                value={[settings.rrRatio]}
                onValueChange={(value) => handleSettingChange('rrRatio', value[0])}
                min={1}
                max={5}
                step={0.1}
                className="w-full"
              />
              <p className="text-xs text-slate-500">Minimum acceptable R/R ratio (1:1 - 1:5)</p>
            </div>

            {/* Take Profit Multiplier */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label className="text-slate-300">Take Profit Multiplier</Label>
                <span className="text-lg font-bold text-yellow-400">{settings.takeProfitMultiplier.toFixed(1)}x</span>
              </div>
              <Slider
                value={[settings.takeProfitMultiplier]}
                onValueChange={(value) => handleSettingChange('takeProfitMultiplier', value[0])}
                min={1}
                max={5}
                step={0.1}
                className="w-full"
              />
              <p className="text-xs text-slate-500">TP = SL Distance × Multiplier</p>
            </div>
          </Card>
        </TabsContent>

        {/* Trading Settings Tab */}
        <TabsContent value="trading" className="space-y-6">
          <Card className="p-6 bg-slate-900 border-slate-700">
            {/* Max Trades Per Day */}
            <div className="space-y-2 mb-6">
              <div className="flex items-center justify-between">
                <Label className="text-slate-300">Max Trades Per Day</Label>
                <span className="text-lg font-bold text-purple-400">{settings.maxTradesPerDay}</span>
              </div>
              <Slider
                value={[settings.maxTradesPerDay]}
                onValueChange={(value) => handleSettingChange('maxTradesPerDay', Math.round(value[0]))}
                min={1}
                max={50}
                step={1}
                className="w-full"
              />
              <p className="text-xs text-slate-500">Prevent overtrading (1 - 50 trades)</p>
            </div>

            {/* Session Filter */}
            <div className="space-y-2 mb-6">
              <Label className="text-slate-300">Trading Session</Label>
              <Select value={settings.sessionFilter} onValueChange={(value: any) => handleSettingChange('sessionFilter', value)}>
                <SelectTrigger className="bg-slate-800 border-slate-600">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent className="bg-slate-800 border-slate-600">
                  <SelectItem value="all">🌍 All Sessions</SelectItem>
                  <SelectItem value="london">🇬🇧 London (08:00-16:00 GMT)</SelectItem>
                  <SelectItem value="ny">🗽 New York (13:00-21:00 GMT)</SelectItem>
                  <SelectItem value="asia">🌏 Asia (22:00-06:00 GMT)</SelectItem>
                </SelectContent>
              </Select>
              <p className="text-xs text-slate-500">Restrict trading to specific sessions</p>
            </div>

            {/* Stop Loss Type */}
            <div className="space-y-2">
              <Label className="text-slate-300">Stop Loss Type</Label>
              <Select value={settings.stopLossType} onValueChange={(value: any) => handleSettingChange('stopLossType', value)}>
                <SelectTrigger className="bg-slate-800 border-slate-600">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent className="bg-slate-800 border-slate-600">
                  <SelectItem value="fixed">📍 Fixed Pips</SelectItem>
                  <SelectItem value="atr">📊 ATR-Based</SelectItem>
                  <SelectItem value="trailing">⏱️ Trailing Stop</SelectItem>
                </SelectContent>
              </Select>
              <p className="text-xs text-slate-500">How to calculate stop loss distance</p>
            </div>
          </Card>
        </TabsContent>

        {/* Quality Filters Tab */}
        <TabsContent value="quality" className="space-y-6">
          <Card className="p-6 bg-slate-900 border-slate-700">
            {/* Strategy Selection */}
            <div className="space-y-2 mb-6">
              <Label className="text-slate-300">Strategy Type</Label>
              <Select value={settings.strategyType} onValueChange={(value: any) => handleSettingChange('strategyType', value)}>
                <SelectTrigger className="bg-slate-800 border-slate-600">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent className="bg-slate-800 border-slate-600">
                  <SelectItem value="confluence">🎯 Confluence (5-factor scoring)</SelectItem>
                  <SelectItem value="multiframe">⏱️ Multi-Timeframe (H1+M5)</SelectItem>
                  <SelectItem value="breakout">🚀 Breakout (structure breaks)</SelectItem>
                </SelectContent>
              </Select>
              <p className="text-xs text-slate-500">Signal generation method</p>
            </div>

            {/* Spread Threshold */}
            <div className="space-y-2 mb-6">
              <div className="flex items-center justify-between">
                <Label className="text-slate-300">Max Spread (pips)</Label>
                <span className="text-lg font-bold text-red-400">{settings.spreadThreshold.toFixed(1)}</span>
              </div>
              <Slider
                value={[settings.spreadThreshold]}
                onValueChange={(value) => handleSettingChange('spreadThreshold', value[0])}
                min={1}
                max={20}
                step={0.5}
                className="w-full"
              />
              <p className="text-xs text-slate-500">Skip trades if spread exceeds this (1-20 pips)</p>
            </div>

            {/* Slippage Threshold */}
            <div className="space-y-2 mb-6">
              <div className="flex items-center justify-between">
                <Label className="text-slate-300">Max Slippage (pips)</Label>
                <span className="text-lg font-bold text-orange-400">{settings.slippageThreshold.toFixed(1)}</span>
              </div>
              <Slider
                value={[settings.slippageThreshold]}
                onValueChange={(value) => handleSettingChange('slippageThreshold', value[0])}
                min={0.5}
                max={10}
                step={0.5}
                className="w-full"
              />
              <p className="text-xs text-slate-500">Reject orders with more slippage (0.5-10 pips)</p>
            </div>

            {/* Latency Threshold */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label className="text-slate-300">Max Latency (ms)</Label>
                <span className="text-lg font-bold text-cyan-400">{settings.latencyThreshold}</span>
              </div>
              <Slider
                value={[settings.latencyThreshold]}
                onValueChange={(value) => handleSettingChange('latencyThreshold', Math.round(value[0]))}
                min={50}
                max={1000}
                step={50}
                className="w-full"
              />
              <p className="text-xs text-slate-500">Skip if API latency exceeds (50-1000ms)</p>
            </div>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Warning & Save */}
      <Alert className="bg-slate-800 border-slate-700">
        <AlertCircle className="h-4 w-4 text-yellow-400" />
        <AlertDescription className="text-slate-300">
          These settings apply immediately. Adjust conservatively to avoid losses.
        </AlertDescription>
      </Alert>

      {/* Save Button */}
      <div className="flex gap-2">
        <Button
          onClick={handleSave}
          disabled={!unsavedChanges}
          className={`flex-1 ${
            saveStatus === 'saved'
              ? 'bg-green-600 hover:bg-green-700'
              : 'bg-blue-600 hover:bg-blue-700'
          }`}
        >
          <Save className="w-4 h-4 mr-2" />
          {saveStatus === 'saving' ? 'Saving...' : saveStatus === 'saved' ? 'Saved ✓' : 'Save Settings'}
        </Button>
      </div>
    </div>
  );
}
