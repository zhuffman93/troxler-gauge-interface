# Hardware wiring guide

## Overview

The board connects between the gauge and the dot-matrix printer:

```
Gauge control box          Interface board           Dot-matrix printer
  (Female DB25)  ------>  (Male DB25 in)  ------>  (Female DB9 out)
                          MAX3232 level             DB9 to DB25 adapter
                          shifter                   if the printer needs DB25
```

The board receives the RS-232 output from the gauge and stores each printout. It also serves the web dashboard. It sends each byte to the printer while it does these tasks. The printer output is the same as with a direct connection to the gauge.

## Components

| Part | Purpose |
|------|---------|
| Raspberry Pi Pico W | Controller and WiFi |
| MAX3232 (SOIC-16) with five 100 nF capacitors | RS-232 level shift for the two connectors |
| DB25 male connector (Winford CNR25M) | Gauge input |
| DB9 female connector (Winford CNR9F) | Printer output |
| DB9 to DB25 adapter (optional) | For a printer with a DB25 port |

The MAX3232 needs all five capacitors. Two capacitors are the flying capacitors of the charge pump. One capacitor holds the charge on V+ and one holds the charge on V-. One capacitor is the bypass on VCC. A bare MAX3232 does not work without these capacitors.

## MAX3232 channels

The MAX3232 has two receivers and two transmitters. The board uses receiver 1 and transmitter 2:

| MAX3232 pin | Direction | Connection | Purpose |
|-------------|-----------|------------|---------|
| R1IN | RS-232 in | DB25 pin 2 (gauge Tx) | Gauge data in |
| R1OUT | TTL out | Pico GP1 (UART0 RX) | Gauge data to the Pico |
| T2IN | TTL in | Pico GP4 (UART1 TX) | Printer data from the Pico |
| T2OUT | RS-232 out | DB9 pin 2 (printer Rx) | Printer data out |
| GND | | Ground | |
| VCC | | 3.3 V from the Pico | |

The board does not use T1IN, T1OUT, R2IN, and R2OUT.

## DB25 connector J1 (gauge side)

The gauge uses DSR/DTR flow control. The board connects the handshake pins of J1 to each other. The gauge then always sees a printer that is ready.

| DB25 pin | Signal | Connection |
|----------|--------|------------|
| 2 | Tx (the gauge transmits) | to MAX3232 R1IN |
| 7 | Ground | ground |
| 4 | RTS | connects to pin 5 |
| 5 | CTS | connects to pin 4 |
| 6 | DSR | connects to pins 8 and 20 |
| 8 | DCD | connects to pins 6 and 20 |
| 20 | DTR | connects to pins 6 and 8 |

Pin 3 (the gauge receives) is not connected. The board sends nothing to the gauge.

## DB9 connector J2 (printer side)

| DB9 pin | Signal | Connection |
|---------|--------|------------|
| 2 | Rx (the printer receives) | from MAX3232 T2OUT |
| 5 | Ground | ground |
| 7 | RTS | connects to pin 8 |
| 8 | CTS | connects to pin 7 |
| 1 | DCD | connects to pins 4 and 6 |
| 4 | DTR | connects to pins 1 and 6 |
| 6 | DSR | connects to pins 1 and 4 |

The handshake connections are the same as on the gauge side. The printer sees its handshake lines as active and accepts data.

J2 is a DB9 female connector. If your printer has a DB25 port, use an adapter or a cable with a DB9 male end. The adapter needs no special wiring.

## Pico pin assignment

| Pico pin | GPIO | Function |
|----------|------|----------|
| 1 | GP0 | UART0 TX (not connected) |
| 2 | GP1 | UART0 RX, receives gauge data |
| 6 | GP4 | UART1 TX, sends to the printer |
| 7 | GP5 | UART1 RX (not connected) |
| 36 | 3V3 OUT | Power for the MAX3232 |
| LED | | Onboard LED, blinks when the storage is almost full |

## Serial settings

The gauge sends 8 data bits, no parity, and 2 stop bits. The Troxler manual gives this format.

| Setting | UART0 (from the gauge) | UART1 (to the printer) |
|---------|------------------------|------------------------|
| Baud rate | 1200 (`uart_baudrate` in `config.json`) | same as UART0 |
| Data bits | 8 | 8 |
| Parity | none | none |
| Stop bits | 1 (reads data that has 2 stop bits) | 2, the same as the gauge |

## How the pass-through works

The firmware looks for new data every 50 ms. It writes each byte from UART0 to UART1 before it reads the text. The printer gets the same bytes in the same order as with a direct connection.

The gauge sees an active handshake at J1 and sends its data. The gauge cannot see the printer. If the printer is off or has no paper, the gauge shows no error. The operator must look for the printout.
