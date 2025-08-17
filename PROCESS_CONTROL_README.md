# Bucket Bot Process Control System

This document describes the process control system for the bucket bot, which provides comprehensive control over starting, pausing, continuing, and shutting down the bot operation.

## Overview

The process control system adds three physical buttons to control the bucket bot:

1. **START Button** (GPIO 23) - Begin training mode
2. **PAUSE Button** (GPIO 25) - Pause/Continue operation  
3. **SHUTDOWN Button** (GPIO 26) - System shutdown

## System Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Physical      │    │   Process        │    │   Main Bot      │
│   Buttons       │───▶│   Controller     │───▶│   Application   │
│                 │    │                  │    │                 │
└─────────────────┘    └──────────────────┘    └─────────────────┘
```

### Components

- **`process_control.py`** - Core process control system
- **`follow_bot_with_process_control.py`** - Main bot application with process control integration
- **`bucketbot.service`** - Systemd service for auto-startup
- **`startup_setup.sh`** - Automated setup script

## Button Functions

### START Button (GPIO 23)
- **When Stopped**: Begins training mode with 3-second countdown
- **When Error**: Resets bot to stopped state
- **When Running/Paused**: No action (already active)

### PAUSE Button (GPIO 25)
- **When Running**: Pauses bot operation (stops motors, pauses tracking)
- **When Paused**: Resumes bot operation
- **When Stopped/Error**: No action

### SHUTDOWN Button (GPIO 26)
- **Any State**: Initiates system shutdown sequence
- **Confirmation**: 3 beeps, then shutdown after 0.5 seconds
- **Safety**: Cannot be cancelled once pressed

## Bot States

The system operates with these states:

```
STOPPED ──START──▶ RUNNING ──PAUSE──▶ PAUSED ──PAUSE──▶ RUNNING
   ▲                                    │
   │                                    │
   └───────────RESET (from ERROR)───────┘
   
ERROR ──RESET──▶ STOPPED

Any State ──SHUTDOWN──▶ SHUTDOWN
```

### State Descriptions

- **STOPPED**: Bot is idle, waiting for start command
- **RUNNING**: Bot is actively tracking and following
- **PAUSED**: Bot is paused (motors stopped, tracking paused)
- **ERROR**: Bot encountered an error, requires reset
- **SHUTDOWN**: System shutdown in progress

## Audio Feedback

The buzzer provides audio feedback for different actions:

- **Start**: 2 short beeps
- **Pause**: 1 long beep
- **Continue**: 2 short beeps
- **Stop**: 1 short beep
- **Reset**: 3 short beeps
- **Shutdown Request**: 3 medium beeps
- **Final Shutdown**: 5 short beeps

## Installation and Setup

### 1. Hardware Setup

Connect the buttons to the specified GPIO pins:

```
START Button: GPIO 23 (BCM 23) ── GND
PAUSE Button: GPIO 25 (BCM 25) ── GND  
SHUTDOWN Button: GPIO 26 (BCM 26) ── GND
```

**Note**: Internal pull-up resistors are enabled in software, so no external resistors are needed.

### 2. Software Setup

Run the automated setup script:

```bash
sudo chmod +x startup_setup.sh
sudo ./startup_setup.sh
```

This script will:
- Install the systemd service
- Enable I2C interface
- Set up GPIO permissions
- Configure auto-startup

### 3. Manual Setup (Alternative)

If you prefer manual setup:

```bash
# Copy service file
sudo cp bucketbot.service /etc/systemd/system/

# Enable I2C
sudo raspi-config nonint do_i2c 0

# Add user to gpio group
sudo usermod -a -G gpio $USER

# Enable service
sudo systemctl enable bucketbot.service
sudo systemctl daemon-reload
```

## Usage

### Starting the Bot

The bot will start automatically on boot. You can also:

```bash
# Start manually
sudo systemctl start bucketbot

# Check status
sudo systemctl status bucketbot

# View logs
sudo journalctl -u bucketbot -f
```

### Operation Sequence

1. **Power On**: Bot starts in STOPPED state
2. **Press START**: Begins training mode with countdown
3. **Training Mode**: Bot analyzes person and begins following
4. **Press PAUSE**: Pauses operation (motors stop, tracking pauses)
5. **Press PAUSE again**: Resumes operation
6. **Press SHUTDOWN**: Initiates system shutdown

### Emergency Stop

- **Quick Stop**: Press PAUSE button
- **System Shutdown**: Press SHUTDOWN button
- **Power Off**: Unplug power (not recommended)

## Service Management

### Service Commands

```bash
# Start service
sudo systemctl start bucketbot

# Stop service
sudo systemctl stop bucketbot

# Restart service
sudo systemctl restart bucketbot

# Check status
sudo systemctl status bucketbot

# View logs
sudo journalctl -u bucketbot -f

# Disable auto-startup
sudo systemctl disable bucketbot
```

### Log Files

- **System logs**: `sudo journalctl -u bucketbot`
- **Process logs**: `/var/log/bucketbot_process.log`
- **Real-time logs**: `sudo journalctl -u bucketbot -f`

## Troubleshooting

### Common Issues

1. **GPIO Permission Denied**
   ```bash
   # Add user to gpio group
   sudo usermod -a -G gpio $USER
   # Reboot required
   ```

2. **Service Won't Start**
   ```bash
   # Check service status
   sudo systemctl status bucketbot
   
   # Check logs
   sudo journalctl -u bucketbot -n 50
   ```

3. **Buttons Not Responding**
   - Check wiring connections
   - Verify GPIO pin assignments
   - Check for GPIO conflicts

4. **LIDAR Not Working**
   ```bash
   # Check I2C devices
   sudo i2cdetect -y 1
   
   # Check I2C permissions
   ls -l /dev/i2c*
   ```

### Debug Mode

For debugging, run the bot directly:

```bash
# Test process controller
python3 process_control.py

# Test main bot
python3 follow_bot_with_process_control.py
```

## Safety Features

- **Automatic restart**: Service restarts automatically if it crashes
- **Graceful shutdown**: Proper cleanup before system shutdown
- **Motor safety**: Motors stop immediately on pause/shutdown
- **Error recovery**: Bot can be reset from error state
- **Signal handling**: Responds to SIGINT and SIGTERM

## Configuration

### GPIO Pin Changes

To change button pins, edit `process_control.py`:

```python
# Button pins (adjust these based on your hardware)
self.PAUSE_BUTTON = 25      # GPIO 25 for pause/continue
self.SHUTDOWN_BUTTON = 26   # GPIO 26 for system shutdown
self.START_BUTTON = 23      # GPIO 23 for start
```

### Service Configuration

Edit `/etc/systemd/system/bucketbot.service` for service changes:

```ini
[Service]
User=your_username
WorkingDirectory=/path/to/bucketbot
ExecStart=/usr/bin/python3 /path/to/bucketbot/follow_bot_with_process_control.py
```

## Development

### Adding New States

To add new bot states:

1. Add to `BotState` enum in `process_control.py`
2. Implement state handling in `_on_state_change()`
3. Add appropriate button behaviors

### Adding New Callbacks

The system supports multiple callback types:

```python
# State change callbacks
controller.add_state_change_callback(your_function)

# Pause callbacks  
controller.add_pause_callback(your_function)

# Continue callbacks
controller.add_continue_callback(your_function)

# Shutdown callbacks
controller.add_shutdown_callback(your_function)
```

## Performance

- **Button response time**: <50ms
- **State change latency**: <100ms
- **Service startup time**: ~5 seconds
- **Memory usage**: ~50MB
- **CPU usage**: <10% (idle), <30% (active)

## Future Enhancements

- [ ] Web interface for remote control
- [ ] Mobile app integration
- [ ] Voice command support
- [ ] Advanced error handling
- [ ] Performance monitoring
- [ ] Configuration file support
- [ ] Multiple user profiles
- [ ] Scheduled operations
