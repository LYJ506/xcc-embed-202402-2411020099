#include "display.h"

#include <stdio.h>
#include <string.h>

#include "clock_app.h"
#include "dht11.h"
#include "lcd.h"

#define TITLE_TEXT "USART Clock + DHT11 Monitor"
#define TITLE_SIZE 16U
#define TEXT_WIDTH(size) ((size) / 2U)

typedef struct {
  uint32_t frames;
  uint32_t rejected;
  uint32_t reception_errors;
  uint32_t overflows;
} UartDisplayStatus;

typedef struct {
  UartDisplayStatus uart;
  DHT11_State dht;
  ClockTime clock;
} DisplaySnapshot;

static DisplaySnapshot previous;
static uint32_t previous_revision = 0xFFFFFFFFUL;

static uint16_t CenteredX(const char *text, uint8_t size) {
  uint16_t width = (uint16_t)(strlen(text) * TEXT_WIDTH(size));
  if (width >= lcddev.width) {
    return 0U;
  }
  return (uint16_t)((lcddev.width - width) / 2U);
}

static void DrawStaticLayout(void) {
  LCD_Clear(WHITE);
  LCD_Fill(0U, 120U, lcddev.width, lcddev.height, BLUE);
  LCD_ShowString(CenteredX(TITLE_TEXT, TITLE_SIZE), 24U,
                 (const u8 *)TITLE_TEXT, BLUE, WHITE, TITLE_SIZE, 0U);
}

static void DrawTime(const ClockTime *clock) {
  char text[16];
  (void)snprintf(text, sizeof(text), " %02u:%02u:%02u ", clock->hour,
                 clock->minute, clock->second);
  LCD_ShowString(CenteredX(text, 32U), 64U, (const u8 *)text, RED, GREEN, 32U,
                 0U);
}

static void DrawDate(const ClockTime *clock) {
  char text[32];
  const char *weekday;

  LCD_Fill(0U, 100U, lcddev.width, 116U, WHITE);
  weekday = WeekdayName(clock->weekday);
  if (weekday == NULL) {
    weekday = "Invalid";
  }
  (void)snprintf(text, sizeof(text), "%04u-%02u-%02u %s", clock->year,
                 clock->month, clock->day, weekday);
  LCD_ShowString(CenteredX(text, 16U), 100U, (const u8 *)text, BLUE, WHITE, 16U,
                 0U);
}

static void DrawTemperature(void) {
  char text[32];
  if (dht11.valid != 0U) {
    uint8_t fraction = (uint8_t)(dht11.raw[3] & 0x7FU);
    if (fraction > 9U) {
      fraction = 0U;
    }
    (void)snprintf(text, sizeof(text), "Temp : %s%u.%u C",
                   ((dht11.raw[3] & 0x80U) != 0U) ? "-" : "", dht11.raw[2],
                   fraction);
  } else {
    (void)snprintf(text, sizeof(text), "Temp : --.- C");
  }
  LCD_ShowString(16U, 120U, (const u8 *)text, WHITE, BLUE, 24U, 0U);
}

static void DrawHumidity(void) {
  char text[32];
  if (dht11.valid != 0U) {
    uint8_t fraction = dht11.raw[1];
    if (fraction > 9U) {
      fraction = 0U;
    }
    (void)snprintf(text, sizeof(text), "Hum  : %u.%u %%RH", dht11.raw[0],
                   fraction);
  } else {
    (void)snprintf(text, sizeof(text), "Hum  : --.- %%RH");
  }
  LCD_ShowString(16U, 144U, (const u8 *)text, WHITE, BLUE, 24U, 0U);
}

static void DrawDhtStatus(void) {
  char text[40];
  const char *cause = "OK";

  if (dht11.attempts == 0U) {
    (void)snprintf(text, sizeof(text), "DHT11: STARTING (2.1 s)");
  } else if (dht11.busy != 0U) {
    (void)snprintf(text, sizeof(text), "DHT11: MEASURING...");
  } else if (dht11.status == 1U) {
    cause = "TIMEOUT";
  } else if (dht11.status == 2U) {
    cause = "PULSE";
  } else if (dht11.status == 3U) {
    cause = "CHECKSUM";
  }

  if (dht11.attempts != 0U && dht11.busy == 0U && dht11.status == 0U) {
    (void)snprintf(text, sizeof(text), "DHT11: OK S=%lu F=%lu",
                   (unsigned long)dht11.successes,
                   (unsigned long)dht11.failures);
  } else if (dht11.attempts != 0U && dht11.busy == 0U) {
    (void)snprintf(text, sizeof(text), "DHT11: %s F=%lu C=%lu%s", cause,
                   (unsigned long)dht11.failures,
                   (unsigned long)dht11.consecutive_failures,
                   (dht11.valid != 0U) ? " KEEP" : "");
  }

  LCD_ShowString(16U, 208U, (const u8 *)text, WHITE, BLUE, 16U, 0U);
}

static void DrawUartStatus(void) {
  char text[40];
  const UartProtocol *protocol = ClockApp_Protocol();
  (void)snprintf(text, sizeof(text), "UART F=%lu R=%lu E=%lu O=%lu",
                 (unsigned long)protocol->frames,
                 (unsigned long)protocol->rejected,
                 (unsigned long)protocol->reception_errors,
                 (unsigned long)protocol->overflows);
  LCD_ShowString(16U, 184U, (const u8 *)text, WHITE, BLUE, 16U, 0U);
}

static bool ClockChanged(const ClockTime *a, const ClockTime *b) {
  return a->year != b->year || a->month != b->month || a->day != b->day ||
         a->weekday != b->weekday || a->hour != b->hour ||
         a->minute != b->minute || a->second != b->second;
}

static bool DateChanged(const ClockTime *a, const ClockTime *b) {
  return a->year != b->year || a->month != b->month || a->day != b->day ||
         a->weekday != b->weekday;
}

static bool DhtChanged(const DHT11_State *a, const DHT11_State *b) {
  return a->attempts != b->attempts || a->successes != b->successes ||
         a->failures != b->failures || a->status != b->status ||
         a->busy != b->busy || a->valid != b->valid ||
         a->raw[0] != b->raw[0] ||
         a->raw[1] != b->raw[1] || a->raw[2] != b->raw[2] ||
         a->raw[3] != b->raw[3];
}

static bool UartChanged(const UartDisplayStatus *a,
                        const UartDisplayStatus *b) {
  return a->frames != b->frames || a->rejected != b->rejected ||
         a->reception_errors != b->reception_errors ||
         a->overflows != b->overflows;
}

void Display_Init(void) {
  memset(&previous, 0, sizeof(previous));
  previous_revision = 0xFFFFFFFFUL;
  previous.dht.attempts = 0xFFFFFFFFUL;
  previous.uart.frames = 0xFFFFFFFFUL;
  DrawStaticLayout();
  Display_Task();
}

void Display_Task(void) {
  DisplaySnapshot current;
  uint32_t revision = ClockApp_Revision();

  current.dht = dht11;
  current.uart.frames = ClockApp_Protocol()->frames;
  current.uart.rejected = ClockApp_Protocol()->rejected;
  current.uart.reception_errors = ClockApp_Protocol()->reception_errors;
  current.uart.overflows = ClockApp_Protocol()->overflows;

  if (revision != previous_revision) {
    (void)ClockApp_GetTime(&current.clock);
    if (ClockChanged(&current.clock, &previous.clock)) {
      DrawTime(&current.clock);
    }
    if (DateChanged(&current.clock, &previous.clock)) {
      DrawDate(&current.clock);
    }
    previous.clock = current.clock;
    previous_revision = revision;
  }

  if (DhtChanged(&current.dht, &previous.dht)) {
    if (current.dht.valid != previous.dht.valid ||
        current.dht.raw[0] != previous.dht.raw[0] ||
        current.dht.raw[1] != previous.dht.raw[1] ||
        current.dht.raw[2] != previous.dht.raw[2] ||
        current.dht.raw[3] != previous.dht.raw[3] ||
        current.dht.successes != previous.dht.successes) {
      DrawHumidity();
      DrawTemperature();
    }
    if (current.dht.attempts != previous.dht.attempts ||
        current.dht.status != previous.dht.status ||
        current.dht.busy != previous.dht.busy ||
        current.dht.failures != previous.dht.failures ||
        current.dht.successes != previous.dht.successes) {
      DrawDhtStatus();
    }
    previous.dht = current.dht;
  }

  if (UartChanged(&current.uart, &previous.uart)) {
    DrawUartStatus();
    previous.uart = current.uart;
  }
}
