#include "tm4c123.h"
#include "uart.h"
#include <stdarg.h>

#define UART0      0x4000C000u
#define UART_DR    REG(UART0 + 0x000)
#define UART_FR    REG(UART0 + 0x018)
#define UART_IBRD  REG(UART0 + 0x024)
#define UART_FBRD  REG(UART0 + 0x028)
#define UART_LCRH  REG(UART0 + 0x02C)
#define UART_CTL   REG(UART0 + 0x030)
#define FR_RXFE    (1u << 4)
#define FR_TXFF    (1u << 5)
#define SYSCTL_RCGCUART REG(0x400FE618)

static char  s_buf[96];
static int   s_len;

void uart_init(unsigned baud)
{
    SYSCTL_RCGCUART |= 1u;
    gpio_enable_port(GPIOA);
    UART_CTL = 0;
    unsigned brd = (g_cpu_hz * 4u) / baud;          /* 64 * fuart / (16 * baud) */
    UART_IBRD = brd / 64u;
    UART_FBRD = brd % 64u;
    UART_LCRH = (0x3u << 5) | (1u << 4);            /* 8N1, FIFOs on */
    UART_CTL  = (1u << 0) | (1u << 8) | (1u << 9);  /* UARTEN | TXE | RXE */
    GPIO_AFSEL(GPIOA) |= 0x03;
    GPIO_PCTL(GPIOA)   = (GPIO_PCTL(GPIOA) & 0xFFFFFF00u) | 0x11u;
    GPIO_AMSEL(GPIOA) &= ~0x03u;
    GPIO_DEN(GPIOA)   |= 0x03;
}

void uart_putc(char c) { while (UART_FR & FR_TXFF) { } UART_DR = (unsigned char)c; }
void uart_puts(const char *s) { while (*s) uart_putc(*s++); }

static void put_int(long v)
{
    char t[12]; int n = 0;
    if (v < 0) { uart_putc('-'); v = -v; }
    do { t[n++] = (char)('0' + v % 10); v /= 10; } while (v);
    while (n) uart_putc(t[--n]);
}

/* Small printf: the host parser only ever needs these. %f prints 2 decimals,
   which at 0.01 mm is finer than anything this machine can hold anyway. */
void uart_printf(const char *fmt, ...)
{
    va_list ap; va_start(ap, fmt);
    for (; *fmt; fmt++) {
        if (*fmt != '%') { uart_putc(*fmt); continue; }
        switch (*++fmt) {
        case 'd': put_int(va_arg(ap, int)); break;
        case 'u': put_int((long)va_arg(ap, unsigned)); break;
        case 'c': uart_putc((char)va_arg(ap, int)); break;
        case 's': uart_puts(va_arg(ap, const char *)); break;
        case 'f': {
            double d = va_arg(ap, double);
            if (d < 0) { uart_putc('-'); d = -d; }
            long ip = (long)d;
            long fp = (long)((d - (double)ip) * 100.0 + 0.5);
            if (fp >= 100) { ip++; fp -= 100; }
            put_int(ip); uart_putc('.');
            uart_putc((char)('0' + fp / 10)); uart_putc((char)('0' + fp % 10));
            break;
        }
        default: uart_putc(*fmt);
        }
    }
    va_end(ap);
}

bool uart_line(char *buf, int cap)
{
    while (!(UART_FR & FR_RXFE)) {
        char c = (char)(UART_DR & 0xFF);
        if (c == '\r') continue;
        /* Resetting the MCU leaves noise bytes in the host's USB pipe, which
           otherwise glue themselves to the first real command and turn it into
           "ERR unknown". Anything unprintable is not part of this protocol. */
        if (c != '\n' && (c < 0x20 || c > 0x7E)) { s_len = 0; continue; }
        if (c == '\n') {
            s_buf[s_len] = 0;
            int n = s_len < cap - 1 ? s_len : cap - 1;
            for (int i = 0; i <= n; i++) buf[i] = s_buf[i];
            buf[n] = 0;
            s_len = 0;
            return true;
        }
        if (s_len < (int)sizeof(s_buf) - 1) s_buf[s_len++] = c;
    }
    return false;
}
