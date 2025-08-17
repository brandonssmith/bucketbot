#!/bin/bash
# Bucket Bot Startup Setup Script
# Run this script to configure the bucket bot to start automatically on boot

echo "Bucket Bot Startup Setup"
echo "========================"

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "Please run this script as root (use sudo)"
    exit 1
fi

# Get the current user (assuming pi user)
PI_USER=$(who am i | awk '{print $1}')
if [ -z "$PI_USER" ]; then
    PI_USER="pi"
fi

echo "Setting up startup for user: $PI_USER"

# Get the project directory
PROJECT_DIR=$(pwd)
echo "Project directory: $PROJECT_DIR"

# Copy service file to systemd directory
echo "Installing systemd service..."
cp bucketbot.service /etc/systemd/system/

# Update service file with correct paths
sed -i "s|/home/pi/bucketbot|$PROJECT_DIR|g" /etc/systemd/system/bucketbot.service
sed -i "s|User=pi|User=$PI_USER|g" /etc/systemd/system/bucketbot.service
sed -i "s|Group=pi|Group=$PI_USER|g" /etc/systemd/system/bucketbot.service

# Set correct permissions
chmod 644 /etc/systemd/system/bucketbot.service

# Enable I2C interface
echo "Enabling I2C interface..."
raspi-config nonint do_i2c 0

# Add user to gpio group if it doesn't exist
if ! getent group gpio > /dev/null 2>&1; then
    echo "Creating gpio group..."
    groupadd gpio
fi

# Add user to gpio group
echo "Adding user $PI_USER to gpio group..."
usermod -a -G gpio $PI_USER

# Set GPIO permissions
echo "Setting GPIO permissions..."
echo 'SUBSYSTEM=="bcm2835-gpiomem", GROUP="gpio", MODE="0660"' > /etc/udev/rules.d/99-gpio.rules
echo 'SUBSYSTEM=="gpio", GROUP="gpio", MODE="0660"' >> /etc/udev/rules.d/99-gpio.rules

# Create log directory
echo "Creating log directory..."
mkdir -p /var/log
touch /var/log/bucketbot_process.log
chown $PI_USER:$PI_USER /var/log/bucketbot_process.log

# Reload systemd
echo "Reloading systemd..."
systemctl daemon-reload

# Enable service
echo "Enabling bucketbot service..."
systemctl enable bucketbot.service

# Set correct ownership for project files
echo "Setting file ownership..."
chown -R $PI_USER:$PI_USER $PROJECT_DIR

echo ""
echo "Setup complete!"
echo "=============="
echo ""
echo "The bucket bot service has been configured to start automatically on boot."
echo ""
echo "To start the service now:"
echo "  sudo systemctl start bucketbot"
echo ""
echo "To check service status:"
echo "  sudo systemctl status bucketbot"
echo ""
echo "To view logs:"
echo "  sudo journalctl -u bucketbot -f"
echo ""
echo "To stop the service:"
echo "  sudo systemctl stop bucketbot"
echo ""
echo "The service will automatically restart if it crashes."
echo "You can also use the physical buttons to control the bot:"
echo "- START button (GPIO 23): Begin training mode"
echo "- PAUSE button (GPIO 25): Pause/Continue operation"
echo "- SHUTDOWN button (GPIO 26): System shutdown"
echo ""
echo "Note: You may need to reboot for all GPIO permissions to take effect."
