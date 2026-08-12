# Hardware wiring guide

## Overview

The board sits in line between the gauge and the dot-matrix printer:

```
Gauge control box          Interface board           Dot-matrix printer
  (Female DB25)  ------>  (Male DB25 in)  ------>  (Female DB9 out)
                          MAX3232 level             DB9 to DB25 adapter
                          shifter                   if the printer needs DB25
```

The board receives the RS-232 output from the gauge, logs it, and serves the web dashboard. At the same time it forwards every byte to the printer. The printer output is identical to a direct gauge connection.

## Components

| Part | Purpose |
|------|---------|
| Raspberry Pi Pico W | Controller and WiFi |
| MAX3232 (SOIC-16) with five 100 nF capacitors | RS-232 level shifting, both connectors |
| DB25 male connector (Winford CNR25M) | Gauge input |
| DB9 female connector (Winford CNR9F) | Printer output |
| DB9 to DB25 adapter (optional) | For printers with a DB25 port |

The MAX3232 needs all five capacitors: two flying capacitors for the charge pump, one reservoir on V+, one reservoir on V-, and one bypass on VCC. A bare chip does not work without them.

## MAX3232 channel assignment

The MAX3232 has two independent channels. The board uses both:

| MAX3232 pin | Direction | Connected to | Purpose |
|-------------|-----------|--------------|---------|
| R1IN | RS-232 in | DB25 pin 2 (gauge TX) | Receive gauge data |
| R1OUT | TTL out | Pico GP1 (UART0 RX) | Gauge data to the Pico |
| T2IN | TTL in | Pico GP4 (UART1 TX) | Pico to printer data |
| T2OUT | RS-232 out | DB9 pin 2 (printer RX) | Forward to the printer |
| GND | | Common ground | |
| VCC | | 3.3 V from the Pico | |

T1IN, T1OUT, R2IN, and R2OUT are not used.

## DB25 input connector (gauge side)

The connector is wired as a null modem to satisfy the gauge handshake.

| DB25 pin | Signal | Connection |
|----------|--------|------------|
| 2 | RX (gauge TX) | to MAX3232 R1IN |
| 7 | GND | common ground |
| 4 | RTS | looped to pin 5 |
| 5 | CTS | looped to pin 4 |
| 6 | DSR | tied to pins 8 and 20 |
| 8 | DCD | tied to pins 6 and 20 |
| 20 | DTR | tied to pins 6 and 8 |

Pins 4 and 5 are shorted. Pins 6, 8, and 20 are tied together. This satisfies the gauge handshake check without active flow control.

## DB9 output connector (printer side)

| DB9 pin | Signal | Connection |
|---------|--------|------------|
| 2 | RX (printer RX) | from MAX3232 T2OUT |
| 5 | GND | common ground |
| 7 | RTS | looped to pin 8 |
| 8 | CTS | looped to pin 7 |
| 1 | DCD | tied to pins 4 and 6 |
| 4 | DTR | tied to pins 1 and 6 |
| 6 | DSR | tied to pins 1 and 4 |

The loopback strategy is the same as the gauge side. The printer sees its handshake lines asserted and accepts data.

If your printer has a DB25 port, use a standard DB9 female to DB25 male serial adapter. No special wiring is required.

## Pico pin assignment

| Pico pin | GPIO | Function |
|----------|------|----------|
| 1 | GP0 | UART0 TX (not used, the gauge only receives a handshake) |
| 2 | GP1 | UART0 RX, receives gauge data |
| 6 | GP4 | UART1 TX, sends to the printer |
| 7 | GP5 | UART1 RX (not used, the printer only sends status) |
| "LED" | | Onboard LED (storage warning blink) |

## Serial settings

Both UART ports use the same settings as the gauge:

| Setting | Value |
|---------|-------|
| Baud rate | 1200 (set in config.json) |
| Data bits | 8 |
| Parity | None |
| Stop bits | 1 |

## How the pass-through works

The firmware writes every byte from UART0 to UART1 immediately, before any parsing. The dot-matrix printer receives the data at the same rate and in the same format as a direct connection. No delay is added.

The gauge handshakes with the DB25 connector and considers the transmission complete. The gauge has no visibility into the printer. If the printer is offline or out of paper, the gauge does not report an error. The operator must notice the missing printout.
