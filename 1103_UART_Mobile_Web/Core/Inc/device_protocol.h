#ifndef DEVICE_PROTOCOL_H
#define DEVICE_PROTOCOL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define DEVICE_PROTOCOL_LINE_SIZE 96U
#define DEVICE_PROTOCOL_TIME_SIZE 7U

typedef struct {
  uint16_t year;
  uint8_t month;
  uint8_t day;
  uint8_t weekday;
  uint8_t hour;
  uint8_t minute;
  uint8_t second;
} DeviceDateTime;

size_t DeviceProtocol_FormatEnvironment(char *buffer, size_t capacity,
                                        uint32_t sequence,
                                        int16_t temperature_x10,
                                        uint16_t humidity_x10,
                                        const DeviceDateTime *time);
size_t DeviceProtocol_FormatSensorError(char *buffer, size_t capacity,
                                        uint8_t status, uint32_t failures);
size_t DeviceProtocol_FormatAck(char *buffer, size_t capacity, uint32_t frame,
                                bool valid);
size_t DeviceProtocol_FormatTimeResult(char *buffer, size_t capacity, bool ok,
                                       const char *reason,
                                       const DeviceDateTime *time);
bool DeviceProtocol_DateTimeValid(const DeviceDateTime *time);

#endif
