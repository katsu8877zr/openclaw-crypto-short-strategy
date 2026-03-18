import pandas as pd

class BacktestEngine:
    def __init__(self, initial_capital=1000.0):
        self.initial_capital = initial_capital
        self.capital = initial_capital
        
        # 记录每笔交易
        self.trades = []
        
        # 当前仓位状态
        self.position = None
        
    def clear_position(self):
        # 跨币种遍历时仅重置当前可能存在的残留仓位，保留历史交易记录和可用资金池
        self.position = None

    def run(self, df: pd.DataFrame, symbol: str):
        """
        流式单品种回测入口。遍历 DF 每一行。
        为简单实现，我们假设可以以收盘价或下一根K线开盘价执行。
        这里以触发当根K线的收盘价作为入场价/止盈价的基准近似。
        """
        for i in range(len(df)):
            row = df.iloc[i]
            current_price = row['close']
            
            # 1. 如果有持仓，先处理止盈、加仓和止损
            if self.position is not None:
                # 计算浮盈浮亏 (做空，价格下跌为盈利)
                unrealized_pnl = (self.position['entry_price'] - current_price) / self.position['entry_price']
                
                # 记录最高浮盈
                if unrealized_pnl > self.position['max_unrealized_pnl']:
                    self.position['max_unrealized_pnl'] = unrealized_pnl
                
                # --- A: 追踪止盈 ---
                # 当最高账面浮盈达到 35% 后，回撤 5% 立刻触发清仓
                if self.position['max_unrealized_pnl'] >= 0.35:
                    if unrealized_pnl <= self.position['max_unrealized_pnl'] - 0.05:
                        self._close_position(current_price, row['timestamp'], reason="Trailing Take Profit")
                        continue
                        
                # --- B: 倒金字塔加仓 ---
                # P1: 若较 P0 入场价上涨 50%
                price_ratio_p0 = current_price / self.position['p0_price']
                if self.position['stage'] == 0 and price_ratio_p0 >= 1.50:
                    self._add_position(current_price, 150.0, stage=1)
                # P2: 若较 P1 入场价再上涨 70% (相对 P1 的 1.7)
                elif self.position['stage'] == 1:
                    price_ratio_p1 = current_price / self.position['p1_price']
                    if price_ratio_p1 >= 1.70:
                        self._add_position(current_price, 300.0, stage=2)
                        
                # --- C: 极限硬止损 (简化版：仓位亏损 100%) ---
                # 若亏损额达到入场总额
                if unrealized_pnl <= -1.0:
                    self._close_position(current_price, row['timestamp'], reason="Hard Stop Loss")
                    continue
                    
            # 2. 如果空仓，检查是否触发信号建仓
            if self.position is None and row.get('signal', False):
                self._open_position(current_price, row['timestamp'], symbol)
                
        # 循环结束，如果有未平仓敞口，在最后一根K线强制按收盘价平仓结算
        if self.position is not None:
            last_row = df.iloc[-1]
            self._close_position(last_row['close'], last_row['timestamp'], reason="End of Data Force Close")

    def _open_position(self, price, timestamp, symbol):
        self.position = {
            'symbol': symbol,
            'entry_time': timestamp,
            'entry_price': price,        # 动态均价
            'position_size_usd': 50.0,   # P0
            'stage': 0,
            'p0_price': price,
            'p1_price': 0.0,
            'max_unrealized_pnl': 0.0
        }

    def _add_position(self, current_price, amount_usd, stage):
        # 重新计算均价 (简化的均价计算)
        old_size = self.position['position_size_usd']
        new_size = old_size + amount_usd
        
        # 简单加权: (Old_Size * Old_Price + New_Size * New_Price) / Total_Size
        # 对于做空，成本均价计算类似
        old_qty = old_size / self.position['entry_price']
        new_qty = amount_usd / current_price
        new_avg_price = new_size / (old_qty + new_qty)
        
        self.position['entry_price'] = new_avg_price
        self.position['position_size_usd'] = new_size
        self.position['stage'] = stage
        
        if stage == 1:
            self.position['p1_price'] = current_price

    def _close_position(self, price, timestamp, reason):
        # 计算已实现盈亏 (做空)
        realized_pnl_pct = (self.position['entry_price'] - price) / self.position['entry_price']
        realized_profit_usd = self.position['position_size_usd'] * realized_pnl_pct
        
        self.capital += realized_profit_usd
        
        self.trades.append({
            'symbol': self.position['symbol'],
            'entry_time': self.position['entry_time'],
            'exit_time': timestamp,
            'entry_price': self.position['entry_price'],
            'exit_price': price,
            'size_usd': self.position['position_size_usd'],
            'stage_reached': self.position['stage'],
            'pnl_pct': realized_pnl_pct,
            'pnl_usd': realized_profit_usd,
            'reason': reason
        })
        
        self.position = None

    def get_results(self):
        df_trades = pd.DataFrame(self.trades)
        total_pnl = sum([t['pnl_usd'] for t in self.trades]) if len(self.trades)>0 else 0
        win_rate = len([t for t in self.trades if t['pnl_usd'] > 0]) / len(self.trades) if len(self.trades)>0 else 0
        return {
            'final_capital': self.capital,
            'total_trades': len(self.trades),
            'win_rate': win_rate,
            'total_pnl_usd': total_pnl,
            'trades': df_trades
        }
