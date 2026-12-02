/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Main program body
  ******************************************************************************
  * @attention
  *
  * Copyright (c) 2022 STMicroelectronics.
  * All rights reserved.
  *
  * This software is licensed under terms that can be found in the LICENSE file
  * in the root directory of this software component.
  * If no LICENSE file comes with this software, it is provided AS-IS.
  *
  ******************************************************************************
  */
/* USER CODE END Header */
/* Includes ------------------------------------------------------------------*/
#include "main.h"
#include "tim.h"
#include "usart.h"
#include "gpio.h"
#include "fsmc.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */
#include "clock_app.h"
#include "dht11.h"
#include "display.h"
#include "lcd.h"
/* USER CODE END Includes */

/* Private typedef -----------------------------------------------------------*/
/* USER CODE BEGIN PTD */

/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */
/* USER CODE END PD */

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */

/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/

/* USER CODE BEGIN PV */
uint16_t *SEG_ADDR=(uint16_t *)(0x68000000);
uint8_t smgduan[10]={0xc0,0xf9,0xa4,0xb0,0x99,0x92,0x82,0xf8,0x80,0x90 };
uint8_t smgwei[6]={0xfe,0xfd,0xfb,0xf7,0xef,0xdf};
uint8_t ShowBuff[6],RxData=0;

/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
/* USER CODE BEGIN PFP */
static void DsgRefreshTime(void);
/* USER CODE END PFP */

/* Private user code ---------------------------------------------------------*/
/* USER CODE BEGIN 0 */

/* USER CODE END 0 */

/**
  * @brief  The application entry point.
  * @retval int
  */
int main(void)
{

  /* USER CODE BEGIN 1 */
	uint32_t last_revision = 0xFFFFFFFFUL;
	uint32_t observed_successes = 0U;
	uint32_t observed_failures = 0U;
	uint32_t environment_sequence = 0U;
  /* USER CODE END 1 */

  /* MCU Configuration--------------------------------------------------------*/

  /* Reset of all peripherals, Initializes the Flash interface and the Systick. */
  HAL_Init();

  /* USER CODE BEGIN Init */

  /* USER CODE END Init */

  /* Configure the system clock */
  SystemClock_Config();

  /* USER CODE BEGIN SysInit */

  /* USER CODE END SysInit */

  /* Initialize all configured peripherals */
  MX_GPIO_Init();
  MX_FSMC_Init();
  MX_TIM6_Init();
  MX_TIM7_Init();
  MX_USART1_UART_Init();
  /* USER CODE BEGIN 2 */
  LCD_Init();
  DHT11_Init();
  ClockApp_Init();
  Display_Init();
  DsgRefreshTime();
  last_revision = ClockApp_Revision();
  HAL_TIM_Base_Start_IT(&htim6);
  HAL_TIM_Base_Start_IT(&htim7);
  HAL_UART_Receive_IT(&huart1, &RxData, 1U);
  /* USER CODE END 2 */

  /* Infinite loop */
  /* USER CODE BEGIN WHILE */
  while (1)
  {
    ClockApp_Task();
    DHT11_Task();
    if (dht11.successes != observed_successes)
    {
      uint8_t humidity_fraction = dht11.raw[1];
      uint8_t temperature_fraction = (uint8_t)(dht11.raw[3] & 0x7FU);
      int16_t temperature_x10;

      observed_successes = dht11.successes;
      if (humidity_fraction > 9U) humidity_fraction = 0U;
      if (temperature_fraction > 9U) temperature_fraction = 0U;
      temperature_x10 = (int16_t)(dht11.raw[2] * 10U + temperature_fraction);
      if ((dht11.raw[3] & 0x80U) != 0U) temperature_x10 = -temperature_x10;
      environment_sequence++;
      ClockApp_ReportEnvironment(
          environment_sequence, temperature_x10,
          (uint16_t)(dht11.raw[0] * 10U + humidity_fraction));
    }
    if (dht11.failures != observed_failures)
    {
      observed_failures = dht11.failures;
      ClockApp_ReportSensorError(dht11.status, dht11.failures);
    }
    if (ClockApp_Revision() != last_revision)
    {
      DsgRefreshTime();
      last_revision = ClockApp_Revision();
    }
    Display_Task();
    /* USER CODE END WHILE */

    /* USER CODE BEGIN 3 */
  }
  /* USER CODE END 3 */
}

/**
  * @brief System Clock Configuration
  * @retval None
  */
void SystemClock_Config(void)
{
  RCC_OscInitTypeDef RCC_OscInitStruct = {0};
  RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};

  /** Configure the main internal regulator output voltage
  */
  __HAL_RCC_PWR_CLK_ENABLE();
  __HAL_PWR_VOLTAGESCALING_CONFIG(PWR_REGULATOR_VOLTAGE_SCALE1);

  /** Initializes the RCC Oscillators according to the specified parameters
  * in the RCC_OscInitTypeDef structure.
  */
  RCC_OscInitStruct.OscillatorType = RCC_OSCILLATORTYPE_HSE;
  RCC_OscInitStruct.HSEState = RCC_HSE_ON;
  RCC_OscInitStruct.PLL.PLLState = RCC_PLL_ON;
  RCC_OscInitStruct.PLL.PLLSource = RCC_PLLSOURCE_HSE;
  RCC_OscInitStruct.PLL.PLLM = 4;
  RCC_OscInitStruct.PLL.PLLN = 168;
  RCC_OscInitStruct.PLL.PLLP = RCC_PLLP_DIV2;
  RCC_OscInitStruct.PLL.PLLQ = 4;
  if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK)
  {
    Error_Handler();
  }

  /** Initializes the CPU, AHB and APB buses clocks
  */
  RCC_ClkInitStruct.ClockType = RCC_CLOCKTYPE_HCLK|RCC_CLOCKTYPE_SYSCLK
                              |RCC_CLOCKTYPE_PCLK1|RCC_CLOCKTYPE_PCLK2;
  RCC_ClkInitStruct.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
  RCC_ClkInitStruct.AHBCLKDivider = RCC_SYSCLK_DIV1;
  RCC_ClkInitStruct.APB1CLKDivider = RCC_HCLK_DIV4;
  RCC_ClkInitStruct.APB2CLKDivider = RCC_HCLK_DIV2;

  if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_5) != HAL_OK)
  {
    Error_Handler();
  }
}

/* USER CODE BEGIN 4 */

static void DsgRefreshTime(void)
{
  uint8_t next[6];
  ClockTime time;

  if (!ClockApp_GetTime(&time))
  {
    return;
  }
  next[0] = time.hour / 10U;
  next[1] = time.hour % 10U;
  next[2] = time.minute / 10U;
  next[3] = time.minute % 10U;
  next[4] = time.second / 10U;
  next[5] = time.second % 10U;

  HAL_NVIC_DisableIRQ(TIM7_IRQn);
  for (uint8_t index = 0U; index < 6U; ++index)
  {
    ShowBuff[index] = next[index];
  }
  HAL_NVIC_EnableIRQ(TIM7_IRQn);
}

void HAL_GPIO_EXTI_Callback(uint16_t GPIO_Pin)
{
  ClockApp_ButtonIRQ(GPIO_Pin);
}


void HAL_TIM_PeriodElapsedCallback(TIM_HandleTypeDef *htim)
{
	static uint8_t FreshenIndex=0;
	if(htim->Instance==TIM6)
	{
		ClockApp_TickSecond();
	}
	if(htim->Instance==TIM7)
	{
		if(FreshenIndex==1||FreshenIndex==3)
		{
			*SEG_ADDR=(smgwei[FreshenIndex]<<8)+(smgduan[ShowBuff[FreshenIndex]]&0x7f);
		}
		else
		{
			*SEG_ADDR=(smgwei[FreshenIndex]<<8)+(smgduan[ShowBuff[FreshenIndex]]);
		}
		if(++FreshenIndex==6) FreshenIndex=0;
	}
}

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
	if(huart->Instance==USART1)
	{
		ClockApp_UartRxIRQ(RxData);
		HAL_UART_Receive_IT(&huart1, &RxData, 1U);
	}
}

void HAL_UART_ErrorCallback(UART_HandleTypeDef *huart)
{
  if (huart->Instance == USART1)
  {
    ClockApp_UartErrorIRQ();
    HAL_UART_Receive_IT(&huart1, &RxData, 1U);
  }
}
/* USER CODE END 4 */

/**
  * @brief  This function is executed in case of error occurrence.
  * @retval None
  */
void Error_Handler(void)
{
  /* USER CODE BEGIN Error_Handler_Debug */
  /* User can add his own implementation to report the HAL error return state */
  __disable_irq();
  while (1)
  {
  }
  /* USER CODE END Error_Handler_Debug */
}

#ifdef  USE_FULL_ASSERT
/**
  * @brief  Reports the name of the source file and the source line number
  *         where the assert_param error has occurred.
  * @param  file: pointer to the source file name
  * @param  line: assert_param error line source number
  * @retval None
  */
void assert_failed(uint8_t *file, uint32_t line)
{
  /* USER CODE BEGIN 6 */
  /* User can add his own implementation to report the file name and line number,
     ex: printf("Wrong parameters value: file %s on line %d\r\n", file, line) */
  /* USER CODE END 6 */
}
#endif /* USE_FULL_ASSERT */
