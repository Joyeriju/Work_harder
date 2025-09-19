# signal_manager.py (FIXED - removed circular import)

import time
import logging
from dataclasses import dataclass
from typing import Dict, Optional, Any

from api_managers.ccxt_candle_builder import TickerCandleBuilder, OHLCVResponse, Candle
from signal_generators.market_structure_analyzer import MarketStructureAnalyzer, MarketStructure
from signal_generators.price_level_analyzer import PriceLevelAnalyzer, PriceLevels
from signal_generators.price_action_analyzer import PriceActionAnalyzer, PriceAction
from signal_generators.indicator_analyzer import IndicatorAnalyzer, IndicatorData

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
        
        # Import framework manager here to avoid circular import
        from managers.framework_manager import FrameworkManager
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
        
    async def update_signals(self, timeframe: str):
        """Update signals for all symbols in given timeframe"""
        
        for symbol in self.candle_builder.symbols:
            # Get OHLCV data
            ohlcv_response = self.candle_builder.get_ohlcv(
                symbol, timeframe, limit=200, include_active=True
            )
            
            if len(ohlcv_response.candles) < 200:
                logging.info(f"Skipping {symbol} {timeframe}: Only {len(ohlcv_response.candles)} candles (<200)")
                continue
                
            candles = ohlcv_response.candles
            current_price = candles[-1].close
            logging.info(f"Analyzing {symbol} {timeframe} with {len(candles)} candles")  # Add logging
            
            # Run all analyzers
            market_structure = self.market_structure.analyze(candles, timeframe)
            price_levels = self.price_level.analyze(candles, timeframe)
            price_action = self.price_action.analyze(candles, timeframe)
            indicators = self.indicator.analyze(candles, timeframe)
            
            # Generate signal using framework manager
            signal = self.framework_manager.generate_signal(
                symbol, timeframe, market_structure, price_levels, 
                price_action, indicators, current_price
            )
            
            # Store
            if symbol not in self.current_signals:
                self.current_signals[symbol] = {}
            self.current_signals[symbol][timeframe] = signal
    
    def get_signal(self, symbol: str, timeframe: str) -> Optional[TradingSignal]:
        return self.current_signals.get(symbol, {}).get(timeframe)
        
    def get_all_signals(self, symbol: str) -> Dict[str, TradingSignal]:
        return self.current_signals.get(symbol, {})