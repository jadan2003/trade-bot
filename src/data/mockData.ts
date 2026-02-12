export interface AccountData {
  balance: number;
  equity: number;
  dailyPnl: number;
  dailyPnlPercent: number;
  openPositions: number;
  winRate: number;
  drawdown: number;
  totalTrades: number;
  profitFactor: number;
  sharpeRatio: number;
  avgRR: number;
  maxDrawdown: number;
}

export interface MarketPair {
  symbol: string;
  trend: "bullish" | "bearish" | "neutral";
  confidence: number;
  atr: number;
  spread: number;
  price: number;
  change: number;
  ema50: number;
  ema200: number;
  session: string;
}

export interface Trade {
  id: string;
  pair: string;
  type: "BUY" | "SELL";
  entryPrice: number;
  currentPrice: number;
  sl: number;
  tp: number;
  rr: number;
  pnl: number;
  lotSize: number;
  duration: string;
  confidence: number;
  strategy: string;
}

export interface EquityPoint {
  date: string;
  equity: number;
}

export interface MonthlyReturn {
  month: string;
  return: number;
}

export interface HourlyHeatmap {
  hour: number;
  day: string;
  trades: number;
  pnl: number;
}

export const accountData: AccountData = {
  balance: 52847.32,
  equity: 53219.87,
  dailyPnl: 1247.55,
  dailyPnlPercent: 2.41,
  openPositions: 3,
  winRate: 68.4,
  drawdown: 3.2,
  totalTrades: 847,
  profitFactor: 2.14,
  sharpeRatio: 1.87,
  avgRR: 2.3,
  maxDrawdown: 8.7,
};

export const marketPairs: MarketPair[] = [
  { symbol: "EUR/USD", trend: "bullish", confidence: 82, atr: 0.0067, spread: 0.8, price: 1.0892, change: 0.34, ema50: 1.0878, ema200: 1.0845, session: "London" },
  { symbol: "GBP/USD", trend: "bullish", confidence: 74, atr: 0.0089, spread: 1.2, price: 1.2734, change: 0.21, ema50: 1.2718, ema200: 1.2690, session: "London" },
  { symbol: "USD/JPY", trend: "bearish", confidence: 67, atr: 0.78, spread: 1.0, price: 149.32, change: -0.45, ema50: 149.87, ema200: 150.24, session: "London" },
  { symbol: "XAU/USD", trend: "bullish", confidence: 91, atr: 18.4, spread: 2.5, price: 2387.45, change: 1.12, ema50: 2365.20, ema200: 2312.80, session: "London" },
  { symbol: "USD/CHF", trend: "neutral", confidence: 43, atr: 0.0054, spread: 1.1, price: 0.8834, change: -0.08, ema50: 0.8840, ema200: 0.8832, session: "London" },
  { symbol: "AUD/USD", trend: "bearish", confidence: 58, atr: 0.0072, spread: 1.0, price: 0.6543, change: -0.28, ema50: 0.6567, ema200: 0.6589, session: "Asia" },
];

export const activeTrades: Trade[] = [
  { id: "T-2847", pair: "EUR/USD", type: "BUY", entryPrice: 1.0865, currentPrice: 1.0892, sl: 1.0832, tp: 1.0931, rr: 2.0, pnl: 270.00, lotSize: 1.0, duration: "2h 34m", confidence: 82, strategy: "Breakout + Pullback" },
  { id: "T-2848", pair: "XAU/USD", type: "BUY", entryPrice: 2372.10, currentPrice: 2387.45, sl: 2354.00, tp: 2408.30, rr: 2.0, pnl: 1535.00, lotSize: 0.5, duration: "4h 12m", confidence: 91, strategy: "Trend Continuation" },
  { id: "T-2849", pair: "USD/JPY", type: "SELL", entryPrice: 149.87, currentPrice: 149.32, sl: 150.65, tp: 148.31, rr: 2.0, pnl: 368.57, lotSize: 0.8, duration: "1h 08m", confidence: 67, strategy: "Structure Break" },
];

export const recentClosedTrades: Trade[] = [
  { id: "T-2846", pair: "GBP/USD", type: "BUY", entryPrice: 1.2698, currentPrice: 1.2734, sl: 1.2665, tp: 1.2764, rr: 2.0, pnl: 360.00, lotSize: 1.0, duration: "3h 45m", confidence: 74, strategy: "Breakout" },
  { id: "T-2845", pair: "EUR/USD", type: "SELL", entryPrice: 1.0910, currentPrice: 1.0892, sl: 1.0935, tp: 1.0860, rr: 2.0, pnl: -250.00, lotSize: 1.0, duration: "1h 20m", confidence: 55, strategy: "Reversal" },
  { id: "T-2844", pair: "XAU/USD", type: "BUY", entryPrice: 2345.00, currentPrice: 2372.10, sl: 2327.00, tp: 2381.00, rr: 2.0, pnl: 1355.00, lotSize: 0.5, duration: "6h 10m", confidence: 88, strategy: "Trend Continuation" },
];

export const equityCurve: EquityPoint[] = [
  { date: "Jan", equity: 40000 },
  { date: "Feb", equity: 41200 },
  { date: "Mar", equity: 39800 },
  { date: "Apr", equity: 42500 },
  { date: "May", equity: 44100 },
  { date: "Jun", equity: 43200 },
  { date: "Jul", equity: 46800 },
  { date: "Aug", equity: 45900 },
  { date: "Sep", equity: 48300 },
  { date: "Oct", equity: 50100 },
  { date: "Nov", equity: 51600 },
  { date: "Dec", equity: 52847 },
];

export const monthlyReturns: MonthlyReturn[] = [
  { month: "Jan", return: 3.2 },
  { month: "Feb", return: 3.0 },
  { month: "Mar", return: -3.4 },
  { month: "Apr", return: 6.8 },
  { month: "May", return: 3.8 },
  { month: "Jun", return: -2.0 },
  { month: "Jul", return: 8.3 },
  { month: "Aug", return: -1.9 },
  { month: "Sep", return: 5.2 },
  { month: "Oct", return: 3.7 },
  { month: "Nov", return: 3.0 },
  { month: "Dec", return: 2.4 },
];

export const strategyPerformance = [
  { name: "Breakout + Pullback", trades: 245, winRate: 72, avgRR: 2.4, pnl: 12400 },
  { name: "Trend Continuation", trades: 198, winRate: 68, avgRR: 2.1, pnl: 9800 },
  { name: "Structure Break", trades: 167, winRate: 65, avgRR: 2.6, pnl: 8200 },
  { name: "Liquidity Sweep", trades: 134, winRate: 71, avgRR: 1.9, pnl: 7600 },
  { name: "Reversal", trades: 103, winRate: 58, avgRR: 2.8, pnl: 4200 },
];

export const hourlyHeatmap: HourlyHeatmap[] = (() => {
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri"];
  const data: HourlyHeatmap[] = [];
  for (const day of days) {
    for (let hour = 7; hour <= 21; hour++) {
      const isLondon = hour >= 8 && hour <= 16;
      const isNY = hour >= 13 && hour <= 21;
      const isOverlap = hour >= 13 && hour <= 16;
      const baseTrades = isOverlap ? 12 : isLondon || isNY ? 7 : 2;
      const trades = baseTrades + Math.floor(Math.random() * 5);
      const pnl = (Math.random() - 0.35) * trades * 50;
      data.push({ hour, day, trades, pnl: Math.round(pnl) });
    }
  }
  return data;
})();
