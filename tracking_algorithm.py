#!/usr/bin/env python3
"""
Improved Tracking Algorithm for Bucket Bot
Provides enhanced person tracking, obstacle avoidance, and navigation
"""

import cv2
import mediapipe as mp
import numpy as np
import time
from typing import Tuple, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum

class TrackingState(Enum):
    """Tracking states for the bot"""
    IDLE = "idle"
    SEARCHING = "searching"
    TRACKING = "tracking"
    OBSTACLE_AVOIDANCE = "obstacle_avoidance"
    LOST_PERSON = "lost_person"

class MovementCommand(Enum):
    """Movement commands for the bot"""
    STOP = "stop"
    FORWARD = "forward"
    BACKWARD = "backward"
    TURN_LEFT = "turn_left"
    TURN_RIGHT = "turn_right"
    FORWARD_LEFT = "forward_left"
    FORWARD_RIGHT = "forward_right"

@dataclass
class PersonPosition:
    """Represents a detected person's position and confidence"""
    center_x: float  # Normalized x position (0.0 to 1.0)
    center_y: float  # Normalized y position (0.0 to 1.0)
    width: float     # Normalized width (0.0 to 1.0)
    height: float    # Normalized height (0.0 to 1.0)
    confidence: float # Detection confidence (0.0 to 1.0)
    timestamp: float # Detection timestamp

@dataclass
class NavigationState:
    """Current navigation state and parameters"""
    target_distance: float = 1.5  # Target following distance in meters
    min_distance: float = 0.5     # Minimum safe distance in meters
    max_distance: float = 3.0     # Maximum tracking distance in meters
    center_tolerance: float = 0.1  # Center tolerance (0.1 = 10% of frame width)
    search_timeout: float = 5.0   # Time to search before giving up
    last_person_seen: float = 0.0 # Timestamp of last person detection

class ImprovedTrackingAlgorithm:
    """Enhanced tracking algorithm with better person detection and navigation"""
    
    def __init__(self, frame_width: int, frame_height: int):
        """Initialize the tracking algorithm
        
        Args:
            frame_width: Camera frame width in pixels
            frame_height: Camera frame height in pixels
        """
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.frame_center_x = frame_width / 2
        self.frame_center_y = frame_height / 2
        
        # MediaPipe setup
        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(
            min_detection_confidence=0.6,
            min_tracking_confidence=0.6,
            model_complexity=1,
            smooth_landmarks=True
        )
        self.mp_drawing = mp.solutions.drawing_utils
        
        # Tracking state
        self.state = TrackingState.IDLE
        self.nav_state = NavigationState()
        self.person_history: list[PersonPosition] = []
        self.max_history_length = 10
        
        # PID controller for smooth movement
        self.pid_x = PIDController(kp=2.0, ki=0.1, kd=0.5)
        self.pid_distance = PIDController(kp=1.5, ki=0.05, kd=0.3)
        
        # Movement smoothing
        self.movement_smoothing = MovementSmoothing()
        
        # Person detection parameters
        self.min_person_confidence = 0.6
        self.person_lost_threshold = 2.0  # seconds
        
    def process_frame(self, frame: np.ndarray, lidar_distance: float) -> Tuple[MovementCommand, Dict[str, Any]]:
        """Process a camera frame and return movement command
        
        Args:
            frame: Camera frame (BGR format)
            lidar_distance: Current LIDAR distance in meters
            
        Returns:
            Tuple of (movement_command, debug_info)
        """
        # Convert frame to RGB for MediaPipe
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        results = self.pose.process(frame_rgb)
        frame_rgb.flags.writeable = True
        
        # Update state based on person detection
        person_detected = self._detect_person(results, frame)
        self._update_tracking_state(person_detected, lidar_distance)
        
        # Generate movement command
        command = self._generate_movement_command(results, lidar_distance)
        
        # Prepare debug information
        debug_info = {
            'state': self.state.value,
            'person_detected': person_detected,
            'lidar_distance': lidar_distance,
            'person_confidence': self._get_person_confidence(),
            'center_offset': self._get_center_offset(),
            'pid_x_output': self.pid_x.output,
            'pid_distance_output': self.pid_distance.output
        }
        
        return command, debug_info
    
    def _detect_person(self, results, frame: np.ndarray) -> bool:
        """Detect person in the frame and update tracking data
        
        Args:
            results: MediaPipe pose results
            frame: Camera frame
            
        Returns:
            True if person detected, False otherwise
        """
        if not results.pose_landmarks:
            return False
            
        landmarks = results.pose_landmarks.landmark
        
        # Get key body points
        left_shoulder = landmarks[self.mp_pose.PoseLandmark.LEFT_SHOULDER.value]
        right_shoulder = landmarks[self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value]
        left_hip = landmarks[self.mp_pose.PoseLandmark.LEFT_HIP.value]
        right_hip = landmarks[self.mp_pose.PoseLandmark.RIGHT_HIP.value]
        nose = landmarks[self.mp_pose.PoseLandmark.NOSE.value]
        
        # Calculate person center and dimensions
        center_x = (left_shoulder.x + right_shoulder.x + left_hip.x + right_hip.x) / 4
        center_y = (left_shoulder.y + right_hip.y) / 2
        
        # Calculate bounding box
        shoulder_width = abs(right_shoulder.x - left_shoulder.x)
        body_height = abs(nose.y - left_hip.y)
        
        # Calculate confidence based on landmark visibility
        confidence = self._calculate_landmark_confidence(landmarks)
        
        if confidence >= self.min_person_confidence:
            # Create person position object
            person_pos = PersonPosition(
                center_x=center_x,
                center_y=center_y,
                width=shoulder_width,
                height=body_height,
                confidence=confidence,
                timestamp=time.time()
            )
            
            # Add to history
            self.person_history.append(person_pos)
            if len(self.person_history) > self.max_history_length:
                self.person_history.pop(0)
            
            self.nav_state.last_person_seen = time.time()
            return True
            
        return False
    
    def _calculate_landmark_confidence(self, landmarks) -> float:
        """Calculate confidence based on landmark visibility
        
        Args:
            landmarks: MediaPipe landmarks
            
        Returns:
            Confidence score (0.0 to 1.0)
        """
        key_landmarks = [
            self.mp_pose.PoseLandmark.NOSE.value,
            self.mp_pose.PoseLandmark.LEFT_SHOULDER.value,
            self.mp_pose.PoseLandmark.RIGHT_SHOULDER.value,
            self.mp_pose.PoseLandmark.LEFT_HIP.value,
            self.mp_pose.PoseLandmark.RIGHT_HIP.value
        ]
        
        visible_count = 0
        total_confidence = 0.0
        
        for landmark_idx in key_landmarks:
            if landmark_idx < len(landmarks):
                landmark = landmarks[landmark_idx]
                if landmark.visibility > 0.5:  # MediaPipe visibility threshold
                    visible_count += 1
                    total_confidence += landmark.visibility
        
        if visible_count == 0:
            return 0.0
            
        return total_confidence / visible_count
    
    def _update_tracking_state(self, person_detected: bool, lidar_distance: float):
        """Update the current tracking state
        
        Args:
            person_detected: Whether a person was detected
            lidar_distance: Current LIDAR distance
        """
        current_time = time.time()
        
        if person_detected:
            if lidar_distance < self.nav_state.min_distance:
                self.state = TrackingState.OBSTACLE_AVOIDANCE
            else:
                self.state = TrackingState.TRACKING
        else:
            # Check if person was recently seen
            if current_time - self.nav_state.last_person_seen < self.person_lost_threshold:
                self.state = TrackingState.SEARCHING
            else:
                self.state = TrackingState.LOST_PERSON
    
    def _generate_movement_command(self, results, lidar_distance: float) -> MovementCommand:
        """Generate movement command based on current state
        
        Args:
            results: MediaPipe pose results
            lidar_distance: Current LIDAR distance
            
        Returns:
            Movement command
        """
        if self.state == TrackingState.IDLE:
            return MovementCommand.STOP
            
        elif self.state == TrackingState.OBSTACLE_AVOIDANCE:
            return MovementCommand.STOP
            
        elif self.state == TrackingState.LOST_PERSON:
            return MovementCommand.STOP
            
        elif self.state == TrackingState.SEARCHING:
            # Gentle search pattern
            return self._generate_search_movement()
            
        elif self.state == TrackingState.TRACKING:
            return self._generate_tracking_movement(results, lidar_distance)
        
        return MovementCommand.STOP
    
    def _generate_tracking_movement(self, results, lidar_distance: float) -> MovementCommand:
        """Generate movement command for person tracking
        
        Args:
            results: MediaPipe pose results
            lidar_distance: Current LIDAR distance
            
        Returns:
            Movement command
        """
        if not results.pose_landmarks:
            return MovementCommand.STOP
            
        # Get person position
        person_pos = self.person_history[-1] if self.person_history else None
        if not person_pos:
            return MovementCommand.STOP
        
        # Calculate center offset
        center_offset = person_pos.center_x - 0.5  # -0.5 to 0.5
        
        # Update PID controllers
        self.pid_x.update(center_offset)
        self.pid_distance.update(lidar_distance - self.nav_state.target_distance)
        
        # Generate movement based on PID outputs
        x_command = self.pid_x.output
        distance_command = self.pid_distance.output
        
        # Apply smoothing
        smoothed_command = self.movement_smoothing.smooth_movement(x_command, distance_command)
        
        return self._convert_to_movement_command(smoothed_command)
    
    def _generate_search_movement(self) -> MovementCommand:
        """Generate gentle search movement pattern
        
        Returns:
            Movement command
        """
        current_time = time.time()
        search_pattern = int(current_time * 0.5) % 4
        
        if search_pattern == 0:
            return MovementCommand.TURN_LEFT
        elif search_pattern == 1:
            return MovementCommand.STOP
        elif search_pattern == 2:
            return MovementCommand.TURN_RIGHT
        else:
            return MovementCommand.STOP
    
    def _convert_to_movement_command(self, smoothed_command: Tuple[float, float]) -> MovementCommand:
        """Convert smoothed PID outputs to movement command
        
        Args:
            smoothed_command: Tuple of (x_command, distance_command)
            
        Returns:
            Movement command
        """
        x_cmd, dist_cmd = smoothed_command
        
        # Determine primary movement direction
        if abs(x_cmd) > 0.3:  # Strong lateral movement needed
            if x_cmd > 0:
                return MovementCommand.TURN_RIGHT
            else:
                return MovementCommand.TURN_LEFT
        elif dist_cmd > 0.5:  # Need to move forward
            if abs(x_cmd) > 0.1:  # Slight correction needed
                if x_cmd > 0:
                    return MovementCommand.FORWARD_RIGHT
                else:
                    return MovementCommand.FORWARD_LEFT
            else:
                return MovementCommand.FORWARD
        elif dist_cmd < -0.5:  # Need to move backward
            return MovementCommand.BACKWARD
        else:
            return MovementCommand.STOP
    
    def _get_person_confidence(self) -> float:
        """Get current person detection confidence
        
        Returns:
            Confidence score (0.0 to 1.0)
        """
        if not self.person_history:
            return 0.0
        return self.person_history[-1].confidence
    
    def _get_center_offset(self) -> float:
        """Get current person center offset
        
        Returns:
            Center offset (-0.5 to 0.5)
        """
        if not self.person_history:
            return 0.0
        return self.person_history[-1].center_x - 0.5
    
    def reset(self):
        """Reset tracking state and history"""
        self.state = TrackingState.IDLE
        self.person_history.clear()
        self.pid_x.reset()
        self.pid_distance.reset()
        self.movement_smoothing.reset()
        self.nav_state.last_person_seen = 0.0
    
    def cleanup(self):
        """Cleanup resources"""
        self.pose.close()

class PIDController:
    """Simple PID controller for smooth movement control"""
    
    def __init__(self, kp: float, ki: float, kd: float):
        """Initialize PID controller
        
        Args:
            kp: Proportional gain
            ki: Integral gain
            kd: Derivative gain
        """
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.prev_error = 0.0
        self.integral = 0.0
        self.output = 0.0
        
    def update(self, error: float):
        """Update PID controller with new error
        
        Args:
            error: Current error value
        """
        self.integral += error
        derivative = error - self.prev_error
        
        # Apply limits to integral term
        self.integral = np.clip(self.integral, -1.0, 1.0)
        
        self.output = self.kp * error + self.ki * self.integral + self.kd * derivative
        self.output = np.clip(self.output, -1.0, 1.0)
        
        self.prev_error = error
    
    def reset(self):
        """Reset PID controller state"""
        self.prev_error = 0.0
        self.integral = 0.0
        self.output = 0.0

class MovementSmoothing:
    """Smooths movement commands to prevent jerky motion"""
    
    def __init__(self, smoothing_factor: float = 0.3):
        """Initialize movement smoothing
        
        Args:
            smoothing_factor: Smoothing factor (0.0 = no smoothing, 1.0 = max smoothing)
        """
        self.smoothing_factor = smoothing_factor
        self.prev_x = 0.0
        self.prev_distance = 0.0
        
    def smooth_movement(self, x_command: float, distance_command: float) -> Tuple[float, float]:
        """Smooth movement commands
        
        Args:
            x_command: Lateral movement command
            distance_command: Forward/backward movement command
            
        Returns:
            Tuple of smoothed (x_command, distance_command)
        """
        smoothed_x = (self.smoothing_factor * self.prev_x + 
                     (1 - self.smoothing_factor) * x_command)
        smoothed_distance = (self.smoothing_factor * self.prev_distance + 
                           (1 - self.smoothing_factor) * distance_command)
        
        self.prev_x = smoothed_x
        self.prev_distance = smoothed_distance
        
        return smoothed_x, smoothed_distance
    
    def reset(self):
        """Reset smoothing state"""
        self.prev_x = 0.0
        self.prev_distance = 0.0
