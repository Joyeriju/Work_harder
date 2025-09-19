# framework_manager.py

import time
from typing import Dict, List
from framework_generators.framework_signal import FrameworkSignal
from signal_generators.market_structure_analyzer import MarketStructure
from signal_generators.price_level_analyzer import PriceLevels
from signal_generators.price_action_analyzer import PriceAction
from signal_generators.indicator_analyzer import IndicatorData
from framework_generators.uptrend_pullback_framework import UptrendPullbackFramework
from framework_generators.uptrend_breakout_framework import UptrendBreakoutFramework
from framework_generators.downtrend_pullback_framework import DowntrendPullbackFramework
from framework_generators.downtrend_breakdown_framework import DowntrendBreakdownFramework
from framework_generators.sideways_range_framework import SidewaysRangeFramework
from framework_generators.consolidation_breakout_framework import ConsolidationBreakoutFramework
from managers.signal_manager import TradingSignal  # Assuming this is defined in signal_manager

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
        
        # Select frameworks based on market structure
        market_type = market_structure.main_trend
        if market_structure.sideways_type == 'consolidation':
            market_type = 'consolidation'
            
        frameworks = self.frameworks.get(market_type, [])
        
        if not frameworks:
            return TradingSignal(
                symbol=symbol,
                timeframe=timeframe,
                timestamp=int(time.time()),
                signal_type='WAIT',
                confidence=0.0,
                components={'framework': 'none'},
                metadata={'reason': 'no_applicable_framework'}
            )
        
        # Evaluate all applicable frameworks
        framework_signals = []
        for framework in frameworks:
            framework_signal = framework.evaluate_signal(
                market_structure, price_levels, price_action, indicators, current_price
            )
            framework_signals.append(framework_signal)
        
        # Select best framework signal (highest confidence)
        best_signal = max(framework_signals, key=lambda x: x.confidence)
        
        return TradingSignal(
            symbol=symbol,
            timeframe=timeframe,
            timestamp=int(time.time()),
            signal_type=best_signal.signal_type,
            confidence=best_signal.confidence,
            components={
                'framework_type': best_signal.framework_type,
                'entry_type': best_signal.entry_type,
                'entry_conditions': best_signal.entry_conditions,
                'risk_reward': best_signal.risk_reward_ratio
            },
            metadata={
                'stop_loss': best_signal.stop_loss,
                'targets': best_signal.target_levels,
                'market_structure': market_structure.main_trend,
                'all_frameworks': [fs.framework_type for fs in framework_signals]
            }
        )