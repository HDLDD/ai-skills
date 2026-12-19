#include "stm32f10x.h"                  // Device header
#include "Delay.h"

int main(void)
{
	/*RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOC,ENABLE);      //第一步rcc开启时钟
	GPIO_InitTypeDef GPIO_Initstructure;   //定义结构体    第二步GPIO_Init初始化GPIO
	GPIO_Initstructure.GPIO_Mode = GPIO_Mode_Out_PP;
	GPIO_Initstructure.GPIO_Pin = GPIO_Pin_13;
	GPIO_Initstructure.GPIO_Speed = GPIO_Speed_50MHz;
	GPIO_Init(GPIOC,&GPIO_Initstructure);
   GPIO_SetBits(GPIOC,GPIO_Pin_13);    //pc13高电平            第三步控制gpio
	GPIO_ResetBits(GPIOC,GPIO_Pin_13);  //pc13低电平,LED亮 
	*/
	RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOC|RCC_APB2Periph_GPIOA,ENABLE);         //决定开启什么引脚的时钟，可以同时开多个引脚的时钟
	// 重新赋值结构体，初始化PC13
	GPIO_InitTypeDef GPIO_Initstructure;
	GPIO_Initstructure.GPIO_Mode=GPIO_Mode_Out_PP;
	GPIO_Initstructure.GPIO_Pin=GPIO_Pin_0 ;
	GPIO_Initstructure.GPIO_Speed=GPIO_Speed_50MHz ;
	GPIO_Init(GPIOA, &GPIO_Initstructure);
	
	// 重新赋值结构体，初始化PC13
   GPIO_Initstructure.GPIO_Pin = GPIO_Pin_13;
   GPIO_Init(GPIOC, &GPIO_Initstructure);
   //GPIO_ResetBits(GPIOA,GPIO_Pin_0);  //低电平    
	//GPIO_SetBits(GPIOA,GPIO_Pin_0); //高电平            2种点灯方式
	//GPIO_WriteBit(GPIOA,GPIO_Pin_0,Bit_RESET) ;        //Bit_RESET = 0,Bit_SET=1     置高低电平
	
	while(1)
	{
		GPIO_ResetBits(GPIOC,GPIO_Pin_13);  //pc13低电平,LED亮 
		GPIO_ResetBits(GPIOA,GPIO_Pin_0);
		Delay_ms(500);
		GPIO_SetBits(GPIOC,GPIO_Pin_13);    //pc13高电平 
		GPIO_SetBits(GPIOA,GPIO_Pin_0);
		Delay_ms(500);
		
		/*GPIO_WriteBit(GPIOA,GPIO_Pin_0,Bit_RESET);
		Delay_ms(500);
		GPIO_SetBits(GPIOA,GPIO_Pin_0);
		Delay_ms(500);  */
		
	}

}


