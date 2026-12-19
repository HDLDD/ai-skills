#include "stm32f10x.h"                  // Device header

void BUZZER_Init(void)
{
	RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOB,ENABLE);	//开启GPIOA APB2总线时钟
    
	GPIO_InitTypeDef GPIO_InitStructure;	//定义GPIO初始化结构体
	GPIO_InitStructure.GPIO_Mode = GPIO_Mode_Out_PP;	//配置为推挽输出模式
	GPIO_InitStructure.GPIO_Pin = GPIO_Pin_12;	//选择PA1、PA2引脚
	GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;	//IO速度配置50MHz
	GPIO_Init(GPIOB,&GPIO_InitStructure);	//把参数写入寄存器，完成GPIO初始化
	
	GPIO_SetBits(GPIOB,GPIO_Pin_12);
	
}

void BUZZER_ON(void)
{
	GPIO_ResetBits(GPIOB,GPIO_Pin_12);	//PA1输出低电平，点亮LED1
}

void BUZZER_OFF(void)
{
	GPIO_SetBits(GPIOB,GPIO_Pin_12);	//PA1输出高电平，熄灭LED1
}

void BUZZER_Turn(void)
{
  if (GPIO_ReadOutputDataBit(GPIOB,GPIO_Pin_12)==0)	//读取Pb12输出寄存器，判断当前输出电平
  {
   	GPIO_SetBits(GPIOB,GPIO_Pin_12);	//当前低电平，置为高电平熄灭
  }
  else
  {
	 GPIO_ResetBits(GPIOB,GPIO_Pin_12);	//当前高电平，置为低电平点亮
  }	  
}
