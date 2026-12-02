#ifndef CLOCK_APP_H
#define CLOCK_APP_H

#include <stdbool.h>
#include <stdint.h>

#include "uart_protocol.h"

typedef struct {
  uint16_t year;
  uint8_t month;
  uint8_t day;
  uint8_t weekday;
  uint8_t hour;
  uint8_t minute;
  uint8_t second;
} ClockTime;

void ClockApp_Init(void);
void ClockApp_UartRxIRQ(uint8_t byte);
void ClockApp_UartErrorIRQ(void);
void ClockApp_Task(void);
void ClockApp_TickSecond(void);
void ClockApp_ButtonIRQ(uint16_t gpio_pin);
void ClockApp_ReportEnvironment(uint32_t sequence, int16_t temperature_x10,
                                uint16_t humidity_x10);
void ClockApp_ReportSensorError(uint8_t status, uint32_t failures);
bool ClockApp_GetTime(ClockTime *time);
uint32_t ClockApp_Revision(void);
const UartProtocol *ClockApp_Protocol(void);

#endif
