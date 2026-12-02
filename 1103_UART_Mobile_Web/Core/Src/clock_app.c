#include "clock_app.h"

#include <stddef.h>

#include "device_protocol.h"
#include "main.h"
#include "usart.h"

#define BUTTON_DEBOUNCE_MS 20U
#define BUTTON_STATE_COUNT 3U

typedef struct {
  volatile uint8_t pending_mask;
  uint8_t debounce_mask;
  uint32_t edge_tick[BUTTON_STATE_COUNT];
  volatile uint32_t revision;
  uint16_t year;
  uint8_t month;
  uint8_t day;
  uint8_t weekday;
  uint8_t hour;
  uint8_t minute;
  uint8_t second;
  uint32_t frame;
  UartProtocol uart;
} ClockApp_State;

static ClockApp_State app;

static void ClockApp_ButtonTask(void);

static void ClockApp_DeviceTime(DeviceDateTime *time) {
  if (time == 0) {
    return;
  }
  HAL_NVIC_DisableIRQ(TIM6_DAC_IRQn);
  time->year = app.year;
  time->month = app.month;
  time->day = app.day;
  time->weekday = app.weekday;
  time->hour = app.hour;
  time->minute = app.minute;
  time->second = app.second;
  HAL_NVIC_EnableIRQ(TIM6_DAC_IRQn);
}

static void ClockApp_SendLine(const char *line, size_t length) {
  if (line != 0 && length != 0U) {
    (void)HAL_UART_Transmit(&huart1, (uint8_t *)line, (uint16_t)length, 30U);
  }
}

static void ClockApp_CommitPacket(const uint8_t packet[CLOCK_PROTOCOL_SIZE]) {
  HAL_NVIC_DisableIRQ(TIM6_DAC_IRQn);
  app.year = (uint16_t)(2000U + packet[0]);
  app.month = packet[1];
  app.day = packet[2];
  app.weekday = packet[3];
  app.hour = packet[4];
  app.minute = packet[5];
  app.second = packet[6];
  app.revision++;
  HAL_NVIC_EnableIRQ(TIM6_DAC_IRQn);
}

static void ClockApp_Adjust(uint8_t channel) {
  HAL_NVIC_DisableIRQ(TIM6_DAC_IRQn);
  if (channel == 0U) {
    app.hour++;
    if (app.hour == 24U) {
      app.hour = 0U;
    }
  } else if (channel == 1U) {
    app.minute++;
    if (app.minute == 60U) {
      app.minute = 0U;
    }
  } else {
    app.second++;
    if (app.second == 60U) {
      app.second = 0U;
    }
  }
  app.revision++;
  HAL_NVIC_EnableIRQ(TIM6_DAC_IRQn);
}

void ClockApp_Init(void) {
  UartProtocol_Init(&app.uart);
  app.pending_mask = 0U;
  app.debounce_mask = 0U;
  app.revision = 0U;
  app.frame = 0U;

  /* Keep the Chapter 11 reset values so the clock behavior remains familiar. */
  app.year = 2022U;
  app.month = 5U;
  app.day = 9U;
  app.weekday = 1U;
  app.hour = 9U;
  app.minute = 30U;
  app.second = 25U;
}

void ClockApp_UartRxIRQ(uint8_t byte) {
  (void)UartProtocol_EnqueueIrq(&app.uart, byte);
}

void ClockApp_UartErrorIRQ(void) {
  app.uart.reception_errors++;
}

void ClockApp_Task(void) {
  uint8_t byte;
  uint8_t packet[CLOCK_PROTOCOL_SIZE];
  char line[DEVICE_PROTOCOL_LINE_SIZE];
  size_t length;
  UartProtocolResult result;

  ClockApp_ButtonTask();
  if (!UartProtocol_Pop(&app.uart, &byte)) {
    return;
  }

  result = UartProtocol_AcceptByte(&app.uart, byte, packet);
  if (result == UART_PROTOCOL_NONE || result == UART_PROTOCOL_RESYNC) {
    return;
  }

  app.frame++;
  length = DeviceProtocol_FormatAck(line, sizeof(line), app.frame,
                                    result == UART_PROTOCOL_VALID);
  ClockApp_SendLine(line, length);

  if (result == UART_PROTOCOL_VALID) {
    DeviceDateTime time;
    ClockApp_CommitPacket(packet);
    ClockApp_DeviceTime(&time);
    length = DeviceProtocol_FormatTimeResult(
        line, sizeof(line), true, 0, &time);
  } else {
    DeviceDateTime time;
    ClockApp_DeviceTime(&time);
    length = DeviceProtocol_FormatTimeResult(
        line, sizeof(line), false, "INVALID_DATE", &time);
  }
  ClockApp_SendLine(line, length);
}

void ClockApp_TickSecond(void) {
  if (++app.second < 60U) {
    app.revision++;
    return;
  }

  app.second = 0U;
  if (++app.minute < 60U) {
    app.revision++;
    return;
  }

  app.minute = 0U;
  if (++app.hour == 24U) {
    app.hour = 0U;
  }
  app.revision++;
}

void ClockApp_ButtonIRQ(uint16_t gpio_pin) {
  if (gpio_pin == GPIO_PIN_0) {
    app.pending_mask |= 0x01U;
  } else if (gpio_pin == GPIO_PIN_1) {
    app.pending_mask |= 0x02U;
  } else if (gpio_pin == GPIO_PIN_2) {
    app.pending_mask |= 0x04U;
  }
}

void ClockApp_ReportEnvironment(uint32_t sequence, int16_t temperature_x10,
                                uint16_t humidity_x10) {
  DeviceDateTime time;
  char line[DEVICE_PROTOCOL_LINE_SIZE];
  size_t length;

  ClockApp_DeviceTime(&time);
  length = DeviceProtocol_FormatEnvironment(line, sizeof(line), sequence,
                                             temperature_x10, humidity_x10,
                                             &time);
  ClockApp_SendLine(line, length);
}

void ClockApp_ReportSensorError(uint8_t status, uint32_t failures) {
  char line[DEVICE_PROTOCOL_LINE_SIZE];
  size_t length =
      DeviceProtocol_FormatSensorError(line, sizeof(line), status, failures);
  ClockApp_SendLine(line, length);
}

static void ClockApp_ButtonTask(void) {
  static const uint16_t pins[BUTTON_STATE_COUNT] = {
      GPIO_PIN_0, GPIO_PIN_1, GPIO_PIN_2};
  uint32_t now = HAL_GetTick();
  uint8_t index;

  for (index = 0U; index < BUTTON_STATE_COUNT; ++index) {
    uint8_t bit = (uint8_t)(1U << index);
    if ((app.pending_mask & bit) != 0U) {
      app.pending_mask &= (uint8_t)~bit;
      app.debounce_mask |= bit;
      app.edge_tick[index] = now;
    }

    if ((app.debounce_mask & bit) != 0U &&
        (uint32_t)(now - app.edge_tick[index]) >= BUTTON_DEBOUNCE_MS) {
      app.debounce_mask &= (uint8_t)~bit;
      if (HAL_GPIO_ReadPin(GPIOE, pins[index]) == GPIO_PIN_RESET) {
        ClockApp_Adjust(index);
      }
    }
  }
}

bool ClockApp_GetTime(ClockTime *time) {
  if (time == 0) {
    return false;
  }

  HAL_NVIC_DisableIRQ(TIM6_DAC_IRQn);
  time->year = app.year;
  time->month = app.month;
  time->day = app.day;
  time->weekday = app.weekday;
  time->hour = app.hour;
  time->minute = app.minute;
  time->second = app.second;
  HAL_NVIC_EnableIRQ(TIM6_DAC_IRQn);
  return true;
}

uint32_t ClockApp_Revision(void) {
  return app.revision;
}

const UartProtocol *ClockApp_Protocol(void) {
  return &app.uart;
}
