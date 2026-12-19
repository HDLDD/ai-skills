#include "stm32f10x.h"                  // Device header
#include "Delay.h"

void Key_Init(void)
{
	RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOB,ENABLE);	//开启GPIOB的APB2总线时钟
	
	GPIO_InitTypeDef GPIO_InitStructure;	//定义GPIO初始化结构体
	GPIO_InitStructure.GPIO_Mode = GPIO_Mode_IPU;	//设置为上拉输入模式
	GPIO_InitStructure.GPIO_Pin = GPIO_Pin_1|GPIO_Pin_11;	//选择PB1、PB11引脚
	GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;	//IO口速度50MHz
	GPIO_Init(GPIOB,&GPIO_InitStructure);	//配置写入寄存器，完成初始化
}

uint8_t Key_GetNum(void)
{
	uint8_t KeyNum = 0;	//按键编号，0代表无按键按下
	if (GPIO_ReadInputDataBit(GPIOB,GPIO_Pin_1)==0)	//读取PB1输入电平，判断按键是否按下
	{
		Delay_ms(20);	//按下消抖延时
		while(GPIO_ReadInputDataBit(GPIOB,GPIO_Pin_1)==0);	//循环等待按键松手
		Delay_ms(20);	//松手消抖延时
		KeyNum = 1;	//PB1按下，赋值编号1
	}

	if (GPIO_ReadInputDataBit(GPIOB,GPIO_Pin_11)==0)	//读取PB11输入电平，判断按键是否按下
	{
		Delay_ms(20);	//按下消抖延时
		while(GPIO_ReadInputDataBit(GPIOB,GPIO_Pin_11)==0);	//循环等待按键松手
		Delay_ms(20);	//松手消抖延时
		KeyNum = 2;	//PB11按下，赋值编号2
	}
	return KeyNum;	//函数唯一出口，返回按键编号
}
