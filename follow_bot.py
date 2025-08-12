import RPi.GPIO as GPIO
import cv2
import mediapipe as mp
import time
import numpy as np
import os

# GPIO setup
GPIO.setmode(GPIO.BCM)
MOTOR_LEFT = 17   # Left motor
MOTOR_RIGHT = 18  # Right motor
PWM_LEFT = 27     # PWM for left motor
PWM_RIGHT = 22    # PWM for right motor
BUTTON_PIN = 23   # Push-button for training
BUZZER_PIN = 24   # Piezo buzzer for beeps
GPIO.setup(MOTOR_LEFT, GPIO.OUT)
GPIO.setup(MOTOR_RIGHT, GPIO.OUT)
GPIO.setup(PWM_LEFT, GPIO.OUT)
GPIO.setup(PWM_RIGHT, GPIO.OUT)
GPIO.setup(BUTTON_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(BUZZER_PIN, GPIO.OUT)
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

# MediaPipe Pose setup
mp_pose = mp.solutions.pose
pose = mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5)
mp_drawing = mp.solutions.drawing_utils

# Tracking state
tracking_active = False

def beep():
    pwm_buzzer.ChangeDutyCycle(50)  # 50% duty cycle for beep
    time.sleep(0.1)
    pwm_buzzer.ChangeDutyCycle(0)   # Stop beep

def move_forward(speed=50):
    GPIO.output(MOTOR_LEFT, GPIO.HIGH)
    GPIO.output(MOTOR_RIGHT, GPIO.HIGH)
    pwm_left.ChangeDutyCycle(speed)
    pwm_right.ChangeDutyCycle(speed)

def turn_left(speed=50):
    GPIO.output(MOTOR_LEFT, GPIO.LOW)
    GPIO.output(MOTOR_RIGHT, GPIO.HIGH)
    pwm_left.ChangeDutyCycle(0)
    pwm_right.ChangeDutyCycle(speed)

def turn_right(speed=50):
    GPIO.output(MOTOR_LEFT, GPIO.HIGH)
    GPIO.output(MOTOR_RIGHT, GPIO.LOW)
    pwm_left.ChangeDutyCycle(speed)
    pwm_right.ChangeDutyCycle(0)

def stop():
    GPIO.output(MOTOR_LEFT, GPIO.LOW)
    GPIO.output(MOTOR_RIGHT, GPIO.LOW)
    pwm_left.ChangeDutyCycle(0)
    pwm_right.ChangeDutyCycle(0)

def button_callback(channel):
    global tracking_active
    print("Button pressed, starting training mode")
    for i in range(3, 0, -1):
        print(f"Countdown: {i}")
        beep()
        time.sleep(1)
    print("Activating recognition mode")
    tracking_active = True

# Setup button interrupt
GPIO.add_event_detect(BUTTON_PIN, GPIO.FALLING, callback=button_callback, bouncetime=200)

try:
    while True:
        # Read LIDAR distance
        distance_m = float('inf')
        try:
            with open('/tmp/lidar_distance.txt', 'r') as f:
                lines = f.readlines()
                if lines:
                    distance_m = float(lines[-1].strip())
                    print(f"Distance: {distance_m} m")
        except (FileNotFoundError, ValueError):
            print("Error reading LIDAR data")

        # Capture camera frame
        ret, frame = cap.read()
        if not ret:
            print("Error: Cannot read camera frame")
            continue

        # Recognition mode (if tracking active)
        if tracking_active:
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame_rgb.flags.writeable = False
            results = pose.process(frame_rgb)
            frame_rgb.flags.writeable = True
            frame = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)

            if results.pose_landmarks:
                # Draw landmarks (optional, for debugging)
                mp_drawing.draw_landmarks(frame, results.pose_landmarks, mp_pose.POSE_CONNECTIONS,
                                         mp_drawing.DrawingSpec(color=(245, 117, 66), thickness=2, circle_radius=2),
                                         mp_drawing.DrawingSpec(color=(245, 66, 230), thickness=2, circle_radius=2))

                # Get torso center (average of shoulders and hips)
                landmarks = results.pose_landmarks.landmark
                left_shoulder = landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value]
                right_shoulder = landmarks[mp_pose.PoseLandmark.RIGHT_SHOULDER.value]
                left_hip = landmarks[mp_pose.PoseLandmark.LEFT_HIP.value]
                right_hip = landmarks[mp_pose.PoseLandmark.RIGHT_HIP.value]
                center_x = int((left_shoulder.x + right_shoulder.x + left_hip.x + right_hip.x) * frame.shape[1] / 4)
                frame_center = frame.shape[1] // 2

                # Navigation logic
                if distance_m < 0.5:  # Obstacle within 0.5m
                    stop()
                    print("Obstacle detected, stopping")
                    time.sleep(1)
                elif center_x < frame_center - 50:  # Person is left
                    turn_left()
                    print("Turning left to follow person")
                elif center_x > frame_center + 50:  # Person is right
                    turn_right()
                    print("Turning right to follow person")
                else:  # Person is centered
                    move_forward()
                    print("Moving forward to follow person")
            else:
                stop()
                print("No person detected, stopping")
        else:
            stop()
            print("Waiting for training mode (press button)")

        # Display frame (optional, for debugging)
        cv2.imshow('MediaPipe Pose', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

        time.sleep(0.1)  # 100ms loop

except KeyboardInterrupt:
    stop()
    pwm_left.stop()
    pwm_right.stop()
    pwm_buzzer.stop()
    GPIO.cleanup()
    cap.release()
    cv2.destroyAllWindows()

