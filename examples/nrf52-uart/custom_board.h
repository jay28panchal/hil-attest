#ifndef CUSTOM_BOARD_H
#define CUSTOM_BOARD_H

#include "nrf_gpio.h"

#define LEDS_NUMBER    0
#define BUTTONS_NUMBER 0

#define RX_PIN_NUMBER  11
#define TX_PIN_NUMBER  9
#define RTS_PIN_NUMBER NRF_UART_PSEL_DISCONNECTED
#define CTS_PIN_NUMBER NRF_UART_PSEL_DISCONNECTED
#define HWFC           false

#endif
