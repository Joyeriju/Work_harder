#!/usr/bin/env python3
# main.py - Trading Bot Main Application

import asyncio
import time
import os
import sys
import logging
from datetime import datetime
from typing import Dict, Optional
import signal as signal_module

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from api_managers.ccxt_candle_builder import TickerCandleBuilder
from managers.signal_manager import SignalManager, TradingSignal


class SignalScheduler:
    """Manages signal update scheduling for different timeframes"""
    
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
        self.running = True
        
    async def run_signal_updates(self):
        """Run signal updates according to schedule"""
        current_time = time.time()
        
        for timeframe, schedule in self.schedules.items():
            if current_time - schedule['last_update'] >= schedule['interval']:
                try:
                    await self.signal_manager.update_signals(timeframe)
                    schedule['last_update'] = current_time
                    logging.info(f"✓ Updated {timeframe} signals at {datetime.now().strftime('%H:%M:%S')}")
                except Exception as e:
                    logging.info(f"✗ Failed to update {timeframe} signals: {e}")
    
    def stop(self):
        """Stop the scheduler"""
        self.running = False


# Configure file logger for debug logs (trading_bot.log)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s: %(message)s'
)
file_handler = logging.FileHandler('trading_bot.log')
file_handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s: %(message)s'))
logging.getLogger('').handlers = [file_handler]  # Replace default handlers with file only

# Configure display logger for console output
display_logger = logging.getLogger('display')
display_logger.handlers = []  # Clear any existing handlers
display_handler = logging.StreamHandler()  # Console output
display_handler.setFormatter(logging.Formatter('%(message)s'))  # No timestamp for clean display
display_logger.addHandler(display_handler)
display_logger.setLevel(logging.INFO)

class TradingBotDisplay:
    def __init__(self):
        self.last_display_time = 0
        self.display_interval = 10  # Update every 10 seconds
        
    def format_signal(self, signal: TradingSignal) -> str:
        """Format signal for display"""
        if not signal:
            return "NO SIGNAL"
            
        signal_emoji = {
            'BUY': '🟢',
            'SELL': '🔴', 
            'WAIT': '⏸️'
        }
        
        confidence_bar = self.get_confidence_bar(signal.confidence)
        
        return (f"{signal_emoji.get(signal.signal_type, '⚪')} "
                f"{signal.signal_type:4} | "
                f"Conf: {signal.confidence:.2f} {confidence_bar} | "
                f"Framework: {signal.components.get('framework_type', 'N/A'):20}")
    
    def get_confidence_bar(self, confidence: float) -> str:
        """Generate confidence bar visualization"""
        bar_length = 10
        filled_length = int(bar_length * confidence)
        bar = '█' * filled_length + '░' * (bar_length - filled_length)
        return f"[{bar}]"
    
    def display_signals(self, symbol: str, signals: Dict[str, TradingSignal]):
        """Display signals for a symbol"""
        current_time = time.time()
        
        if current_time - self.last_display_time < self.display_interval:
            return
            
        try:
            # Add blank lines for separation
            display_logger.info("\n" + "=" * 80)
            display_logger.info(f"🚀 TRADING BOT SIGNALS - {symbol}")
            display_logger.info(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            display_logger.info("=" * 80)
            
            for timeframe in ['1d', '4h', '1h', '30m', '5m', '1m']:
                signal = signals.get(timeframe)
                if not signal:
                    display_logger.info(f" {timeframe:3} | ⏳ Loading...")
                else:
                    display_logger.info(f" {timeframe:3} | {self.format_signal(signal)}")
                    display_logger.info(f"     └─ Updated: {datetime.fromtimestamp(signal.timestamp).strftime('%H:%M:%S')}")
            
            display_logger.info("=" * 80)
            display_logger.info("📊 Market Structure Summary")
            display_logger.info("=" * 80)
            
            for timeframe in ['4h', '1h']:
                signal = signals.get(timeframe)
                if signal and 'market_structure' in signal.metadata:
                    display_logger.info(f" {timeframe:3} | Market: {signal.metadata['market_structure'].upper()}")
            
            display_logger.info("Press Ctrl+C to stop...")
            display_logger.info("=" * 80 + "\n")
            
            self.last_display_time = current_time
        except Exception as e:
            logging.error(f"Display error: {e}")

class TradingBotApp:
    """Main trading bot application"""
    
    def __init__(self):
        self.candle_builder = None
        self.signal_manager = None
        self.scheduler = None
        self.display = TradingBotDisplay()
        self.running = False
        self.target_symbol = 'BTC/USDT'
        
    async def initialize(self):
        """Initialize all components"""
        logging.info("🔧 Initializing Trading Bot...")
        
        # Initialize candle builder
        logging.info("📈 Setting up CCXT candle builder...")
        self.candle_builder = TickerCandleBuilder('binance')
        
        # Initialize top trading pairs
        logging.info("🔍 Fetching top trading pairs...")
        await self.candle_builder.initialize_top_pairs()
        
        # Fetch initial OHLCV data
        logging.info("📊 Loading initial candle data...")
        await self.candle_builder.fetch_initial_ohlcv()
        
        # Initialize signal manager
        logging.info("🧠 Setting up signal manager...")
        self.signal_manager = SignalManager(self.candle_builder)
        
        # Initialize scheduler
        logging.info("⏰ Setting up signal scheduler...")
        self.scheduler = SignalScheduler(self.signal_manager)
        
        logging.info("✅ Initialization complete!")
        logging.info(f"🎯 Tracking symbol: {self.target_symbol}")
        
        # Ensure our target symbol is being tracked
        if self.target_symbol not in self.candle_builder.symbols:
            logging.info(f"⚠️  Warning: {self.target_symbol} not in top pairs, adding manually...")
            self.candle_builder.symbols.append(self.target_symbol)
        
        return True
    
    async def run_candle_updates(self):
        """Continuous candle data updates"""
        while self.running:
            try:
                start_time = time.time()
                
                # Update candle data
                await self.candle_builder.fetch_and_update()
                
                # Rate limiting
                elapsed = time.time() - start_time
                sleep_time = max(0, 10.0 - elapsed)  # 10 second intervals
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
                    
            except Exception as e:
                logging.info(f"❌ Candle update error: {e}")
                await asyncio.sleep(10)  # Wait before retrying
    
    async def run_signal_updates(self):
        """Continuous signal updates"""
        while self.running:
            try:
                await self.scheduler.run_signal_updates()
                await asyncio.sleep(5)  # Check every 5 seconds
                
            except Exception as e:
                logging.info(f"❌ Signal update error: {e}")
                await asyncio.sleep(5)
    
    async def run_display_updates(self):
        """Continuous display updates"""
        while self.running:
            try:
                # Get signals for target symbol
                signals = self.signal_manager.get_all_signals(self.target_symbol)
                
                # Display signals
                self.display.display_signals(self.target_symbol, signals)
                
                await asyncio.sleep(5)  # Update display every 5 seconds
                
            except Exception as e:
                logging.info(f"❌ Display error: {e}")
                await asyncio.sleep(5)
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        def signal_handler(signum, frame):
            logging.info(f"\n🛑 Received signal {signum}, shutting down gracefully...")
            self.running = False
            if self.scheduler:
                self.scheduler.stop()
                
        signal_module.signal(signal_module.SIGINT, signal_handler)
        signal_module.signal(signal_module.SIGTERM, signal_handler)
    
    async def run(self):
        """Main application loop"""
        self.setup_signal_handlers()
        
        try:
            # Initialize components
            await self.initialize()
            
            self.running = True
            
            logging.info("🚀 Starting Trading Bot...")
            logging.info("=" * 50)
            
            # Run all components concurrently
            await asyncio.gather(
                self.run_candle_updates(),
                self.run_signal_updates(), 
                self.run_display_updates(),
                return_exceptions=True
            )
            
        except KeyboardInterrupt:
            logging.info("\n🛑 Keyboard interrupt received")
        except Exception as e:
            logging.info(f"❌ Application error: {e}")
        finally:
            await self.shutdown()
    
    async def shutdown(self):
        """Graceful shutdown"""
        logging.info("🔄 Shutting down Trading Bot...")
        self.running = False
        
        if self.scheduler:
            self.scheduler.stop()
        
        logging.info("✅ Trading Bot stopped successfully!")


async def main():
    """Main entry point"""
    print("🤖 Trading Bot Starting...")  # Initial startup message to console
    app = TradingBotApp()
    await app.run()


if __name__ == "__main__":
    # Set event loop policy for Windows compatibility
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("\n👋 Goodbye!")
    except Exception as e:
        logging.info(f"❌ Fatal error: {e}")
        sys.exit(1)