#!/usr/bin/env python3
"""
Test script for LIDAR-Lite v3 wrapper
Run this to test LIDAR functionality independently
"""

import time
from lidar_wrapper import LidarLiteV3

def test_lidar():
    """Test LIDAR sensor functionality"""
    print("Testing LIDAR-Lite v3 sensor...")
    
    # Initialize LIDAR
    lidar = LidarLiteV3(bus_number=1)
    
    if not lidar.connected:
        print("❌ LIDAR sensor not connected!")
        print("Make sure:")
        print("1. LIDAR sensor is properly connected to I2C bus")
        print("2. I2C is enabled on Raspberry Pi")
        print("3. You have permission to access I2C devices")
        return False
    
    print("✅ LIDAR sensor connected successfully!")
    
    try:
        # Configure sensor
        if lidar.configure(0):
            print("✅ Sensor configured successfully")
        else:
            print("❌ Sensor configuration failed")
            return False
        
        # Test single measurement
        print("\nTesting single measurement...")
        lidar.take_range()
        
        if lidar.wait_for_busy(2.0):
            distance = lidar.get_distance()
            print(f"✅ Single measurement: {distance:.2f} m")
        else:
            print("❌ Single measurement timeout")
            return False
        
        # Test continuous measurement
        print("\nTesting continuous measurement (5 seconds)...")
        measurements = []
        
        def distance_callback(distance):
            measurements.append(distance)
            print(f"Distance: {distance:.2f} m")
        
        if lidar.start_continuous_measurement(distance_callback, 0.5):
            print("✅ Continuous measurement started")
            time.sleep(5)
            lidar.stop_continuous_measurement()
            print(f"✅ Continuous measurement completed. Got {len(measurements)} readings")
        else:
            print("❌ Failed to start continuous measurement")
            return False
        
        # Test current distance
        current_dist = lidar.get_current_distance()
        print(f"✅ Current distance: {current_dist:.2f} m")
        
        print("\n🎉 All LIDAR tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ Error during testing: {e}")
        return False
    
    finally:
        lidar.close()
        print("LIDAR connection closed")

if __name__ == "__main__":
    test_lidar()
