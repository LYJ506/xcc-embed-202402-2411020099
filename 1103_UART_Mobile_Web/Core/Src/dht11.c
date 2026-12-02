#include "dht11.h"

#define DHT11_START_DELAY_MS 2100U
#define DHT11_LOW_PULSE_MS 20U
#define DHT11_CAPTURE_TIMEOUT_MS 10U
#define DHT11_PULSE_COUNT 41U

volatile DHT11_State dht11;

static volatile uint32_t pulse_width[DHT11_PULSE_COUNT];
static volatile uint32_t rise_cycle;
static volatile uint8_t pulse_count;
static volatile uint8_t capture_armed;
static volatile uint8_t saw_falling;
static volatile uint8_t saw_rising;
static uint8_t capture_phase;
static uint32_t phase_tick;

/* Cortex-M4 bit-band alias for GPIOC ODR bit 13 (PC13). */
#define DQ_OUT                                                                \
  (*(volatile uint32_t *)(0x42000000UL +                                     \
                          ((GPIOC_BASE + 0x14UL - 0x40000000UL) * 32UL) +    \
                          13UL * 4UL))

static void DHT11_SetOutput(uint32_t level) {
  GPIO_InitTypeDef gpio = {0};
  HAL_GPIO_WritePin(GPIOC, GPIO_PIN_13, (level != 0U) ? GPIO_PIN_SET
                                                      : GPIO_PIN_RESET);
  gpio.Pin = GPIO_PIN_13;
  gpio.Mode = GPIO_MODE_OUTPUT_OD;
  gpio.Pull = GPIO_NOPULL;
  gpio.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(GPIOC, &gpio);
}

void DHT11_Init(void) {
  uint8_t index;

  CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
  DWT->CYCCNT = 0U;
  DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;

  DHT11_SetOutput(1U);
  HAL_NVIC_SetPriority(EXTI15_10_IRQn, 1U, 0U);
  HAL_NVIC_EnableIRQ(EXTI15_10_IRQn);
  phase_tick = HAL_GetTick();
  capture_phase = 0U;
  dht11.attempts = 0U;
  dht11.successes = 0U;
  dht11.failures = 0U;
  dht11.consecutive_failures = 0U;
  dht11.max_consecutive_failures = 0U;
  dht11.valid = 0U;
  dht11.status = 0U;
  dht11.busy = 0U;
  for (index = 0U; index < 5U; ++index) {
    dht11.raw[index] = 0U;
  }
}

void DHT11_EdgeIRQ(void) {
  uint32_t now = DWT->CYCCNT;

  if (capture_armed == 0U) {
    return;
  }

  if ((GPIOC->IDR & GPIO_PIN_13) != 0U) {
    if (saw_falling != 0U) {
      rise_cycle = now;
      saw_rising = 1U;
    }
  } else {
    saw_falling = 1U;
    if (saw_rising != 0U && pulse_count < DHT11_PULSE_COUNT) {
      pulse_width[pulse_count++] = now - rise_cycle;
      saw_rising = 0U;
    }
  }
}

static void DHT11_StartCapture(uint32_t now) {
  EXTI->IMR &= ~GPIO_PIN_13;
  capture_armed = 0U;
  DQ_OUT = 0U;
  DHT11_SetOutput(0U);
  phase_tick = now;
  capture_phase = 1U;
  dht11.attempts++;
  dht11.busy = 1U;
}

static void DHT11_ReleaseAndArm(uint32_t now) {
  GPIO_InitTypeDef gpio = {0};

  pulse_count = 0U;
  saw_falling = 0U;
  saw_rising = 0U;
  capture_armed = 1U;
  gpio.Pin = GPIO_PIN_13;
  gpio.Mode = GPIO_MODE_IT_RISING_FALLING;
  gpio.Pull = GPIO_NOPULL;
  gpio.Speed = GPIO_SPEED_FREQ_LOW;
  __HAL_GPIO_EXTI_CLEAR_IT(GPIO_PIN_13);
  HAL_GPIO_Init(GPIOC, &gpio);
  DQ_OUT = 1U;
  phase_tick = now;
  capture_phase = 2U;
}

static void DHT11_FinishCapture(void) {
  uint8_t raw[5] = {0};
  uint8_t status = 1U;
  uint32_t bit;
  uint32_t cycles_per_us = SystemCoreClock / 1000000UL;

  capture_armed = 0U;
  EXTI->IMR &= ~GPIO_PIN_13;

  if (pulse_count == DHT11_PULSE_COUNT) {
    status = 0U;
    for (bit = 0U; bit < 40U; ++bit) {
      uint32_t width_us = pulse_width[bit + 1U] / cycles_per_us;
      if (width_us < 15U || width_us > 100U) {
        status = 2U;
      }
      raw[bit / 8U] =
          (uint8_t)((raw[bit / 8U] << 1U) | ((width_us > 48U) ? 1U : 0U));
    }
    if ((uint8_t)(raw[0] + raw[1] + raw[2] + raw[3]) != raw[4]) {
      status = 3U;
    }
  }

  if (status == 0U) {
    uint8_t index;
    for (index = 0U; index < 5U; ++index) {
      dht11.raw[index] = raw[index];
    }
    dht11.valid = 1U;
    dht11.successes++;
    dht11.consecutive_failures = 0U;
  } else {
    dht11.failures++;
    dht11.consecutive_failures++;
    if (dht11.consecutive_failures > dht11.max_consecutive_failures) {
      dht11.max_consecutive_failures = dht11.consecutive_failures;
    }
  }

  dht11.status = status;
  dht11.busy = 0U;
  phase_tick = HAL_GetTick();
  capture_phase = 0U;
}

void DHT11_Task(void) {
  uint32_t now = HAL_GetTick();

  if (capture_phase == 0U) {
    if ((uint32_t)(now - phase_tick) >= DHT11_START_DELAY_MS) {
      DHT11_StartCapture(now);
    }
    return;
  }

  if (capture_phase == 1U) {
    if ((uint32_t)(now - phase_tick) >= DHT11_LOW_PULSE_MS) {
      DHT11_ReleaseAndArm(now);
    }
    return;
  }

  if (pulse_count < DHT11_PULSE_COUNT &&
      (uint32_t)(now - phase_tick) < DHT11_CAPTURE_TIMEOUT_MS) {
    return;
  }
  DHT11_FinishCapture();
}
