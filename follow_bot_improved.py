#!/usr/bin/env python3
"""
Improved Bucket Bot Follow Bot
Integrates direct LIDAR communication and enhanced tracking algorithm
"""

import RPi.GPIO as GPIO
import cv2
import time
import numpy as np
import os
import sys

# Import our improved modules
from lidar_wrapper import LidarLiteV3
from tracking_algorithm import ImprovedTrackingAlgorithm, MovementCommand, TrackingState

# GPIO setup
GPIO.setmode(GPIO.BCM)
MOTOR_LEFT = 17   # Left motor
MOTOR_RIGHT = 18  # Right motor
PWM_LEFT = 27     # PWM for left motor
PWM_RIGHT = 22    # PWM for right motor
BUTTON_PIN = 23   # Push-button for training
BUZZER_PIN = 24   # Piezo buzzer for beeps

# GPIO initialization
GPIO.setup(MOTOR_LEFT, GPIO.OUT)
GPIO.setup(MOTOR_RIGHT, GPIO.OUT)
GPIO.setup(PWM_LEFT, GPIO.OUT)
GPIO.setup(PWM_RIGHT, GPIO.OUT)
GPIO.setup(BUTTON_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(BUZZER_PIN, GPIO.OUT)

# PWM setup
pwm_left = GPIO.PWM(PWM_LEFT, 100)   # 100 Hz PWM
pwm_right = GPIO.PWM(PWM_RIGHT, 100)
pwm_buzzer = GPIO.PWM(BUZZER_PIN, 1000)  # 1 kHz for buzzer
pwm_left.start(0)
pwm_right.start(0)
pwm_buzzer.start(0)

# Camera setup
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("Error: Cannot open camera")
    exit()

# Get camera properties for tracking algorithm
frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
print(f"Camera initialized: {frame_width}x{frame_height}")

# Initialize LIDAR sensor
lidar = LidarLiteV3(bus_number=1)  # Usually bus 1 on Raspberry Pi
if not lidar.connected:
    print("Warning: LIDAR sensor not connected. Using fallback distance.")
    lidar = None

# Initialize tracking algorithm
tracking_algorithm = ImprovedTrackingAlgorithm(frame_width, frame_height)

# Tracking state
tracking_active = False
current_distance = float('inf')

def beep():
    """Generate a beep sound"""
    pwm_buzzer.ChangeDutyCycle(50)  # 50% duty cycle for beep
    time.sleep(0.1)
    pwm_buzzer.ChangeDutyCycle(0)   # Stop beep

def beep_sequence(count: int, duration: float = 0.1):
    """Generate a sequence of beeps
    
    Args:
        count: Number of beeps
        duration: Duration of each beep in seconds
    """
    for _ in range(count):
        beep()
        time.sleep(duration)

def move_forward(speed: int = 50):
    """Move bot forward
    
    Args:
        speed: PWM duty cycle (0-100)
    """
    GPIO.output(MOTOR_LEFT, GPIO.HIGH)
    GPIO.output(MOTOR_RIGHT, GPIO.HIGH)
    pwm_left.ChangeDutyCycle(speed)
    pwm_right.ChangeDutyCycle(speed)

def move_backward(speed: int = 50):
    """Move bot backward
    
    Args:
        speed: PWM duty cycle (0-100)
    """
    GPIO.output(MOTOR_LEFT, GPIO.LOW)
    GPIO.output(MOTOR_RIGHT, GPIO.LOW)
    pwm_left.ChangeDutyCycle(speed)
    pwm_right.ChangeDutyCycle(speed)

def turn_left(speed: int = 50):
    """Turn bot left
    
    Args:
        speed: PWM duty cycle (0-100)
    """
    GPIO.output(MOTOR_LEFT, GPIO.LOW)
    GPIO.output(MOTOR_RIGHT, GPIO.HIGH)
    pwm_left.ChangeDutyCycle(0)
    pwm_right.ChangeDutyCycle(speed)

def turn_right(speed: int = 50):
    """Turn bot right
    
    Args:
        speed: PWM duty cycle (0-100)
    """
    GPIO.output(MOTOR_LEFT, GPIO.HIGH)
    GPIO.output(MOTOR_RIGHT, GPIO.LOW)
    pwm_left.ChangeDutyCycle(speed)
    pwm_right.ChangeDutyCycle(0)

def move_forward_left(speed: int = 50):
    """Move forward while turning slightly left
    
    Args:
        speed: PWM duty cycle (0-100)
    """
    GPIO.output(MOTOR_LEFT, GPIO.HIGH)
    GPIO.output(MOTOR_RIGHT, GPIO.HIGH)
    pwm_left.ChangeDutyCycle(speed * 0.7)  # Left motor slower
    pwm_right.ChangeDutyCycle(speed)

def move_forward_right(speed: int = 50):
    """Move forward while turning slightly right
    
    Args:
        speed: PWM duty cycle (0-100)
    """
    GPIO.output(MOTOR_LEFT, GPIO.HIGH)
    GPIO.output(MOTOR_RIGHT, GPIO.HIGH)
    pwm_left.ChangeDutyCycle(speed)
    pwm_right.ChangeDutyCycle(speed * 0.7)  # Right motor slower

def stop():
    """Stop all motors"""
    GPIO.output(MOTOR_LEFT, GPIO.LOW)
    GPIO.output(MOTOR_RIGHT, GPIO.LOW)
    pwm_left.ChangeDutyCycle(0)
    pwm_right.ChangeDutyCycle(0)

def execute_movement(command: MovementCommand, speed: int = 50):
    """Execute movement command
    
    Args:
        command: Movement command from tracking algorithm
        speed: Base speed for movement
    """
    if command == MovementCommand.STOP:
        stop()
    elif command == MovementCommand.FORWARD:
        move_forward(speed)
    elif command == MovementCommand.BACKWARD:
        move_backward(speed)
    elif command == MovementCommand.TURN_LEFT:
        turn_left(speed)
    elif command == MovementCommand.TURN_RIGHT:
        turn_right(speed)
    elif command == MovementCommand.FORWARD_LEFT:
        move_forward_left(speed)
    elif command == MovementCommand.FORWARD_RIGHT:
        move_forward_right(speed)

def button_callback(channel):
    """Button press callback - starts training mode"""
    global tracking_active
    print("Button pressed, starting training mode")
    
    # Countdown sequence
    for i in range(3, 0, -1):
        print(f"Countdown: {i}")
        beep_sequence(1, 0.2)
        time.sleep(0.8)
    
    print("Activating recognition mode")
    tracking_active = True
    
    # Reset tracking algorithm
    tracking_algorithm.reset()
    
    # Start LIDAR continuous measurement if available
    if lidar and lidar.connected:
        def distance_callback(distance):
            global current_distance
            current_distance = distance
        
        lidar.start_continuous_measurement(distance_callback, 0.1)
        print("LIDAR continuous measurement started")

def get_lidar_distance() -> float:
    """Get current LIDAR distance
    
    Returns:
        Distance in meters, or fallback value if LIDAR unavailable
    """
    if lidar and lidar.connected:
        return lidar.get_current_distance()
    else:
        # Fallback: simulate distance based on person size in frame
        # This is a simple fallback when LIDAR is not available
        return 2.0  # Default safe distance

def draw_debug_info(frame: np.ndarray, debug_info: dict):
    """Draw debug information on frame
    
    Args:
        frame: Camera frame to draw on
        debug_info: Debug information from tracking algorithm
    """
    # Create debug overlay
    overlay = frame.copy()
    
    # Draw status box
    cv2.rectangle(overlay, (10, 10), (300, 150), (0, 0, 0), -1)
    cv2.rectangle(overlay, (10, 10), (300, 150), (255, 255, 255), 2)
    
    # Add text
    y_offset = 35
    cv2.putText(overlay, f"State: {debug_info['state']}", (20, y_offset), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    y_offset += 25
    cv2.putText(overlay, f"Person: {'Yes' if debug_info['person_detected'] else 'No'}", 
                (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    y_offset += 25
    cv2.putText(overlay, f"Distance: {debug_info['lidar_distance']:.2f}m", 
                (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    y_offset += 25
    cv2.putText(overlay, f"Confidence: {debug_info['person_confidence']:.2f}", 
                (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    y_offset += 25
    cv2.putText(overlay, f"Center Offset: {debug_info['center_offset']:.2f}", 
                (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    # Apply transparency
    alpha = 0.7
    frame = cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0)
    
    return frame

# Setup button interrupt
GPIO.add_event_detect(BUTTON_PIN, GPIO.FALLING, callback=button_callback, bouncetime=200)

print("Bucket Bot Follow Bot Initialized")
print("Press the button to start training mode")
print("Press 'q' to quit")

try:
    while True:
        # Get LIDAR distance
        current_distance = get_lidar_distance()
        
        # Capture camera frame
        ret, frame = cap.read()
        if not ret:
            print("Error: Cannot read camera frame")
            continue
        
        if tracking_active:
            # Process frame with improved tracking algorithm
            command, debug_info = tracking_algorithm.process_frame(frame, current_distance)
            
            # Execute movement command
            execute_movement(command, speed=50)
            
            # Draw debug information
            frame = draw_debug_info(frame, debug_info)
            
            # Print status
            print(f"State: {debug_info['state']}, Command: {command.value}, "
                  f"Distance: {current_distance:.2f}m, Confidence: {debug_info['person_confidence']:.2f}")
        else:
            # Waiting for training mode
            stop()
            cv2.putText(frame, "Press button to start training", (50, frame_height//2), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            print("Waiting for training mode (press button)")
        
        # Display frame
        cv2.imshow('Bucket Bot Follow Bot', frame)
        
        # Check for quit command
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
        
        # Control loop rate
        time.sleep(0.05)  # 20 FPS

except KeyboardInterrupt:
    print("\nShutting down...")
except Exception as e:
    print(f"Error: {e}")
finally:
    # Cleanup
    stop()
    pwm_left.stop()
    pwm_right.stop()
    pwm_buzzer.stop()
    GPIO.cleanup()
    
    if lidar:
        lidar.close()
    
    tracking_algorithm.cleanup()
    cap.release()
    cv2.destroyAllWindows()
    
    print("Cleanup complete")
