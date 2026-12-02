#ifndef DHT11_H
#define DHT11_H

#include "main.h"

typedef struct {
  uint32_t attempts;
  uint32_t successes;
  uint32_t failures;
  uint32_t consecutive_failures;
  uint32_t max_consecutive_failures;
  uint8_t raw[5];
  uint8_t valid;
  uint8_t status;
  uint8_t busy;
} DHT11_State;

void DHT11_Init(void);
void DHT11_Task(void);
void DHT11_EdgeIRQ(void);

extern volatile DHT11_State dht11;

#endif
