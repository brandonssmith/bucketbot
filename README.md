# Bucket Bot - Improved Follow Bot

A Raspberry Pi-based autonomous follow bot that uses MediaPipe for person detection and LIDAR-Lite v3 for obstacle avoidance.

## Features

- **MediaPipe Integration**: Real-time person pose detection and tracking
- **Direct LIDAR Communication**: No more file I/O overhead - direct I2C communication
- **Enhanced Tracking Algorithm**: PID-controlled movement with state machine
- **Obstacle Avoidance**: LIDAR-based distance sensing
- **Smooth Movement**: Movement smoothing and PID control for natural motion
- **Debug Interface**: Real-time status display and debugging information

## Hardware Requirements

- Raspberry Pi (3B+ or 4 recommended)
- LIDAR-Lite v3 sensor
- Camera module (USB or Pi Camera)
- 2 DC motors with motor driver
- Push button
- Piezo buzzer
- Power supply

## Pin Configuration

| Component | GPIO Pin | Function |
|-----------|----------|----------|
| Left Motor | 17 | Motor control |
| Right Motor | 18 | Motor control |
| Left Motor PWM | 27 | Speed control |
| Right Motor PWM | 22 | Speed control |
| Push Button | 23 | Training trigger |
| Buzzer | 24 | Audio feedback |

## Installation

1. **Enable I2C** on your Raspberry Pi:
   ```bash
   sudo raspi-config
   # Navigate to Interface Options > I2C > Enable
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Check I2C devices**:
   ```bash
   sudo i2cdetect -y 1
   # Should show device at address 0x62 (LIDAR-Lite v3)
   ```

## Usage

### Basic Operation

1. **Start the bot**:
   ```bash
   python follow_bot_improved.py
   ```

2. **Press the button** to start training mode
3. **Wait for countdown** (3 beeps)
4. **Stand in front of the camera** - the bot will start following you
5. **Press 'q'** to quit

### Testing LIDAR

Test LIDAR functionality independently:
```bash
python test_lidar.py
```

### Testing Tracking Algorithm

Test the tracking algorithm without hardware:
```bash
python -c "
from tracking_algorithm import ImprovedTrackingAlgorithm
import numpy as np

# Create test frame
frame = np.zeros((480, 640, 3), dtype=np.uint8)
tracker = ImprovedTrackingAlgorithm(640, 480)

# Test processing
command, debug = tracker.process_frame(frame, 2.0)
print(f'Command: {command.value}')
print(f'Debug: {debug}')
"
```

## Architecture

### Core Components

1. **`lidar_wrapper.py`**: Direct I2C communication with LIDAR-Lite v3
2. **`tracking_algorithm.py`**: Enhanced tracking with PID control and state machine
3. **`follow_bot_improved.py`**: Main control program integrating all components

### Tracking States

- **IDLE**: Waiting for button press
- **SEARCHING**: Person lost, gentle search pattern
- **TRACKING**: Actively following person
- **OBSTACLE_AVOIDANCE**: Too close to obstacle
- **LOST_PERSON**: Person not found for extended time

### Movement Commands

- **STOP**: Halt all movement
- **FORWARD**: Move straight ahead
- **BACKWARD**: Move backward
- **TURN_LEFT/RIGHT**: Rotate in place
- **FORWARD_LEFT/RIGHT**: Move forward with slight turn

## Configuration

### LIDAR Settings

Edit `lidar_wrapper.py` to modify:
- I2C bus number (default: 1)
- I2C address (default: 0x62)
- Measurement interval (default: 0.1s)

### Tracking Parameters

Edit `tracking_algorithm.py` to adjust:
- Target following distance (default: 1.5m)
- Minimum safe distance (default: 0.5m)
- PID controller gains
- Movement smoothing factor

### GPIO Pins

Edit pin assignments in `follow_bot_improved.py` if your wiring differs.

## Troubleshooting

### LIDAR Issues

1. **"LIDAR sensor not connected"**:
   - Check I2C is enabled: `sudo i2cdetect -y 1`
   - Verify wiring connections
   - Check power supply to LIDAR

2. **Permission errors**:
   - Run with sudo or add user to i2c group
   - Check device permissions: `ls -l /dev/i2c*`

### Camera Issues

1. **"Cannot open camera"**:
   - Check camera connection
   - Verify camera permissions
   - Test with: `python -c "import cv2; cap = cv2.VideoCapture(0); print(cap.isOpened())"`

### Movement Issues

1. **Jerky motion**:
   - Adjust PID gains in tracking algorithm
   - Increase movement smoothing factor
   - Check motor connections and power

## Performance

- **Frame Rate**: 20 FPS (configurable)
- **LIDAR Update Rate**: 10 Hz (configurable)
- **Tracking Latency**: <100ms
- **Distance Accuracy**: ±3cm (LIDAR-Lite v3 spec)

## Future Enhancements

- [ ] Multi-person tracking
- [ ] Gesture recognition
- [ ] Path planning and mapping
- [ ] Wireless control interface
- [ ] Battery monitoring
- [ ] Logging and analytics

## License

This project uses the Apache License 2.0 for the LIDAR library. The rest is open source.

## Contributing

Feel free to submit issues and enhancement requests!
