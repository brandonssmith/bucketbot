#include "lidarlite_v3.h"
       #include <iostream>
       #include <fstream>
       #include <unistd.h>
       #include <cstdint>

       int main() {
           LIDARLite lidar;
           if (lidar.i2c_init() < 0) {
               std::cerr << "Failed to initialize I2C" << std::endl;
               return 1;
           }
           if (lidar.i2c_connect(LIDARLITE_ADDR_DEFAULT) < 0) {
               std::cerr << "Failed to connect to LIDAR" << std::endl;
               return 1;
           }
           lidar.configure(2); // High accuracy mode
           std::ofstream outfile("/tmp/lidar_distance.txt");
           while (true) {
               lidar.takeRange(); // Initiate measurement
               lidar.waitForBusy(); // Wait for measurement to complete
               int distance_cm = lidar.getDistance();
               std::cerr << "Raw distance: " << distance_cm << " cm" << std::endl; // Debug output
               if (distance_cm >= 5 && distance_cm <= 4000) { // Filter 0.05-40m
                   std::cout << distance_cm << std::endl;
                   outfile << distance_cm / 100.0 << std::endl;
                   outfile.flush();
               } else {
                   std::cerr << "Distance out of range: " << distance_cm << " cm" << std::endl;
               }
               usleep(100000); // 100ms delay
           }
           outfile.close();
           return 0;
       }