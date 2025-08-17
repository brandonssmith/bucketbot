#!/usr/bin/env python3
"""
LIDAR-Lite v3 Python Wrapper
Provides direct I2C communication with the LIDAR sensor
"""

import smbus2 as smbus
import time
import threading
from typing import Optional, Callable

class LidarLiteV3:
    """Python wrapper for LIDAR-Lite v3 sensor"""
    
    # LIDAR-Lite default I2C device address
    LIDARLITE_ADDR_DEFAULT = 0x62
    
    # LIDAR-Lite internal register addresses
    LLv3_ACQ_CMD = 0x00
    LLv3_STATUS = 0x01
    LLv3_SIG_CNT_VAL = 0x02
    LLv3_ACQ_CONFIG = 0x04
    LLv3_DISTANCE = 0x0f
    LLv3_REF_CNT_VAL = 0x12
    LLv3_UNIT_ID_HIGH = 0x16
    LLv3_UNIT_ID_LOW = 0x17
    LLv3_I2C_ID_HIGH = 0x18
    LLv3_I2C_ID_LOW = 0x19
    LLv3_I2C_SEC_ADR = 0x1a
    LLv3_THRESH_BYPASS = 0x1c
    LLv3_I2C_CONFIG = 0x1e
    LLv3_COMMAND = 0x40
    LLv3_CORR_DATA = 0x52
    LLv3_ACQ_SETTINGS = 0x5d
    
    def __init__(self, bus_number: int = 1, address: int = LIDARLITE_ADDR_DEFAULT):
        """Initialize LIDAR-Lite v3 sensor
        
        Args:
            bus_number: I2C bus number (usually 1 for Raspberry Pi)
            address: I2C address of the sensor
        """
        self.address = address
        self.bus = None
        self.connected = False
        self.continuous_mode = False
        self.measurement_thread = None
        self.stop_thread = False
        self.current_distance = float('inf')
        self.distance_callback = None
        
        try:
            self.bus = smbus.SMBus(bus_number)
            self.connected = True
            print(f"LIDAR-Lite v3 initialized on bus {bus_number}, address 0x{address:02x}")
        except Exception as e:
            print(f"Failed to initialize LIDAR-Lite v3: {e}")
            self.connected = False
    
    def configure(self, configuration: int = 0) -> bool:
        """Configure the LIDAR sensor
        
        Args:
            configuration: Configuration value (0 = default)
            
        Returns:
            True if successful, False otherwise
        """
        if not self.connected:
            return False
            
        try:
            # Write configuration to ACQ_CONFIG register
            self.bus.write_byte_data(self.address, self.LLv3_ACQ_CONFIG, configuration)
            return True
        except Exception as e:
            print(f"Configuration failed: {e}")
            return False
    
    def get_busy_flag(self) -> int:
        """Get the busy flag from the sensor
        
        Returns:
            Busy flag value (0 = not busy, 1 = busy)
        """
        if not self.connected:
            return 1
            
        try:
            return self.bus.read_byte_data(self.address, self.LLv3_STATUS) & 0x01
        except Exception as e:
            print(f"Failed to read busy flag: {e}")
            return 1
    
    def take_range(self) -> bool:
        """Initiate a distance measurement
        
        Returns:
            True if successful, False otherwise
        """
        if not self.connected:
            return False
            
        try:
            self.bus.write_byte_data(self.address, self.LLv3_ACQ_CMD, 0x04)
            return True
        except Exception as e:
            print(f"Failed to take range: {e}")
            return False
    
    def read_distance(self) -> int:
        """Read the distance measurement result
        
        Returns:
            Distance in centimeters, or -1 if error
        """
        if not self.connected:
            return -1
            
        try:
            # Read 2 bytes from distance register
            data = self.bus.read_i2c_block_data(self.address, self.LLv3_DISTANCE, 2)
            distance = (data[0] << 8) | data[1]
            return distance
        except Exception as e:
            print(f"Failed to read distance: {e}")
            return -1
    
    def get_distance(self) -> float:
        """Get current distance in meters
        
        Returns:
            Distance in meters, or float('inf') if error
        """
        distance_cm = self.read_distance()
        if distance_cm == -1:
            return float('inf')
        return distance_cm / 100.0
    
    def start_continuous_measurement(self, callback: Optional[Callable[[float], None]] = None, 
                                   interval: float = 0.1) -> bool:
        """Start continuous distance measurement
        
        Args:
            callback: Optional callback function for distance updates
            interval: Measurement interval in seconds
            
        Returns:
            True if successful, False otherwise
        """
        if not self.connected or self.continuous_mode:
            return False
            
        self.distance_callback = callback
        self.continuous_mode = True
        self.stop_thread = False
        
        self.measurement_thread = threading.Thread(target=self._measurement_loop, 
                                                 args=(interval,), daemon=True)
        self.measurement_thread.start()
        return True
    
    def stop_continuous_measurement(self):
        """Stop continuous distance measurement"""
        self.continuous_mode = False
        self.stop_thread = True
        if self.measurement_thread and self.measurement_thread.is_alive():
            self.measurement_thread.join(timeout=1.0)
    
    def _measurement_loop(self, interval: float):
        """Internal measurement loop for continuous mode"""
        while not self.stop_thread and self.continuous_mode:
            if self.get_busy_flag() == 0:
                self.take_range()
                distance = self.get_distance()
                self.current_distance = distance
                
                if self.distance_callback:
                    self.distance_callback(distance)
            
            time.sleep(interval)
    
    def get_current_distance(self) -> float:
        """Get the most recent distance measurement
        
        Returns:
            Distance in meters
        """
        return self.current_distance
    
    def wait_for_busy(self, timeout: float = 1.0) -> bool:
        """Wait for the sensor to finish measurement
        
        Args:
            timeout: Maximum time to wait in seconds
            
        Returns:
            True if measurement completed, False if timeout
        """
        start_time = time.time()
        while time.time() - start_time < timeout:
            if self.get_busy_flag() == 0:
                return True
            time.sleep(0.01)
        return False
    
    def close(self):
        """Close the I2C connection and cleanup"""
        self.stop_continuous_measurement()
        if self.bus:
            self.bus.close()
        self.connected = False

# Example usage and testing
if __name__ == "__main__":
    lidar = LidarLiteV3()
    
    if lidar.connected:
        # Configure sensor
        lidar.configure(0)
        
        # Single measurement
        print("Taking single measurement...")
        lidar.take_range()
        if lidar.wait_for_busy(1.0):
            distance = lidar.get_distance()
            print(f"Distance: {distance:.2f} m")
        
        # Continuous measurement
        def distance_callback(distance):
            print(f"Distance update: {distance:.2f} m")
        
        print("Starting continuous measurement...")
        lidar.start_continuous_measurement(distance_callback, 0.5)
        
        try:
            time.sleep(5)  # Run for 5 seconds
        except KeyboardInterrupt:
            pass
        
        lidar.stop_continuous_measurement()
        lidar.close()
    else:
        print("LIDAR sensor not connected")
