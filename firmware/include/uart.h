#ifndef UART_H
#define UART_H
#include <stdbool.h>
/* UART0 on PA0/PA1 -> the ICDI virtual COM port -> /dev/ttyACM* on the host. */
void uart_init(unsigned baud);
void uart_putc(char c);
void uart_puts(const char *s);
void uart_printf(const char *fmt, ...);   /* %d %u %s %c and %f (2 dp) only */
bool uart_line(char *buf, int cap);       /* true when a whole line is ready */
#endif
