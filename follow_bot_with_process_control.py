#!/usr/bin/env python3
"""
Bucket Bot Follow Bot with Process Control
Integrates LIDAR, tracking algorithm, and process control system
"""

import RPi.GPIO as GPIO
import cv2
import time
import numpy as np
import os
import sys
import threading

# Import our modules
from lidar_wrapper import LidarLiteV3
from tracking_algorithm import ImprovedTrackingAlgorithm, MovementCommand, TrackingState
from process_control import ProcessController, BotState

class BucketBotWithProcessControl:
    """Main bucket bot class with integrated process control"""
    
    def __init__(self):
        """Initialize the bucket bot with process control"""
        # Initialize process controller first
        self.process_controller = ProcessController()
        
        # GPIO setup for motors (separate from process controller)
        self._setup_motors()
        
        # Camera setup
        self._setup_camera()
        
        # Initialize LIDAR sensor
        self._setup_lidar()
        
        # Initialize tracking algorithm
        self._setup_tracking()
        
        # Bot state
        self.tracking_active = False
        self.current_distance = float('inf')
        
        # Setup process control callbacks
        self._setup_process_callbacks()
        
        # Main control thread
        self.main_thread = None
        self.stop_main = False
        
        print("Bucket Bot with Process Control Initialized")
        print("Press START button to begin training mode")
        print("Press PAUSE button to pause/continue")
        print("Press SHUTDOWN button to shutdown system")
    
    def _setup_motors(self):
        """Setup motor control GPIO pins"""
        # Motor pins (separate from process controller)
        self.MOTOR_LEFT = 17   # Left motor
        self.MOTOR_RIGHT = 18  # Right motor
        self.PWM_LEFT = 27     # PWM for left motor
        self.PWM_RIGHT = 22    # PWM for right motor
        
        # Motor GPIO setup
        GPIO.setup(self.MOTOR_LEFT, GPIO.OUT)
        GPIO.setup(self.MOTOR_RIGHT, GPIO.OUT)
        GPIO.setup(self.PWM_LEFT, GPIO.OUT)
        GPIO.setup(self.PWM_RIGHT, GPIO.OUT)
        
        # PWM setup
        self.pwm_left = GPIO.PWM(self.PWM_LEFT, 100)   # 100 Hz PWM
        self.pwm_right = GPIO.PWM(self.PWM_RIGHT, 100)
        self.pwm_left.start(0)
        self.pwm_right.start(0)
    
    def _setup_camera(self):
        """Setup camera capture"""
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            print("Error: Cannot open camera")
            sys.exit(1)
        
        # Get camera properties
        self.frame_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.frame_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        print(f"Camera initialized: {self.frame_width}x{self.frame_height}")
    
    def _setup_lidar(self):
        """Setup LIDAR sensor"""
        self.lidar = LidarLiteV3(bus_number=1)
        if not self.lidar.connected:
            print("Warning: LIDAR sensor not connected. Using fallback distance.")
            self.lidar = None
        else:
            print("LIDAR sensor connected successfully")
    
    def _setup_tracking(self):
        """Setup tracking algorithm"""
        self.tracking_algorithm = ImprovedTrackingAlgorithm(self.frame_width, self.frame_height)
        print("Tracking algorithm initialized")
    
    def _setup_process_callbacks(self):
        """Setup callbacks for process control events"""
        # State change callback
        self.process_controller.add_state_change_callback(self._on_state_change)
        
        # Pause callback
        self.process_controller.add_pause_callback(self._on_pause)
        
        # Continue callback
        self.process_controller.add_continue_callback(self._on_continue)
        
        # Shutdown callback
        self.process_controller.add_shutdown_callback(self._on_shutdown)
    
    def _on_state_change(self, old_state: BotState, new_state: BotState):
        """Handle state changes"""
        print(f"Bot state changed: {old_state.value} -> {new_state.value}")
        
        if new_state == BotState.RUNNING:
            if not self.tracking_active:
                self._start_tracking_mode()
        elif new_state == BotState.PAUSED:
            self._pause_tracking()
        elif new_state == BotState.STOPPED:
            self._stop_tracking()
        elif new_state == BotState.SHUTDOWN:
            self._prepare_shutdown()
    
    def _on_pause(self):
        """Handle pause event"""
        print("Bot paused - stopping all movement")
        self._stop_motors()
    
    def _on_continue(self):
        """Handle continue event"""
        print("Bot continued - resuming tracking")
        if self.tracking_active:
            self._resume_tracking()
    
    def _on_shutdown(self):
        """Handle shutdown event"""
        print("Shutdown requested - cleaning up")
        self._prepare_shutdown()
    
    def _start_tracking_mode(self):
        """Start the tracking mode with countdown"""
        print("Starting tracking mode...")
        
        # Countdown sequence
        for i in range(3, 0, -1):
            print(f"Countdown: {i}")
            self._beep_sequence(1, 0.2)
            time.sleep(0.8)
        
        print("Activating recognition mode")
        self.tracking_active = True
        
        # Reset tracking algorithm
        self.tracking_algorithm.reset()
        
        # Start LIDAR continuous measurement if available
        if self.lidar and self.lidar.connected:
            def distance_callback(distance):
                self.current_distance = distance
            
            self.lidar.start_continuous_measurement(distance_callback, 0.1)
            print("LIDAR continuous measurement started")
    
    def _pause_tracking(self):
        """Pause tracking operations"""
        self.tracking_active = False
        self._stop_motors()
        print("Tracking paused")
    
    def _resume_tracking(self):
        """Resume tracking operations"""
        self.tracking_active = True
        print("Tracking resumed")
    
    def _stop_tracking(self):
        """Stop tracking operations"""
        self.tracking_active = False
        self._stop_motors()
        print("Tracking stopped")
    
    def _prepare_shutdown(self):
        """Prepare for system shutdown"""
        print("Preparing for shutdown...")
        
        # Stop main thread
        self.stop_main = True
        
        # Stop motors
        self._stop_motors()
        
        # Stop LIDAR if running
        if self.lidar and self.lidar.connected:
            self.lidar.stop_continuous_measurement()
        
        # Stop tracking
        self.tracking_active = False
    
    def _beep_sequence(self, count: int, duration: float = 0.1):
        """Generate beep sequence using process controller"""
        # Use the process controller's buzzer
        for _ in range(count):
            GPIO.output(self.process_controller.BUZZER_PIN, GPIO.HIGH)
            time.sleep(duration)
            GPIO.output(self.process_controller.BUZZER_PIN, GPIO.LOW)
            time.sleep(0.1)
    
    def _stop_motors(self):
        """Stop all motors"""
        GPIO.output(self.MOTOR_LEFT, GPIO.LOW)
        GPIO.output(self.MOTOR_RIGHT, GPIO.LOW)
        self.pwm_left.ChangeDutyCycle(0)
        self.pwm_right.ChangeDutyCycle(0)
    
    def _move_forward(self, speed: int = 50):
        """Move bot forward"""
        GPIO.output(self.MOTOR_LEFT, GPIO.HIGH)
        GPIO.output(self.MOTOR_RIGHT, GPIO.HIGH)
        self.pwm_left.ChangeDutyCycle(speed)
        self.pwm_right.ChangeDutyCycle(speed)
    
    def _move_backward(self, speed: int = 50):
        """Move bot backward"""
        GPIO.output(self.MOTOR_LEFT, GPIO.LOW)
        GPIO.output(self.MOTOR_RIGHT, GPIO.LOW)
        self.pwm_left.ChangeDutyCycle(speed)
        self.pwm_right.ChangeDutyCycle(speed)
    
    def _turn_left(self, speed: int = 50):
        """Turn bot left"""
        GPIO.output(self.MOTOR_LEFT, GPIO.LOW)
        GPIO.output(self.MOTOR_RIGHT, GPIO.HIGH)
        self.pwm_left.ChangeDutyCycle(0)
        self.pwm_right.ChangeDutyCycle(speed)
    
    def _turn_right(self, speed: int = 50):
        """Turn bot right"""
        GPIO.output(self.MOTOR_LEFT, GPIO.HIGH)
        GPIO.output(self.MOTOR_RIGHT, GPIO.LOW)
        self.pwm_left.ChangeDutyCycle(speed)
        self.pwm_right.ChangeDutyCycle(0)
    
    def _move_forward_left(self, speed: int = 50):
        """Move forward while turning slightly left"""
        GPIO.output(self.MOTOR_LEFT, GPIO.HIGH)
        GPIO.output(self.MOTOR_RIGHT, GPIO.HIGH)
        self.pwm_left.ChangeDutyCycle(speed * 0.7)
        self.pwm_right.ChangeDutyCycle(speed)
    
    def _move_forward_right(self, speed: int = 50):
        """Move forward while turning slightly right"""
        GPIO.output(self.MOTOR_LEFT, GPIO.HIGH)
        GPIO.output(self.MOTOR_RIGHT, GPIO.HIGH)
        self.pwm_left.ChangeDutyCycle(speed)
        self.pwm_right.ChangeDutyCycle(speed * 0.7)
    
    def _execute_movement(self, command: MovementCommand, speed: int = 50):
        """Execute movement command"""
        if command == MovementCommand.STOP:
            self._stop_motors()
        elif command == MovementCommand.FORWARD:
            self._move_forward(speed)
        elif command == MovementCommand.BACKWARD:
            self._move_backward(speed)
        elif command == MovementCommand.TURN_LEFT:
            self._turn_left(speed)
        elif command == MovementCommand.TURN_RIGHT:
            self._turn_right(speed)
        elif command == MovementCommand.FORWARD_LEFT:
            self._move_forward_left(speed)
        elif command == MovementCommand.FORWARD_RIGHT:
            self._move_forward_right(speed)
    
    def _get_lidar_distance(self) -> float:
        """Get current LIDAR distance"""
        if self.lidar and self.lidar.connected:
            return self.lidar.get_current_distance()
        else:
            return 2.0  # Fallback distance
    
    def _draw_debug_info(self, frame: np.ndarray, debug_info: dict):
        """Draw debug information on frame"""
        # Create debug overlay
        overlay = frame.copy()
        
        # Draw status box
        cv2.rectangle(overlay, (10, 10), (350, 180), (0, 0, 0), -1)
        cv2.rectangle(overlay, (10, 10), (350, 180), (255, 255, 255), 2)
        
        # Add text
        y_offset = 35
        cv2.putText(overlay, f"Bot State: {self.process_controller.get_state().value}", 
                    (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        y_offset += 25
        cv2.putText(overlay, f"Tracking: {'Active' if self.tracking_active else 'Inactive'}", 
                    (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        y_offset += 25
        cv2.putText(overlay, f"State: {debug_info['state']}", 
                    (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        y_offset += 25
        cv2.putText(overlay, f"Person: {'Yes' if debug_info['person_detected'] else 'No'}", 
                    (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        y_offset += 25
        cv2.putText(overlay, f"Distance: {debug_info['lidar_distance']:.2f}m", 
                    (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        y_offset += 25
        cv2.putText(overlay, f"Confidence: {debug_info['person_confidence']:.2f}", 
                    (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Apply transparency
        alpha = 0.7
        frame = cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0)
        
        return frame
    
    def start(self):
        """Start the main bot operation"""
        print("Starting bucket bot main loop...")
        
        # Start main thread
        self.main_thread = threading.Thread(target=self._main_loop, daemon=True)
        self.main_thread.start()
        
        # Wait for main thread to complete
        try:
            while self.main_thread.is_alive() and not self.stop_main:
                time.sleep(0.1)
        except KeyboardInterrupt:
            print("\nKeyboard interrupt received")
            self.stop_main = True
        
        print("Main loop stopped")
    
    def _main_loop(self):
        """Main bot operation loop"""
        print("Main loop started")
        
        try:
            while not self.stop_main:
                # Check if we should be running
                if not self.process_controller.is_running():
                    time.sleep(0.1)
                    continue
                
                # Get LIDAR distance
                self.current_distance = self._get_lidar_distance()
                
                # Capture camera frame
                ret, frame = self.cap.read()
                if not ret:
                    print("Error: Cannot read camera frame")
                    continue
                
                if self.tracking_active and self.process_controller.is_running():
                    # Process frame with tracking algorithm
                    command, debug_info = self.tracking_algorithm.process_frame(frame, self.current_distance)
                    
                    # Execute movement command
                    self._execute_movement(command, speed=50)
                    
                    # Draw debug information
                    frame = self._draw_debug_info(frame, debug_info)
                    
                    # Print status
                    print(f"State: {debug_info['state']}, Command: {command.value}, "
                          f"Distance: {self.current_distance:.2f}m, Confidence: {debug_info['person_confidence']:.2f}")
                else:
                    # Not tracking - show status
                    if self.process_controller.is_paused():
                        cv2.putText(frame, "PAUSED - Press PAUSE to continue", (50, self.frame_height//2), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
                    elif self.process_controller.is_stopped():
                        cv2.putText(frame, "Press START to begin training", (50, self.frame_height//2), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                    else:
                        cv2.putText(frame, "Waiting for start...", (50, self.frame_height//2), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)
                
                # Display frame
                cv2.imshow('Bucket Bot with Process Control', frame)
                
                # Check for quit command
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                
                # Control loop rate
                time.sleep(0.05)  # 20 FPS
                
        except Exception as e:
            print(f"Error in main loop: {e}")
            self.process_controller._set_state(BotState.ERROR)
        finally:
            cv2.destroyAllWindows()
    
    def cleanup(self):
        """Cleanup all resources"""
        print("Cleaning up bucket bot...")
        
        # Stop main loop
        self.stop_main = True
        
        # Stop motors
        self._stop_motors()
        
        # Stop PWM
        self.pwm_left.stop()
        self.pwm_right.stop()
        
        # Stop LIDAR
        if self.lidar:
            self.lidar.close()
        
        # Cleanup tracking algorithm
        self.tracking_algorithm.cleanup()
        
        # Release camera
        self.cap.release()
        
        # Cleanup process controller
        self.process_controller.cleanup()
        
        print("Cleanup complete")

def main():
    """Main function"""
    print("Starting Bucket Bot with Process Control...")
    
    bot = None
    try:
        bot = BucketBotWithProcessControl()
        bot.start()
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        if bot:
            bot.cleanup()
        print("Bucket Bot shutdown complete")

if __name__ == "__main__":
    main()
