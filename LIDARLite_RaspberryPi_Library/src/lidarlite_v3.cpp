#include "lidarlite_v3.h"
     #include <linux/i2c-dev.h>
     #include <fcntl.h>
     #include <sys/ioctl.h>
     #include <unistd.h>
     #include <iostream>

     LIDARLite::LIDARLite() : file_i2c(0) {}

     LIDARLite::~LIDARLite() {
         if (file_i2c > 0) close(file_i2c);
     }

     int32_t LIDARLite::i2c_init(void) {
         char *filename = (char*)"/dev/i2c-1";
         if ((file_i2c = open(filename, O_RDWR)) < 0) {
             std::cerr << "Failed to open I2C bus" << std::endl;
             return -1;
         }
         return 0;
     }

     int32_t LIDARLite::i2c_connect(uint8_t lidarliteAddress) {
         if (ioctl(file_i2c, I2C_SLAVE, lidarliteAddress) < 0) {
             std::cerr << "Failed to set I2C address" << std::endl;
             return -1;
         }
         return 0;
     }

     void LIDARLite::configure(uint8_t configuration, uint8_t lidarliteAddress) {
         uint8_t sigCountMax = 0x80;
         uint8_t acqConfigReg = 0x08;
         uint8_t refCountMax = 0x05;
         uint8_t thresholdBypass = 0x00;

         switch (configuration) {
             case 0: // Default
                 sigCountMax = 0x80;
                 acqConfigReg = 0x08;
                 refCountMax = 0x05;
                 thresholdBypass = 0x00;
                 break;
             case 1: // High speed
                 sigCountMax = 0x1d;
                 acqConfigReg = 0x08;
                 refCountMax = 0x03;
                 thresholdBypass = 0x00;
                 break;
             case 2: // High accuracy
                 sigCountMax = 0xff;
                 acqConfigReg = 0x00;
                 refCountMax = 0x0f;
                 thresholdBypass = 0x00;
                 break;
         }

         i2cWrite(LLv3_SIG_CNT_VAL, &sigCountMax, 1, lidarliteAddress);
         i2cWrite(LLv3_ACQ_CONFIG, &acqConfigReg, 1, lidarliteAddress);
         i2cWrite(LLv3_REF_CNT_VAL, &refCountMax, 1, lidarliteAddress);
         i2cWrite(LLv3_THRESH_BYPASS, &thresholdBypass, 1, lidarliteAddress);
     }

     void LIDARLite::setI2Caddr(uint8_t newAddress, uint8_t disableDefault, uint8_t lidarliteAddress) {
         uint8_t dataBytes[2];
         i2cRead((LLv3_UNIT_ID_HIGH | 0x80), dataBytes, 2, lidarliteAddress);
         i2cWrite(LLv3_I2C_ID_HIGH, dataBytes, 2, lidarliteAddress);
         i2cWrite(LLv3_I2C_SEC_ADR, &newAddress, 1, lidarliteAddress);
         if (disableDefault) {
             uint8_t disable = 0x00;
             i2cWrite(LLv3_I2C_CONFIG, &disable, 1, lidarliteAddress);
         }
     }

     void LIDARLite::takeRange(uint8_t lidarliteAddress) {
         uint8_t commandByte = 0x04;
         i2cWrite(LLv3_ACQ_CMD, &commandByte, 1, lidarliteAddress);
     }

     void LIDARLite::waitForBusy(uint8_t lidarliteAddress) {
         uint8_t busyFlag;
         do {
             busyFlag = getBusyFlag(lidarliteAddress);
         } while (busyFlag);
     }

     uint8_t LIDARLite::getBusyFlag(uint8_t lidarliteAddress) {
         uint8_t statusByte = 0;
         i2cRead(LLv3_STATUS, &statusByte, 1, lidarliteAddress);
         return statusByte & 0x01;
     }

     uint16_t LIDARLite::readDistance(uint8_t lidarliteAddress) {
         uint8_t distBytes[2];
         i2cRead((LLv3_DISTANCE | 0x80), distBytes, 2, lidarliteAddress);
         return ((uint16_t)distBytes[0] << 8) + distBytes[1];
     }

     int32_t LIDARLite::i2cWrite(uint8_t regAddr, uint8_t *dataBytes, uint8_t numBytes, uint8_t lidarliteAddress) {
         uint8_t buffer[32];
         buffer[0] = regAddr;
         for (uint8_t i = 0; i < numBytes; i++) {
             buffer[i + 1] = dataBytes[i];
         }
         int32_t result = write(file_i2c, buffer, numBytes + 1);
         if (result != numBytes + 1) {
             std::cerr << "I2C write failed" << std::endl;
             return -1;
         }
         return 0;
     }

     int32_t LIDARLite::i2cRead(uint8_t regAddr, uint8_t *dataBytes, uint8_t numBytes, uint8_t lidarliteAddress) {
         uint8_t buffer = regAddr;
         write(file_i2c, &buffer, 1);
         int32_t result = read(file_i2c, dataBytes, numBytes);
         if (result != numBytes) {
             std::cerr << "I2C read failed" << std::endl;
             return -1;
         }
         return 0;
     }

     void LIDARLite::correlationRecordRead(int16_t *correlationArray, uint16_t numberOfReadings, uint8_t lidarliteAddress) {
         uint8_t corrData[2];
         for (uint16_t i = 0; i < numberOfReadings; i++) {
             i2cRead((LLv3_CORR_DATA | 0x80), corrData, 2, lidarliteAddress);
             correlationArray[i] = ((int16_t)corrData[0] << 8) + corrData[1];
         }
     }