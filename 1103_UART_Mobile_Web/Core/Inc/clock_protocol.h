#ifndef CLOCK_PROTOCOL_H
#define CLOCK_PROTOCOL_H

#include <stdbool.h>
#include <stdint.h>

#define CLOCK_PROTOCOL_SIZE 7U

uint8_t ClockProtocol_DaysInMonth(uint16_t full_year, uint8_t month);
bool ClockProtocol_IsValid(const uint8_t packet[CLOCK_PROTOCOL_SIZE]);
const char *WeekdayName(uint8_t one_based_weekday);

#endif
