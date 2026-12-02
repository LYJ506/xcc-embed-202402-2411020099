#include <stdio.h>
#include <string.h>

#include "device_protocol.h"

static int failures = 0;

#define CHECK(condition)                                                       \
  do {                                                                         \
    if (!(condition)) {                                                        \
      (void)fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__,           \
                    #condition);                                               \
      failures++;                                                              \
    }                                                                          \
  } while (0)

static void test_environment_line(void) {
  char line[DEVICE_PROTOCOL_LINE_SIZE];
  const DeviceDateTime time = {2026U, 12U, 1U, 2U, 13U, 2U, 22U};
  const size_t size = DeviceProtocol_FormatEnvironment(
      line, sizeof(line), 17U, 235, 620U, &time);

  CHECK(size > 0U);
  CHECK(strcmp(line, "ENV,17,235,620,OK,2026-12-01 13:02:22\r\n") == 0);
}

static void test_negative_temperature_and_sensor_error(void) {
  char line[DEVICE_PROTOCOL_LINE_SIZE];
  const DeviceDateTime time = {2026U, 1U, 2U, 5U, 3U, 4U, 5U};

  CHECK(DeviceProtocol_FormatEnvironment(line, sizeof(line), 8U, -45, 350U,
                                         &time) > 0U);
  CHECK(strstr(line, ",8,-45,350,OK,") != 0);
  CHECK(DeviceProtocol_FormatSensorError(line, sizeof(line), 3U, 12U) > 0U);
  CHECK(strcmp(line, "ERR,SENSOR,3,12\r\n") == 0);
}

static void test_ack_and_time_results(void) {
  char line[DEVICE_PROTOCOL_LINE_SIZE];
  const DeviceDateTime time = {2026U, 12U, 1U, 2U, 13U, 2U, 22U};

  CHECK(DeviceProtocol_FormatAck(line, sizeof(line), 9U, false) > 0U);
  CHECK(strcmp(line, "ACK,9,INVALID\r\n") == 0);
  CHECK(DeviceProtocol_FormatAck(line, sizeof(line), 10U, true) > 0U);
  CHECK(strcmp(line, "ACK,10,VALID\r\n") == 0);
  CHECK(DeviceProtocol_FormatTimeResult(line, sizeof(line), true, 0, &time) >
        0U);
  CHECK(strcmp(line, "TIME,OK,2026-12-01 13:02:22\r\n") == 0);
  CHECK(DeviceProtocol_FormatTimeResult(line, sizeof(line), false,
                                        "INVALID_DATE", &time) > 0U);
  CHECK(strcmp(line, "TIME,ERR,INVALID_DATE,2026-12-01 13:02:22\r\n") == 0);
}

static void test_date_validation(void) {
  const DeviceDateTime valid = {2024U, 2U, 29U, 4U, 23U, 59U, 59U};
  const DeviceDateTime non_leap = {2026U, 2U, 29U, 7U, 0U, 0U, 0U};
  const DeviceDateTime bad_weekday = {2026U, 12U, 1U, 0U, 0U, 0U, 0U};
  const DeviceDateTime bad_second = {2026U, 12U, 1U, 2U, 0U, 0U, 60U};

  CHECK(DeviceProtocol_DateTimeValid(&valid));
  CHECK(!DeviceProtocol_DateTimeValid(&non_leap));
  CHECK(!DeviceProtocol_DateTimeValid(&bad_weekday));
  CHECK(!DeviceProtocol_DateTimeValid(&bad_second));
}

static void test_small_buffer_is_rejected(void) {
  char line[8];
  const DeviceDateTime time = {2026U, 12U, 1U, 2U, 13U, 2U, 22U};

  CHECK(DeviceProtocol_FormatEnvironment(line, sizeof(line), 1U, 200, 500U,
                                         &time) == 0U);
}

int main(void) {
  test_environment_line();
  test_negative_temperature_and_sensor_error();
  test_ack_and_time_results();
  test_date_validation();
  test_small_buffer_is_rejected();

  if (failures != 0) {
    (void)fprintf(stderr, "%d firmware protocol test(s) failed\n", failures);
    return 1;
  }
  (void)printf("business protocol tests: PASS\n");
  return 0;
}
