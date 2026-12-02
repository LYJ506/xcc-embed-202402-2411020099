#include "uart_protocol.h"

static uint8_t UartProtocol_Next(uint8_t index) {
  index++;
  if (index == UART_PROTOCOL_QUEUE_CAPACITY) {
    index = 0U;
  }
  return index;
}

void UartProtocol_Init(UartProtocol *protocol) {
  uint8_t index;

  if (protocol == 0) {
    return;
  }
  protocol->head = 0U;
  protocol->tail = 0U;
  for (index = 0U; index < UART_PROTOCOL_QUEUE_CAPACITY; ++index) {
    protocol->queue[index] = 0U;
  }
  for (index = 0U; index < CLOCK_PROTOCOL_SIZE; ++index) {
    protocol->packet[index] = 0U;
  }
  protocol->position = 0U;
  protocol->received_bytes = 0U;
  protocol->frames = 0U;
  protocol->rejected = 0U;
  protocol->overflows = 0U;
  protocol->reception_errors = 0U;
  protocol->resync_markers = 0U;
}

bool UartProtocol_EnqueueIrq(UartProtocol *protocol, uint8_t byte) {
  uint8_t head;
  uint8_t next;

  if (protocol == 0) {
    return false;
  }

  head = protocol->head;
  next = UartProtocol_Next(head);
  if (next == protocol->tail) {
    protocol->overflows++;
    return false;
  }

  protocol->queue[head] = byte;
  protocol->head = next;
  protocol->received_bytes++;
  return true;
}

bool UartProtocol_Pop(UartProtocol *protocol, uint8_t *byte) {
  uint8_t tail;

  if (protocol == 0 || byte == 0) {
    return false;
  }

  tail = protocol->tail;
  if (tail == protocol->head) {
    return false;
  }

  *byte = protocol->queue[tail];
  protocol->tail = UartProtocol_Next(tail);
  return true;
}

UartProtocolResult UartProtocol_AcceptByte(UartProtocol *protocol, uint8_t byte,
                                            uint8_t published[CLOCK_PROTOCOL_SIZE]) {
  if (protocol == 0 || published == 0) {
    return UART_PROTOCOL_NONE;
  }
  if (byte == 0xFFU) {
    protocol->position = 0U;
    protocol->resync_markers++;
    return UART_PROTOCOL_RESYNC;
  }
  if (protocol->position >= CLOCK_PROTOCOL_SIZE) {
    protocol->position = 0U;
  }

  protocol->packet[protocol->position++] = byte;

  if (protocol->position < CLOCK_PROTOCOL_SIZE) {
    return UART_PROTOCOL_NONE;
  }

  protocol->position = 0U;
  protocol->frames++;
  if (ClockProtocol_IsValid(protocol->packet)) {
    uint8_t index;
    for (index = 0U; index < CLOCK_PROTOCOL_SIZE; ++index) {
      published[index] = protocol->packet[index];
    }
    return UART_PROTOCOL_VALID;
  }

  protocol->rejected++;
  return UART_PROTOCOL_INVALID;
}

void UartProtocol_ResetGroup(UartProtocol *protocol) {
  if (protocol != 0) {
    protocol->position = 0U;
  }
}
