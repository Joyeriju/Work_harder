# framework_signal.py

from dataclasses import dataclass
from typing import List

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