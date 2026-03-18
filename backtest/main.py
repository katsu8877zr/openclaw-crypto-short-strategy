from data_fetcher import DataFetcher
from scorer import Scorer
from engine import BacktestEngine
import time

def main():
    print("Initializing components...")
    fetcher = DataFetcher()
    scorer = Scorer()
    engine = BacktestEngine(initial_capital=2000.0)
    
    # 获取一部分永续合约（为避免时间过长，只测几个著名的）
    # 实际运行中可以替换为全量市场
    test_symbols = ['TRB/USDT:USDT', 'GAS/USDT:USDT', 'LINA/USDT:USDT', 'BTC/USDT:USDT']
    
    print(f"Target symbols: {test_symbols}")
    
    for symbol in test_symbols:
        # 获取 15 分钟历史 K 线，limit=1500 大约是过去 15 天的数据
        df = fetcher.fetch_ohlcv(symbol, timeframe='15m', limit=1500)
        
        if df.empty:
            continue
            
        print(f"Processing {symbol}... calculating features and signals.")
        df_scored = scorer.generate_signals(df)
        
        signal_count = df_scored['signal'].sum()
        print(f"[{symbol}] Found {signal_count} short signals.")
        
        if signal_count > 0:
            print(f"Running backtest engine for {symbol}...")
            engine.clear_position()  # 清理可能残留的交叉持仓
            engine.run(df_scored, symbol)
            
    # 输出汇总结果
    results = engine.get_results()
    print("\n" + "="*40)
    print("BACKTEST RESULTS")
    print("="*40)
    print(f"Total Trades : {results['total_trades']}")
    print(f"Win Rate     : {results['win_rate'] * 100:.2f}%")
    print(f"Total PnL    : ${results['total_pnl_usd']:.2f}")
    report_path = r"C:\Users\33011\.gemini\antigravity\brain\12ffb8df-2019-4a8d-b6ae-26e088ec90e5\backtest_report.md"
    trades_df = results['trades']
    
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# 妖币暴涨做空策略 - 完整回测数据报告\n\n")
        f.write("## 1. 核心回测统计 (Core Statistics)\n\n")
        f.write(f"- **总交易笔数 (Total Trades)** : {results['total_trades']}\n")
        f.write(f"- **系统胜率 (Win Rate)**       : {results['win_rate'] * 100:.2f}%\n")
        f.write(f"- **总盈亏额 (Total PnL)**      : ${results['total_pnl_usd']:.2f}\n")
        f.write(f"- **期末总池 (Final Capital)**  : ${results['final_capital']:.2f}\n\n")
        
        f.write("## 2. 交易流明细表 (All Trades Ledger)\n\n")
        if not trades_df.empty:
            f.write(trades_df.to_markdown(index=False))
        else:
            f.write("没有产生任何交易数据 (0 trades).")
            
    print(f"\n完整报告已生成至: {report_path}")

if __name__ == "__main__":
    main()
