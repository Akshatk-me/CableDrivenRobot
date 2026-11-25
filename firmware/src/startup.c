#include <stdint.h>
#include "tm4c123.h"

extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss, _estack;
extern int main(void);
void SysTick_Handler(void) __attribute__((weak));

static void default_handler(void) { while (1) { } }
void Reset_Handler(void);

__attribute__((section(".isr_vector"), used))
void (* const vector_table[])(void) = {
    (void (*)(void))&_estack,
    Reset_Handler,
    default_handler,       /* NMI       */
    default_handler,       /* HardFault */
    default_handler, default_handler, default_handler, default_handler,
    0, 0, 0,
    default_handler,       /* SVCall    */
    default_handler, 0,
    default_handler,       /* PendSV    */
    SysTick_Handler,
};

void SysTick_Handler(void) { }

void Reset_Handler(void)
{
    uint32_t *src = &_sidata, *dst = &_sdata;
    while (dst < &_edata) *dst++ = *src++;
    for (dst = &_sbss; dst < &_ebss; dst++) *dst = 0;
    CPAC |= (0xFu << 20);          /* CP10/CP11 full access: turn the FPU on */
    __asm volatile ("dsb; isb");
    main();
    while (1) { }
}
