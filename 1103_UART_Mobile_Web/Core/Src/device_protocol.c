#include "device_protocol.h"

#include <stdio.h>

static bool IsLeapYear(uint16_t year) {
  return (year % 4U == 0U && year % 100U != 0U) || year % 400U == 0U;
}

static size_t FinishLine(char *buffer, size_t capacity, int required) {
  if (buffer == 0 || capacity == 0U || required < 0 ||
      (size_t)required >= capacity) {
    return 0U;
  }
  return (size_t)required;
}

bool DeviceProtocol_DateTimeValid(const DeviceDateTime *time) {
  static const uint8_t days[12] = {
      31U, 28U, 31U, 30U, 31U, 30U, 31U, 31U, 30U, 31U, 30U, 31U};
  uint8_t days_in_month;

  if (time == 0 || time->year < 2000U || time->year > 2099U ||
      time->month < 1U || time->month > 12U || time->weekday < 1U ||
      time->weekday > 7U || time->hour > 23U || time->minute > 59U ||
      time->second > 59U) {
    return false;
  }
  days_in_month = days[time->month - 1U];
  if (time->month == 2U && IsLeapYear(time->year)) {
    days_in_month = 29U;
  }
  return time->day >= 1U && time->day <= days_in_month;
}

size_t DeviceProtocol_FormatEnvironment(char *buffer, size_t capacity,
                                        uint32_t sequence,
                                        int16_t temperature_x10,
                                        uint16_t humidity_x10,
                                        const DeviceDateTime *time) {
  int required;
  if (time == 0) {
    return 0U;
  }
  required = snprintf(
      buffer, capacity,
      "ENV,%lu,%d,%u,OK,%04u-%02u-%02u %02u:%02u:%02u\r\n",
      (unsigned long)sequence, (int)temperature_x10, (unsigned)humidity_x10,
      (unsigned)time->year, (unsigned)time->month, (unsigned)time->day,
      (unsigned)time->hour, (unsigned)time->minute, (unsigned)time->second);
  return FinishLine(buffer, capacity, required);
}

size_t DeviceProtocol_FormatSensorError(char *buffer, size_t capacity,
                                        uint8_t status, uint32_t failures) {
  int required =
      snprintf(buffer, capacity, "ERR,SENSOR,%u,%lu\r\n", (unsigned)status,
               (unsigned long)failures);
  return FinishLine(buffer, capacity, required);
}

size_t DeviceProtocol_FormatAck(char *buffer, size_t capacity, uint32_t frame,
                                bool valid) {
  int required = snprintf(buffer, capacity, "ACK,%lu,%s\r\n",
                          (unsigned long)frame,
                          valid ? "VALID" : "INVALID");
  return FinishLine(buffer, capacity, required);
}

size_t DeviceProtocol_FormatTimeResult(char *buffer, size_t capacity, bool ok,
                                       const char *reason,
                                       const DeviceDateTime *time) {
  int required;
  if (time == 0) {
    return 0U;
  }
  if (ok) {
    required = snprintf(buffer, capacity, "TIME,OK,%04u-%02u-%02u %02u:%02u:%02u\r\n",
                        (unsigned)time->year, (unsigned)time->month,
                        (unsigned)time->day, (unsigned)time->hour,
                        (unsigned)time->minute, (unsigned)time->second);
  } else {
    required = snprintf(
        buffer, capacity, "TIME,ERR,%s,%04u-%02u-%02u %02u:%02u:%02u\r\n",
        (reason != 0 && reason[0] != '\0') ? reason : "INVALID_DATE",
        (unsigned)time->year, (unsigned)time->month, (unsigned)time->day,
        (unsigned)time->hour, (unsigned)time->minute, (unsigned)time->second);
  }
  return FinishLine(buffer, capacity, required);
}
