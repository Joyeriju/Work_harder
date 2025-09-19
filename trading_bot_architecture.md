# Trading Bot Setup

## Requirements (requirements.txt)
```
ccxt>=4.0.0
numpy>=1.24.0
requests>=2.31.0
asyncio
dataclasses
typing-extensions
```

## Installation & Setup

1. **Install Dependencies**
```bash
pip install -r requirements.txt
```

2. **Project Structure**
```
trading_bot/
├── main.py
├── requirements.txt
├── api_managers/
│   └── ccxt_candle_builder.py
├── managers/
│   ├── signal_manager.py
│   └── framework_manager.py
├── signal_generators/
│   ├── market_structure_analyzer.py
│   ├── price_level_analyzer.py
│   ├── price_action_analyzer.py
│   └── indicator_analyzer.py
└── framework_generators/
    ├── framework_signal.py
    ├── uptrend_pullback_framework.py
    ├── uptrend_breakout_framework.py
    ├── downtrend_pullback_framework.py
    ├── downtrend_breakdown_framework.py
    ├── sideways_range_framework.py
    └── consolidation_breakout_framework.py
```


# Trading Bot Signal Manager Architecture

## Overview

This document outlines the technical architecture for a trading bot signal management system built on top of the CCXT candle builder. The system generates multi-timeframe trading signals through specialized analyzers and a scoring mechanism.

## System Architecture

```
┌─────────────────────┐
│   CCXT Candle       │
│   Builder           │
│   (Data Source)     │
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│   Signal Manager    │
│   (Orchestrator)    │
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  Signal Generators  │
├─────────────────────┤
│ • Market Structure  │
│ • Price Level       │
│ • Price Action      │
│ • Indicator         │
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│ Framework Manager   │
│   (Decision Layer)  │
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│ Framework Generators│
│   (BUY/SELL/WAIT)   │
└──────────┬──────────┘
           │
┌──────────▼──────────┐
│  Strategy Manager   │
│  (Future Component) │
└─────────────────────┘
```

## Core Components

### 1. Signal Manager (Main Orchestrator)

```python
@dataclass
class TradingSignal:
    symbol: str
    timeframe: str
    timestamp: int
    signal_type: str  # 'BUY', 'SELL', 'WAIT'
    confidence: float  # 0.0 to 1.0
    components: Dict[str, Any]  # Updated to Any for framework components
    metadata: Dict[str, Any]

class SignalManager:
    def __init__(self, candle_builder: TickerCandleBuilder):
        self.candle_builder = candle_builder
        # Register signal generators (analyzers)
        self.market_structure = MarketStructureAnalyzer()
        self.price_level = PriceLevelAnalyzer()
        self.price_action = PriceActionAnalyzer()
        self.indicator = IndicatorAnalyzer()
        self.framework_manager = FrameworkManager()
        
        # Signal storage
        self.current_signals: Dict[str, Dict[str, TradingSignal]] = {}
        
        # Signal update schedules
        self.update_schedules = {
            '1d': 14400,  # 4 hours
            '4h': 3600,   # 1 hour
            '1h': 1800,   # 30 minutes
            '30m': 300,   # 5 minutes
            '5m': 60,     # 1 minute
            '1m': 10      # 10 seconds
        }
```

### 2. Market Structure Analyzer

Identifies market trends and structural changes.

```python
@dataclass
class MarketStructure:
    main_trend: str  # 'uptrend', 'downtrend', 'sideways', 'undefined'
    trend_strength: float  # 0.0 to 1.0
    break_type: Optional[str]  # 'uptrend_break', 'downtrend_break', 'sideways_break_up', 'sideways_break_down'
    sideways_type: Optional[str]  # 'consolidation', 'accumulation', 'distribution'
    key_levels: List[float]  # Important price levels
    trend_duration: int  # Candles in current trend

class MarketStructureAnalyzer:
    def __init__(self):
        self.swing_high_lookback = 10
        self.swing_low_lookback = 10
        self.trend_confirmation_periods = 5
        
    def analyze(self, candles: List[Candle], timeframe: str) -> MarketStructure:
        """Analyze market structure from candle data"""
        
        # Implementation details as per code...
    
    def get_signal_score(self, structure: MarketStructure, current_price: float) -> float:
        """Convert market structure to signal score (-1.0 to 1.0)"""
        # Implementation details as per code...
```

### 3. Price Level Analyzer

Analyzes support/resistance levels and moving averages.

```python
@dataclass
class PriceLevels:
    support_levels: List[float]
    resistance_levels: List[float]
    ema_20: float
    ema_50: float
    ema_200: float
    sma_20: float
    sma_50: float
    sma_200: float
    fibonacci_levels: Dict[str, float]  # 'fib_23.6', 'fib_38.2', etc.
    level_strength: Dict[float, float]  # Level -> strength score

class PriceLevelAnalyzer:
    def __init__(self):
        self.min_touches = 2  # Minimum touches to confirm level
        self.level_threshold = 0.005  # 0.5% price tolerance
        
    def analyze(self, candles: List[Candle], timeframe: str) -> PriceLevels:
        """Analyze price levels from candle data"""
        
        # Implementation details as per code...
    
    def get_signal_score(self, levels: PriceLevels, current_price: float) -> float:
        """Convert price levels to signal score (-1.0 to 1.0)"""
        # Implementation details as per code...
```

### 4. Price Action Analyzer

Analyzes candlestick patterns and formations.

```python
@dataclass
class PriceAction:
    single_candle_patterns: List[str]
    multi_candle_patterns: List[str]
    pattern_strength: Dict[str, float]
    volume_confirmation: bool
    momentum_shift: Optional[str]

class PriceActionAnalyzer:
    def __init__(self):
        self.pattern_lookback = 5
        self.volume_threshold = 1.2
        
    def analyze(self, candles: List[Candle], timeframe: str) -> PriceAction:
        """Analyze price action from candle data"""
        
        # Implementation details as per code...
    
    def get_signal_score(self, action: PriceAction) -> float:
        """Convert price action to signal score (-1.0 to 1.0)"""
        # Implementation details as per code...
```

### 5. Indicator Analyzer

Technical indicators analysis.

```python
@dataclass
class IndicatorData:
    rsi: float
    rsi_signal: str
    macd_line: float
    macd_signal: float
    macd_histogram: float
    macd_signal_type: str
    volume_ratio: float
    volume_signal: str
    bb_position: float
    bb_squeeze: bool
    stoch_k: float
    stoch_d: float
    stoch_signal: str

class IndicatorAnalyzer:
    def __init__(self):
        self.rsi_period = 14
        self.macd_fast = 12
        self.macd_slow = 26
        self.macd_signal = 9
        self.bb_period = 20
        self.bb_std = 2
        self.volume_period = 20
        self.stoch_period = 14
        self.stoch_smooth_k = 3
        self.stoch_smooth_d = 3
        
    def analyze(self, candles: List[Candle], timeframe: str) -> IndicatorData:
        """Compute indicators from candle data"""
        
        # Implementation details as per code...
    
    def get_signal_score(self, indicators: IndicatorData) -> float:
        """Convert indicators to signal score (-1.0 to 1.0)"""
        # Implementation details as per code...
```

### 6. Framework Manager

Selects trading framework based on market structure and generates context-appropriate signals.

```python
@dataclass
class FrameworkSignal:
    framework_type: str
    signal_type: str  # 'BUY', 'SELL', 'WAIT'
    confidence: float
    entry_type: str  # 'pullback', 'breakout', etc.
    entry_conditions: List[str]
    stop_loss: float
    target_levels: List[float]
    risk_reward_ratio: float
```
## Implemented Frameworks
**Uptrend Pullback Framework**: Evaluates buy signals on pullbacks to support in uptrends.
**Uptrend Breakout Framework**: Evaluates buy signals on breakouts above resistance in uptrends.
**Downtrend Pullback Framework**: Evaluates sell signals on pullbacks to resistance in downtrends.
**Downtrend Breakdown Framework**: Evaluates sell signals on breakdowns below support in downtrends.
**Sideways Range Framework**: Evaluates range-bound trading signals in sideways markets.
**Consolidation Breakout Framework**: Evaluates breakout signals from consolidation patterns.

Each framework has an evaluate_signal method that takes analyzer outputs and returns a FrameworkSignal.

```python
class FrameworkManager:
    def __init__(self):
        self.frameworks: Dict[str, List] = {
            'uptrend': [
                UptrendPullbackFramework(),
                UptrendBreakoutFramework()
            ],
            'downtrend': [
                DowntrendPullbackFramework(),
                DowntrendBreakdownFramework()
            ],
            'sideways': [
                SidewaysRangeFramework()
            ],
            'consolidation': [
                ConsolidationBreakoutFramework()
            ],
            'undefined': []
        }
        
    def generate_signal(self, symbol: str, timeframe: str,
                        market_structure: MarketStructure,
                        price_levels: PriceLevels, 
                        price_action: PriceAction,
                        indicators: IndicatorData,
                        current_price: float) -> TradingSignal:
        """Generate signal using appropriate framework based on market structure"""
        
        # Implementation details as per code...
```

## Signal Update Schedule

```python
class SignalScheduler:
    def __init__(self, signal_manager: SignalManager):
        self.signal_manager = signal_manager
        self.schedules = {
            '1d': {'interval': 14400, 'last_update': 0},  # 4 hours
            '4h': {'interval': 3600, 'last_update': 0},   # 1 hour  
            '1h': {'interval': 1800, 'last_update': 0},   # 30 minutes
            '30m': {'interval': 300, 'last_update': 0},   # 5 minutes
            '5m': {'interval': 60, 'last_update': 0},     # 1 minute
            '1m': {'interval': 10, 'last_update': 0}      # 10 seconds
        }
        
    async def run_signal_updates(self):
        """Run signal updates according to schedule"""
        current_time = time.time()
        
        for timeframe, schedule in self.schedules.items():
            if current_time - schedule['last_update'] >= schedule['interval']:
                await self.signal_manager.update_signals(timeframe)
                schedule['last_update'] = current_time
```

## Integration with CCXT Candle Builder

```python
# Modified SignalManager with Framework Manager integration
class SignalManager:
    # As shown in Core Components...
    
    async def update_signals(self, timeframe: str):
        """Update signals for all symbols in given timeframe"""
        
        # Implementation details as per code...
            
    def get_signal(self, symbol: str, timeframe: str) -> Optional[TradingSignal]:
        """Get current signal for symbol/timeframe"""
        return self.current_signals.get(symbol, {}).get(timeframe)
        
    def get_all_signals(self, symbol: str) -> Dict[str, TradingSignal]:
        """Get all timeframe signals for a symbol"""
        return self.current_signals.get(symbol, {})
```

## Usage Example

```python
async def main():
    # Initialize candle builder
    candle_builder = TickerCandleBuilder('binance')
    await candle_builder.initialize_top_pairs()
    await candle_builder.fetch_initial_ohlcv()
    
    # Initialize signal manager
    signal_manager = SignalManager(candle_builder)
    
    # Initialize scheduler
    scheduler = SignalScheduler(signal_manager)
    
    # Start main loop
    while True:
        # Update candle data
        await candle_builder.fetch_and_update()
        
        # Update signals according to schedule
        await scheduler.run_signal_updates()
        
        # Example: Get signals for BTC
        btc_signals = signal_manager.get_all_signals('BTC/USDT')
        
        for timeframe, signal in btc_signals.items():
            print(f"BTC {timeframe}: {signal.signal_type} "
                  f"(confidence: {signal.confidence:.2f})")
        
        await asyncio.sleep(5)

if __name__ == "__main__":
    asyncio.run(main())
```

## Next Steps

1. **Implementation**: Refine framework logic with backtesting data
2. **Testing**: Create unit tests for each framework and analyzer.
3. **Optimization**: Fine-tune thresholds, scores, and risk parameters through backtesting.
4. **Strategy Manager**: Develop the final decision-making layer for multi-timeframe alignment.
5. **Risk Management**: Integrate position sizing and portfolio-level risk controls.
6. **Performance Monitoring**: Add logging, metrics, and alerting for live performance.

This architecture provides a solid foundation for a comprehensive trading signal system that can be easily extended and optimized.