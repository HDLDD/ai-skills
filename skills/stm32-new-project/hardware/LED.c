#include "stm32f10x.h"                  // Device header
#include "LED.h"

void LED_Init(void)
{
	RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOA,ENABLE);	//开启GPIOA APB2总线时钟
    
	GPIO_InitTypeDef GPIO_InitStructure;	//定义GPIO初始化结构体
	GPIO_InitStructure.GPIO_Mode = GPIO_Mode_Out_PP;	//配置为推挽输出模式
	GPIO_InitStructure.GPIO_Pin = GPIO_Pin_1|GPIO_Pin_2;	//选择PA1、PA2引脚
	GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;	//IO速度配置50MHz
	GPIO_Init(GPIOA,&GPIO_InitStructure);	//把参数写入寄存器，完成GPIO初始化
	
	GPIO_SetBits(GPIOA,GPIO_Pin_1);	//PA1输出高电平，LED1默认熄灭
	GPIO_SetBits(GPIOA,GPIO_Pin_2);	//PA2输出高电平，LED2默认熄灭
}

void LED1_ON(void)
{
	GPIO_ResetBits(GPIOA,GPIO_Pin_1);	//PA1输出低电平，点亮LED1
}

void LED1_OFF(void)
{
	GPIO_SetBits(GPIOA,GPIO_Pin_1);	//PA1输出高电平，熄灭LED1
}

void LED1_Turn(void)
{
  if (GPIO_ReadOutputDataBit(GPIOA,GPIO_Pin_1)==0)	//读取PA1输出寄存器，判断当前输出电平
  {
   	GPIO_SetBits(GPIOA,GPIO_Pin_1);	//当前低电平，置为高电平熄灭
  }
  else
  {
	 GPIO_ResetBits(GPIOA,GPIO_Pin_1);	//当前高电平，置为低电平点亮
  }	  
}

void LED2_Turn(void)
{
  if (GPIO_ReadOutputDataBit(GPIOA,GPIO_Pin_2)==0)	//读取PA2输出寄存器，判断当前输出电平
  {
   	GPIO_SetBits(GPIOA,GPIO_Pin_2);	//当前低电平，置为高电平熄灭
  }
  else
  {
	 GPIO_ResetBits(GPIOA,GPIO_Pin_2);	//当前高电平，置为低电平点亮
  }	  
}

void LED2_ON(void)
{
	GPIO_ResetBits(GPIOA,GPIO_Pin_2);	//PA2输出低电平，点亮LED2
}

void LED2_OFF(void)
{
	GPIO_SetBits(GPIOA,GPIO_Pin_2);	//PA2输出高电平，熄灭LED2
}
