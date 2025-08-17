#!/usr/bin/env python3
"""
Process Control System for Bucket Bot
Provides pause, continue, and shutdown functionality with button controls
"""

import RPi.GPIO as GPIO
import time
import threading
import signal
import sys
import os
from enum import Enum
from typing import Callable, Optional
import logging

class BotState(Enum):
    """Bot operating states"""
    STOPPED = "stopped"
    RUNNING = "running"
    PAUSED = "paused"
    SHUTDOWN = "shutdown"
    ERROR = "error"

class ProcessController:
    """Main process controller for the bucket bot"""
    
    def __init__(self):
        """Initialize the process controller"""
        # GPIO setup
        GPIO.setmode(GPIO.BCM)
        
        # Button pins (adjust these based on your hardware)
        self.PAUSE_BUTTON = 25      # GPIO 25 for pause/continue
        self.SHUTDOWN_BUTTON = 26   # GPIO 26 for system shutdown
        self.START_BUTTON = 23      # GPIO 23 for start (existing)
        self.BUZZER_PIN = 24        # GPIO 24 for buzzer (existing)
        
        # Setup GPIO
        self._setup_gpio()
        
        # State management
        self.current_state = BotState.STOPPED
        self.previous_state = BotState.STOPPED
        self.shutdown_requested = False
        
        # Threading
        self.control_thread = None
        self.stop_control = False
        
        # Callbacks
        self.state_change_callbacks: list[Callable[[BotState, BotState], None]] = []
        self.pause_callbacks: list[Callable[[], None]] = []
        self.continue_callbacks: list[Callable[[], None]] = []
        self.shutdown_callbacks: list[Callable[[], None]] = []
        
        # Logging
        self._setup_logging()
        
        # Signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        # Start control thread
        self._start_control_thread()
        
        self.logger.info("Process Controller initialized")
    
    def _setup_gpio(self):
        """Setup GPIO pins for buttons and buzzer"""
        # Button inputs with pull-up resistors
        GPIO.setup(self.PAUSE_BUTTON, GPIO.IN, pull_up_down=GPIO.PUD_UP)
        GPIO.setup(self.SHUTDOWN_BUTTON, GPIO.IN, pull_up_down=GPIO.PUD_UP)
        GPIO.setup(self.START_BUTTON, GPIO.IN, pull_up_down=GPIO.PUD_UP)
        
        # Buzzer output
        GPIO.setup(self.BUZZER_PIN, GPIO.OUT)
        
        # Setup button event detection
        GPIO.add_event_detect(self.PAUSE_BUTTON, GPIO.FALLING, 
                             callback=self._pause_button_callback, bouncetime=300)
        GPIO.add_event_detect(self.SHUTDOWN_BUTTON, GPIO.FALLING, 
                             callback=self._shutdown_button_callback, bouncetime=300)
        GPIO.add_event_detect(self.START_BUTTON, GPIO.FALLING, 
                             callback=self._start_button_callback, bouncetime=300)
    
    def _setup_logging(self):
        """Setup logging system"""
        self.logger = logging.getLogger('BucketBot_ProcessControl')
        self.logger.setLevel(logging.INFO)
        
        # Create handlers
        if not self.logger.handlers:
            # Console handler
            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            
            # File handler
            file_handler = logging.FileHandler('/var/log/bucketbot_process.log')
            file_handler.setLevel(logging.INFO)
            
            # Formatter
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            console_handler.setFormatter(formatter)
            file_handler.setFormatter(formatter)
            
            # Add handlers
            self.logger.addHandler(console_handler)
            self.logger.addHandler(file_handler)
    
    def _start_control_thread(self):
        """Start the control monitoring thread"""
        self.control_thread = threading.Thread(target=self._control_loop, daemon=True)
        self.control_thread.start()
    
    def _control_loop(self):
        """Main control loop for monitoring buttons and state"""
        while not self.stop_control:
            try:
                # Check for shutdown request
                if self.shutdown_requested:
                    self._perform_shutdown()
                    break
                
                # Monitor button states and perform debouncing
                time.sleep(0.1)
                
            except Exception as e:
                self.logger.error(f"Error in control loop: {e}")
                self._set_state(BotState.ERROR)
    
    def _pause_button_callback(self, channel):
        """Handle pause button press"""
        try:
            if self.current_state == BotState.RUNNING:
                self.pause_bot()
            elif self.current_state == BotState.PAUSED:
                self.continue_bot()
        except Exception as e:
            self.logger.error(f"Error in pause button callback: {e}")
    
    def _shutdown_button_callback(self, channel):
        """Handle shutdown button press"""
        try:
            self.logger.info("Shutdown button pressed")
            self._beep_sequence(3, 0.2)  # 3 beeps to confirm
            time.sleep(0.5)
            self.request_shutdown()
        except Exception as e:
            self.logger.error(f"Error in shutdown button callback: {e}")
    
    def _start_button_callback(self, channel):
        """Handle start button press"""
        try:
            if self.current_state == BotState.STOPPED:
                self.start_bot()
            elif self.current_state == BotState.ERROR:
                self.reset_bot()
        except Exception as e:
            self.logger.error(f"Error in start button callback: {e}")
    
    def _signal_handler(self, signum, frame):
        """Handle system signals (SIGINT, SIGTERM)"""
        self.logger.info(f"Received signal {signum}, initiating shutdown")
        self.request_shutdown()
    
    def _set_state(self, new_state: BotState):
        """Change bot state and notify callbacks"""
        if new_state != self.current_state:
            self.previous_state = self.current_state
            self.current_state = new_state
            
            self.logger.info(f"State changed: {self.previous_state.value} -> {self.current_state.value}")
            
            # Notify state change callbacks
            for callback in self.state_change_callbacks:
                try:
                    callback(self.previous_state, self.current_state)
                except Exception as e:
                    self.logger.error(f"Error in state change callback: {e}")
    
    def _beep_sequence(self, count: int, duration: float = 0.1):
        """Generate a sequence of beeps"""
        for _ in range(count):
            GPIO.output(self.BUZZER_PIN, GPIO.HIGH)
            time.sleep(duration)
            GPIO.output(self.BUZZER_PIN, GPIO.LOW)
            time.sleep(0.1)
    
    def start_bot(self):
        """Start the bot operation"""
        if self.current_state == BotState.STOPPED:
            self.logger.info("Starting bot...")
            self._beep_sequence(2, 0.1)  # 2 short beeps
            self._set_state(BotState.RUNNING)
            return True
        else:
            self.logger.warning(f"Cannot start bot in state: {self.current_state.value}")
            return False
    
    def pause_bot(self):
        """Pause bot operation"""
        if self.current_state == BotState.RUNNING:
            self.logger.info("Pausing bot...")
            self._beep_sequence(1, 0.3)  # 1 long beep
            self._set_state(BotState.PAUSED)
            
            # Notify pause callbacks
            for callback in self.pause_callbacks:
                try:
                    callback()
                except Exception as e:
                    self.logger.error(f"Error in pause callback: {e}")
            
            return True
        else:
            self.logger.warning(f"Cannot pause bot in state: {self.current_state.value}")
            return False
    
    def continue_bot(self):
        """Continue bot operation after pause"""
        if self.current_state == BotState.PAUSED:
            self.logger.info("Continuing bot...")
            self._beep_sequence(2, 0.1)  # 2 short beeps
            self._set_state(BotState.RUNNING)
            
            # Notify continue callbacks
            for callback in self.continue_callbacks:
                try:
                    callback()
                except Exception as e:
                    self.logger.error(f"Error in continue callback: {e}")
            
            return True
        else:
            self.logger.warning(f"Cannot continue bot in state: {self.current_state.value}")
            return False
    
    def stop_bot(self):
        """Stop bot operation"""
        if self.current_state in [BotState.RUNNING, BotState.PAUSED]:
            self.logger.info("Stopping bot...")
            self._beep_sequence(1, 0.1)  # 1 short beep
            self._set_state(BotState.STOPPED)
            return True
        else:
            self.logger.warning(f"Cannot stop bot in state: {self.current_state.value}")
            return False
    
    def reset_bot(self):
        """Reset bot from error state"""
        if self.current_state == BotState.ERROR:
            self.logger.info("Resetting bot...")
            self._beep_sequence(3, 0.1)  # 3 short beeps
            self._set_state(BotState.STOPPED)
            return True
        else:
            self.logger.warning(f"Cannot reset bot in state: {self.current_state.value}")
            return False
    
    def request_shutdown(self):
        """Request system shutdown"""
        self.logger.info("Shutdown requested")
        self._set_state(BotState.SHUTDOWN)
        self.shutdown_requested = True
        
        # Notify shutdown callbacks
        for callback in self.shutdown_callbacks:
            try:
                callback()
            except Exception as e:
                self.logger.error(f"Error in shutdown callback: {e}")
    
    def _perform_shutdown(self):
        """Perform actual system shutdown"""
        self.logger.info("Performing system shutdown...")
        
        # Final beep sequence
        self._beep_sequence(5, 0.1)
        
        # Wait a moment for cleanup
        time.sleep(2)
        
        # Execute shutdown command
        try:
            os.system("sudo shutdown -h now")
        except Exception as e:
            self.logger.error(f"Error during shutdown: {e}")
            # Fallback: just exit
            sys.exit(0)
    
    def get_state(self) -> BotState:
        """Get current bot state"""
        return self.current_state
    
    def is_running(self) -> bool:
        """Check if bot is running"""
        return self.current_state == BotState.RUNNING
    
    def is_paused(self) -> bool:
        """Check if bot is paused"""
        return self.current_state == BotState.PAUSED
    
    def is_stopped(self) -> bool:
        """Check if bot is stopped"""
        return self.current_state == BotState.STOPPED
    
    def add_state_change_callback(self, callback: Callable[[BotState, BotState], None]):
        """Add callback for state changes"""
        self.state_change_callbacks.append(callback)
    
    def add_pause_callback(self, callback: Callable[[], None]):
        """Add callback for pause events"""
        self.pause_callbacks.append(callback)
    
    def add_continue_callback(self, callback: Callable[[], None]):
        """Add callback for continue events"""
        self.continue_callbacks.append(callback)
    
    def add_shutdown_callback(self, callback: Callable[[], None]):
        """Add callback for shutdown events"""
        self.shutdown_callbacks.append(callback)
    
    def cleanup(self):
        """Cleanup resources"""
        self.logger.info("Cleaning up process controller...")
        
        # Stop control thread
        self.stop_control = True
        if self.control_thread and self.control_thread.is_alive():
            self.control_thread.join(timeout=2.0)
        
        # Cleanup GPIO
        GPIO.cleanup()
        
        self.logger.info("Process controller cleanup complete")

# Example usage and testing
if __name__ == "__main__":
    print("Testing Process Controller...")
    
    controller = ProcessController()
    
    try:
        # Test state changes
        print(f"Initial state: {controller.get_state().value}")
        
        # Add some test callbacks
        def on_state_change(old_state, new_state):
            print(f"State changed: {old_state.value} -> {new_state.value}")
        
        def on_pause():
            print("Bot paused!")
        
        def on_continue():
            print("Bot continued!")
        
        def on_shutdown():
            print("Shutdown requested!")
        
        controller.add_state_change_callback(on_state_change)
        controller.add_pause_callback(on_pause)
        controller.add_continue_callback(on_continue)
        controller.add_shutdown_callback(on_shutdown)
        
        print("Process controller running. Press buttons to test:")
        print("- Pause button (GPIO 25): Pause/Continue")
        print("- Shutdown button (GPIO 26): System shutdown")
        print("- Start button (GPIO 23): Start/Reset")
        print("Press Ctrl+C to exit")
        
        # Keep running
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\nExiting...")
    finally:
        controller.cleanup()
