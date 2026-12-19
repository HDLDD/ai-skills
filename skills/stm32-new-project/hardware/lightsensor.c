#include "stm32f10x.h"                  // Device header

void LIGHTSENSOR_Init(void)
{
	RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOB,ENABLE);	//开启GPIOB的APB2总线时钟
	
	GPIO_InitTypeDef GPIO_InitStructure;	//定义GPIO初始化结构体
	GPIO_InitStructure.GPIO_Mode = GPIO_Mode_IPU;	//设置为上拉输入模式
	GPIO_InitStructure.GPIO_Pin = GPIO_Pin_1|GPIO_Pin_13;	//选择PB1、PB11引脚
	GPIO_InitStructure.GPIO_Speed = GPIO_Speed_50MHz;	//IO口速度50MHz
	GPIO_Init(GPIOB,&GPIO_InitStructure);	//配置写入寄存器，完成初始化
}

uint8_t lightsensor_get(void)
{
	return GPIO_ReadInputDataBit(GPIOB,GPIO_Pin_13);  //读写输入
}
