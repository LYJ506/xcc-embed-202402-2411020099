#include <stdint.h>
#include <stdio.h>

#include "uart_protocol.h"

static unsigned failures;

#define CHECK(condition)                                                       \
  do {                                                                         \
    if (!(condition)) {                                                        \
      printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #condition);              \
      ++failures;                                                              \
    }                                                                          \
  } while (0)

static void test_queue_holds_127_bytes_and_reports_overflow(void) {
  UartProtocol protocol;
  uint8_t value;
  uint16_t index;

  UartProtocol_Init(&protocol);
  for (index = 0U; index < 127U; ++index) {
    CHECK(UartProtocol_EnqueueIrq(&protocol, (uint8_t)index));
  }
  CHECK(!UartProtocol_EnqueueIrq(&protocol, 0xEEU));
  CHECK(protocol.overflows == 1U);
  CHECK(protocol.received_bytes == 127U);

  for (index = 0U; index < 127U; ++index) {
    CHECK(UartProtocol_Pop(&protocol, &value));
    CHECK(value == (uint8_t)index);
  }
  CHECK(!UartProtocol_Pop(&protocol, &value));
}

static void test_queue_wraps_after_being_emptied(void) {
  UartProtocol protocol;
  uint8_t value;
  uint16_t index;

  UartProtocol_Init(&protocol);
  for (index = 0U; index < 100U; ++index) {
    CHECK(UartProtocol_EnqueueIrq(&protocol, (uint8_t)index));
  }
  for (index = 0U; index < 100U; ++index) {
    CHECK(UartProtocol_Pop(&protocol, &value));
    CHECK(value == (uint8_t)index);
  }
  for (index = 0U; index < 127U; ++index) {
    CHECK(UartProtocol_EnqueueIrq(&protocol, (uint8_t)(index + 1U)));
  }
  CHECK(!UartProtocol_EnqueueIrq(&protocol, 0x55U));
}

static void test_complete_valid_packet_is_published_once(void) {
  UartProtocol protocol;
  const uint8_t packet[7] = {0x1A, 0x0B, 0x1C, 0x06, 0x09, 0x29, 0x21};
  uint8_t published[7] = {0};
  uint8_t index;
  bool packets_match = true;
  UartProtocolResult result = UART_PROTOCOL_NONE;

  UartProtocol_Init(&protocol);
  for (index = 0U; index < 7U; ++index) {
    result = UartProtocol_AcceptByte(&protocol, packet[index], published);
    if (index < 6U) {
      CHECK(result == UART_PROTOCOL_NONE);
    }
  }
  CHECK(result == UART_PROTOCOL_VALID);
  for (index = 0U; index < 7U; ++index) {
    packets_match = packets_match && packet[index] == published[index];
  }
  CHECK(packets_match);
  CHECK(protocol.frames == 1U);
  CHECK(protocol.rejected == 0U);
  CHECK(protocol.position == 0U);
}

static void test_invalid_packet_is_rejected_and_group_resets(void) {
  UartProtocol protocol;
  const uint8_t invalid[7] = {0x1A, 0x0D, 0x1C, 0x06, 0x09, 0x29, 0x21};
  const uint8_t valid[7] = {0x1A, 0x0B, 0x1C, 0x06, 0x09, 0x29, 0x21};
  uint8_t published[7] = {0};
  uint8_t index;
  UartProtocolResult result = UART_PROTOCOL_NONE;

  UartProtocol_Init(&protocol);
  for (index = 0U; index < 7U; ++index) {
    result = UartProtocol_AcceptByte(&protocol, invalid[index], published);
  }
  CHECK(result == UART_PROTOCOL_INVALID);
  CHECK(protocol.frames == 1U);
  CHECK(protocol.rejected == 1U);
  CHECK(protocol.position == 0U);

  for (index = 0U; index < 6U; ++index) {
    result = UartProtocol_AcceptByte(&protocol, valid[index], published);
  }
  CHECK(result == UART_PROTOCOL_NONE);
  result = UartProtocol_AcceptByte(&protocol, valid[6], published);
  CHECK(result == UART_PROTOCOL_VALID);
  CHECK(protocol.frames == 2U);
}

static void test_ff_resynchronizes_from_every_one_to_six_byte_offset(void) {
  const uint8_t valid[7] = {0x1A, 0x0B, 0x1C, 0x06, 0x09, 0x29, 0x21};
  uint8_t offset;

  for (offset = 1U; offset <= 6U; offset++) {
    UartProtocol protocol;
    uint8_t published[7] = {0};
    uint8_t index;
    UartProtocolResult result = UART_PROTOCOL_NONE;

    UartProtocol_Init(&protocol);
    for (index = 0U; index < offset; ++index) {
      (void)UartProtocol_AcceptByte(&protocol, (uint8_t)(0x40U + index),
                                    published);
    }
    CHECK(protocol.position == offset);
    CHECK(UartProtocol_AcceptByte(&protocol, 0xFFU, published) ==
          UART_PROTOCOL_RESYNC);
    CHECK(protocol.position == 0U);
    CHECK(protocol.resync_markers == 1U);

    for (index = 0U; index < 7U; ++index) {
      result = UartProtocol_AcceptByte(&protocol, valid[index], published);
    }
    CHECK(result == UART_PROTOCOL_VALID);
  }
}

static void test_reset_discards_partial_group_only(void) {
  UartProtocol protocol;
  uint8_t published[7];

  UartProtocol_Init(&protocol);
  (void)UartProtocol_AcceptByte(&protocol, 0x1AU, published);
  (void)UartProtocol_AcceptByte(&protocol, 0x0BU, published);
  CHECK(protocol.position == 2U);
  UartProtocol_ResetGroup(&protocol);
  CHECK(protocol.position == 0U);
  CHECK(protocol.frames == 0U);
}

#if defined(_WIN32)
#define TEST_EXPORT __declspec(dllexport)
#else
#define TEST_EXPORT
#endif

TEST_EXPORT int RunUartProtocolTests(void) {
  test_queue_holds_127_bytes_and_reports_overflow();
  test_queue_wraps_after_being_emptied();
  test_complete_valid_packet_is_published_once();
  test_invalid_packet_is_rejected_and_group_resets();
  test_ff_resynchronizes_from_every_one_to_six_byte_offset();
  test_reset_discards_partial_group_only();

  if (failures != 0U) {
    printf("%u UART protocol test(s) failed\n", failures);
    return 1;
  }
  puts("all UART protocol tests passed");
  return 0;
}

#if !defined(TEST_LIBRARY)
int main(void) {
  return RunUartProtocolTests();
}
#endif
