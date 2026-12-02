#include <stdint.h>
#include <stdio.h>

#include "clock_protocol.h"

static unsigned failures;

#define CHECK(condition)                                                     \
  do {                                                                       \
    if (!(condition)) {                                                      \
      printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #condition);            \
      ++failures;                                                            \
    }                                                                        \
  } while (0)

static void test_accepts_reference_packet(void) {
  const uint8_t packet[7] = {0x1A, 0x0B, 0x1C, 0x06, 0x09, 0x29, 0x21};
  CHECK(ClockProtocol_IsValid(packet));
}

static void test_rejects_invalid_month(void) {
  const uint8_t packet[7] = {0x1A, 0x0D, 0x1C, 0x06, 0x09, 0x29, 0x21};
  CHECK(!ClockProtocol_IsValid(packet));
}

static void test_rejects_february_30_in_common_year(void) {
  const uint8_t packet[7] = {0x1A, 0x02, 0x1E, 0x01, 0x09, 0x29, 0x21};
  CHECK(!ClockProtocol_IsValid(packet));
}

static void test_accepts_february_29_in_leap_year(void) {
  const uint8_t packet[7] = {0x00, 0x02, 0x1D, 0x02, 0x09, 0x29, 0x21};
  CHECK(ClockProtocol_IsValid(packet));
}

static void test_rejects_february_29_in_common_year(void) {
  const uint8_t packet[7] = {0x01, 0x02, 0x1D, 0x01, 0x09, 0x29, 0x21};
  CHECK(!ClockProtocol_IsValid(packet));
}

static void test_rejects_weekday_zero_and_eight(void) {
  const uint8_t weekday_zero[7] = {0x1A, 0x0B, 0x1C, 0x00, 0x09, 0x29, 0x21};
  const uint8_t weekday_eight[7] = {0x1A, 0x0B, 0x1C, 0x08, 0x09, 0x29, 0x21};
  CHECK(!ClockProtocol_IsValid(weekday_zero));
  CHECK(!ClockProtocol_IsValid(weekday_eight));
  CHECK(WeekdayName(1) != NULL);
  CHECK(WeekdayName(7) != NULL);
  CHECK(WeekdayName(0) == NULL);
  CHECK(WeekdayName(8) == NULL);
}

static void test_rejects_out_of_range_clock_fields(void) {
  const uint8_t hour_24[7] = {0x1A, 0x0B, 0x1C, 0x06, 0x18, 0x29, 0x21};
  const uint8_t minute_60[7] = {0x1A, 0x0B, 0x1C, 0x06, 0x09, 0x3C, 0x21};
  const uint8_t second_60[7] = {0x1A, 0x0B, 0x1C, 0x06, 0x09, 0x29, 0x3C};
  CHECK(!ClockProtocol_IsValid(hour_24));
  CHECK(!ClockProtocol_IsValid(minute_60));
  CHECK(!ClockProtocol_IsValid(second_60));
}

static void test_rejects_year_2100(void) {
  const uint8_t packet[7] = {0x64, 0x01, 0x01, 0x05, 0x00, 0x00, 0x00};
  CHECK(!ClockProtocol_IsValid(packet));
}

static void test_reports_days_in_each_month(void) {
  CHECK(ClockProtocol_DaysInMonth(2000, 2) == 29);
  CHECK(ClockProtocol_DaysInMonth(2026, 2) == 28);
  CHECK(ClockProtocol_DaysInMonth(2026, 4) == 30);
  CHECK(ClockProtocol_DaysInMonth(2026, 12) == 31);
  CHECK(ClockProtocol_DaysInMonth(2026, 0) == 0);
  CHECK(ClockProtocol_DaysInMonth(2026, 13) == 0);
}

#if defined(_WIN32)
#define TEST_EXPORT __declspec(dllexport)
#else
#define TEST_EXPORT
#endif

TEST_EXPORT int RunProtocolTests(void) {
  test_accepts_reference_packet();
  test_rejects_invalid_month();
  test_rejects_february_30_in_common_year();
  test_accepts_february_29_in_leap_year();
  test_rejects_february_29_in_common_year();
  test_rejects_weekday_zero_and_eight();
  test_rejects_out_of_range_clock_fields();
  test_rejects_year_2100();
  test_reports_days_in_each_month();

  if (failures != 0U) {
    printf("%u protocol test(s) failed\n", failures);
    return 1;
  }
  puts("all clock protocol tests passed");
  return 0;
}

#if !defined(TEST_LIBRARY)
int main(void) {
  return RunProtocolTests();
}
#endif
