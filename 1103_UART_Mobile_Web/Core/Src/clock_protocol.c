#include "clock_protocol.h"

static bool ClockProtocol_IsLeapYear(uint16_t year) {
  return (year % 4U == 0U && year % 100U != 0U) || year % 400U == 0U;
}

uint8_t ClockProtocol_DaysInMonth(uint16_t full_year, uint8_t month) {
  static const uint8_t days[12] = {
      31U, 28U, 31U, 30U, 31U, 30U, 31U, 31U, 30U, 31U, 30U, 31U};

  if (month < 1U || month > 12U) {
    return 0U;
  }
  if (month == 2U && ClockProtocol_IsLeapYear(full_year)) {
    return 29U;
  }
  return days[month - 1U];
}

bool ClockProtocol_IsValid(const uint8_t packet[CLOCK_PROTOCOL_SIZE]) {
  uint16_t full_year;

  if (packet == 0) {
    return false;
  }

  full_year = (uint16_t)(2000U + packet[0]);
  if (full_year > 2099U) {
    return false;
  }
  if (packet[3] < 1U || packet[3] > 7U) {
    return false;
  }
  if (packet[4] > 23U || packet[5] > 59U || packet[6] > 59U) {
    return false;
  }
  return packet[2] >= 1U &&
         packet[2] <= ClockProtocol_DaysInMonth(full_year, packet[1]);
}

const char *WeekdayName(uint8_t one_based_weekday) {
  static const char *const names[7] = {
      "Monday", "Tuesday", "Wednesday", "Thursday",
      "Friday", "Saturday", "Sunday"};

  if (one_based_weekday < 1U || one_based_weekday > 7U) {
    return 0;
  }
  return names[one_based_weekday - 1U];
}
