#ifndef UART_PROTOCOL_H
#define UART_PROTOCOL_H

#include <stdbool.h>
#include <stdint.h>

#include "clock_protocol.h"

#define UART_PROTOCOL_QUEUE_CAPACITY 128U

typedef enum {
  UART_PROTOCOL_NONE = 0,
  UART_PROTOCOL_VALID,
  UART_PROTOCOL_INVALID,
  UART_PROTOCOL_RESYNC
} UartProtocolResult;

typedef struct {
  volatile uint8_t head;
  volatile uint8_t tail;
  volatile uint8_t queue[UART_PROTOCOL_QUEUE_CAPACITY];
  uint8_t packet[CLOCK_PROTOCOL_SIZE];
  uint8_t position;
  volatile uint32_t received_bytes;
  volatile uint32_t frames;
  volatile uint32_t rejected;
  volatile uint32_t overflows;
  volatile uint32_t reception_errors;
  volatile uint32_t resync_markers;
} UartProtocol;

void UartProtocol_Init(UartProtocol *protocol);
bool UartProtocol_EnqueueIrq(UartProtocol *protocol, uint8_t byte);
bool UartProtocol_Pop(UartProtocol *protocol, uint8_t *byte);
UartProtocolResult UartProtocol_AcceptByte(UartProtocol *protocol, uint8_t byte,
                                            uint8_t published[CLOCK_PROTOCOL_SIZE]);
void UartProtocol_ResetGroup(UartProtocol *protocol);

#endif
