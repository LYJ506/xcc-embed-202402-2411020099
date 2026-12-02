/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Main program body
  ******************************************************************************
  * @attention
  *
  * Copyright (c) 2026 STMicroelectronics.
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
#include "gpio.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */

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
#include <stdint.h>

//按键事件标志：EXTI中断置1；主循环读完后清零
volatile uint8_t key_candidate_flag = 0;

//系统1ms节拍计数器，由TIM6每ms+1
volatile uint32_t tick_1ms = 0;

//模式：0常亮，1闪烁，2呼吸；上电默认0
uint8_t led_mode = 0;

//闪烁用时间记录
uint32_t blink_tick = 0;
uint8_t blink_state = 0; //0灭 1亮

//呼吸灯参数
uint32_t breath_tick = 0;
int16_t ccr_val = 0;      //CCR当前值 0~800
int16_t breath_step = 4;  //每次变化步长4；5ms更新一次；2s完整周期
#define BREATH_INTERVAL_MS  5
/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
/* USER CODE BEGIN PFP */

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
  MX_TIM6_Init();
  MX_TIM10_Init();
  /* USER CODE BEGIN 2 */
  //启动TIM6更新中断（1ms节拍）
  HAL_TIM_Base_Start_IT(&htim6);

  //启动TIM10 CH1 PWM输出
  HAL_TIM_PWM_Start(&htim10, TIM_CHANNEL_1);

  //初始模式0：常亮；本实验PF6低电平点亮；PWM模式1极性Low；ARR=799
  //CCR1=800（大于ARR799，输出持续低电平，LED常亮）
  __HAL_TIM_SET_COMPARE(&htim10, TIM_CHANNEL_1, 800);
  /* USER CODE END 2 */

  /* Infinite loop */
  /* USER CODE BEGIN WHILE */
  while (1)
  {
	  //----------按键处理：中断标记来了，主循环做软件消抖----------
	    if(key_candidate_flag ==1)
	    {
	        //临界区：临时关闭EXTI中断，防止在读改期间中断改写标志
	        HAL_NVIC_DisableIRQ(EXTI0_IRQn);
	        key_candidate_flag = 0; //清除候选事件
	        HAL_NVIC_EnableIRQ(EXTI0_IRQn);

	        //软件消抖：等待连续20ms低电平确认按下
	        uint32_t debounce_start = tick_1ms;
	        while( (HAL_GPIO_ReadPin(GPIOE,GPIO_PIN_0)==GPIO_PIN_RESET) )
	        {
	            if(tick_1ms - debounce_start >= 20)
	            {
	                //确认有效按下：切换模式 0→1→2→0循环
	                led_mode = (led_mode + 1) % 3;

	                //切换模式后重置各个灯效状态，保证效果稳定
	                blink_tick = tick_1ms;
	                blink_state =0;
	                breath_tick = tick_1ms;
	                ccr_val = 0;
	                breath_step =4;

	                //等待按键释放：连续20ms高电平才允许下一次触发
	                while( HAL_GPIO_ReadPin(GPIOE,GPIO_PIN_0)==GPIO_PIN_RESET )
	                {
	                    //这里不写延时，依靠tick_1ms，但是循环等待释放；按住不会多次触发
	                }
	                break;
	            }
	        }
	    }

	    //-------根据不同模式更新PWM CCR值--------
	    if(led_mode == 0)
	    {
	        //模式0：常亮 CCR=800
	        __HAL_TIM_SET_COMPARE(&htim10, TIM_CHANNEL_1, 800);
	    }
	    else if(led_mode == 1)
	    {
	        //模式1：闪烁，500ms切换一次，完整周期1s
	        if( (tick_1ms - blink_tick) >= 500 )
	        {
	            blink_tick = tick_1ms;
	            blink_state = !blink_state;
	            if(blink_state)
	            {
	                __HAL_TIM_SET_COMPARE(&htim10, TIM_CHANNEL_1,800); //亮
	            }
	            else
	            {
	                __HAL_TIM_SET_COMPARE(&htim10, TIM_CHANNEL_1,0); //灭
	            }
	        }
	    }
	    else if(led_mode ==2)
	    {
	        //模式2：呼吸灯，每5ms更新一次CCR；步长±4；范围0~800；完整周期约2s
	        if( (tick_1ms - breath_tick) >= BREATH_INTERVAL_MS )
	        {
	            breath_tick = tick_1ms;
	            ccr_val += breath_step;

	            if(ccr_val >=800)
	            {
	                ccr_val =800;
	                breath_step = -4; //反向变暗
	            }
	            if(ccr_val <=0)
	            {
	                ccr_val =0;
	                breath_step = +4; //反向变亮
	            }
	            __HAL_TIM_SET_COMPARE(&htim10, TIM_CHANNEL_1, ccr_val);
	        }
	    }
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
  RCC_OscInitStruct.PLL.PLLM = 8;
  RCC_OscInitStruct.PLL.PLLN = 336;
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
//外部中断回调
void HAL_GPIO_EXTI_Callback(uint16_t GPIO_Pin)
{
    if(GPIO_Pin == GPIO_PIN_0)  //PE0
    {
        key_candidate_flag = 1; //记录按键候选事件
    }
}

//TIM6更新中断回调，每1ms进入一次
void HAL_TIM_PeriodElapsedCallback(TIM_HandleTypeDef *htim)
{
    if(htim->Instance == TIM6)
    {
        tick_1ms++;  //1ms节拍计数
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
