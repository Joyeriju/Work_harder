# uptrend_pullback_framework.py

from typing import List
from framework_generators.framework_signal import FrameworkSignal
from signal_generators.market_structure_analyzer import MarketStructure
from signal_generators.price_level_analyzer import PriceLevels
from signal_generators.price_action_analyzer import PriceAction
from signal_generators.indicator_analyzer import IndicatorData

class UptrendPullbackFramework:
    def evaluate_signal(self, market_structure: MarketStructure, price_levels: PriceLevels, 
                        price_action: PriceAction, indicators: IndicatorData, 
                        current_price: float) -> FrameworkSignal:
        conditions = []
        score = 0.0
        
        # Check uptrend confirmation
        if market_structure.main_trend != 'uptrend' or market_structure.trend_strength < 0.3:
            return FrameworkSignal(
                framework_type='uptrend_pullback',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='pullback',
                entry_conditions=['insufficient_uptrend'],
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        # Find nearest support
        supports = [lvl for lvl in price_levels.support_levels if lvl < current_price]
        if not supports:
            conditions.append('no_support')
            return FrameworkSignal(
                framework_type='uptrend_pullback',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='breakdown',
                entry_conditions=conditions,
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        nearest_support = max(supports)
        distance_to_support = (current_price - nearest_support) / current_price
                
        # Initialize default values
        signal_type = 'WAIT'
        confidence = 0.0
        stop_loss = 0.0
        target_levels = []
        rr_ratio = 0.0
        
        if distance_to_support < 0.02:  # Within 2% of support
            conditions.append('near_support')
            score += 0.3
            
            # Check bullish price action
            bullish_pa = set(price_action.single_candle_patterns + price_action.multi_candle_patterns) & set(['hammer', 'bullish_engulfing', 'three_white_soldiers', 'inverted_hammer'])
            if bullish_pa:
                conditions.append(f'bullish_pa: {list(bullish_pa)}')
                score += 0.2
                
            # Check oversold indicators
            if indicators.rsi_signal == 'oversold' or indicators.stoch_signal == 'oversold':
                conditions.append('oversold_indicators')
                score += 0.2
                
            # Volume confirmation
            if price_action.volume_confirmation:
                conditions.append('volume_confirmation')
                score += 0.1
                
            # MA support
            if price_levels.ema_20 > 0 and current_price > price_levels.ema_20 * 0.99:
                conditions.append('near_ema20')
                score += 0.1
        
        if score >= 0.5:
            signal_type = 'BUY'
            confidence = min(1.0, score)
            
            # Risk management
            stop_loss = nearest_support * 0.99  # 1% below support
            risk = current_price - stop_loss
            
            # Targets: next resistance or fib levels
            resistances = [lvl for lvl in price_levels.resistance_levels if lvl > current_price]
            target1 = min(resistances) if resistances else current_price * 1.02
            target2 = price_levels.fibonacci_levels.get('fib_61.8', current_price * 1.03)
            target_levels = [target1, target2]
            
            rr_ratio = (target1 - current_price) / risk if risk > 0 else 0.0
        
        return FrameworkSignal(
            framework_type='uptrend_pullback',
            signal_type=signal_type,
            confidence=confidence,
            entry_type='pullback',
            entry_conditions=conditions,
            stop_loss=stop_loss,
            target_levels=target_levels,
            risk_reward_ratio=rr_ratio
        )