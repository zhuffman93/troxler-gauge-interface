# Hardware Wiring Guide

## Overview

The Pico W sits in-line between the gauge and the dot-matrix printer:

```
Gauge control box          Pico W board              Dot-matrix printer
  (Female DB25)  ------>  (Male DB25 in)  ------>  (Female DB9 out)
                          MAX3232 level             DB9 → DB25 adapter
                          shifter                   if printer needs DB25
```

The Pico W receives the gauge's RS-232 serial output, logs it, serves the
web dashboard, and simultaneously forwards every byte in real-time to the
printer — producing an output identical to a direct gauge → printer connection.

---

## Components

| Part | Purpose |
|---|---|
| Raspberry Pi Pico W | Main controller, WiFi |
| MAX3232 breakout (3.3V) | RS-232 ↔ TTL level shifting (handles both connectors) |
| DB25 male connector | Gauge input |
| DB9 female connector | Printer output |
| DB9 → DB25 adapter (optional) | If printer has DB25 port |

---

## MAX3232 Channel Assignment

The MAX3232 has two independent TX/RX channel pairs. Both are used:

| MAX3232 Pin | Direction | Connected to | Purpose |
|---|---|---|---|
| R1IN | RS-232 in | DB25 pin 2 (gauge TX) | Receive gauge data |
| R1OUT | TTL out | Pico GP1 (UART0 RX) | Gauge data → Pico |
| T2IN | TTL in | Pico GP4 (UART1 TX) | Pico → printer data |
| T2OUT | RS-232 out | DB9 pin 2 (printer RX) | Forward to printer |
| GND | — | Common ground | |
| VCC | — | 3.3V | |

T1IN/T1OUT and R2IN/R2OUT are unused and can be left unconnected.

---

## DB25 Input Connector (Gauge Side)

Wired as a null modem to match the gauge's expected handshake signals.

| DB25 Pin | Signal | Connection |
|---|---|---|
| 2 | RX (gauge TX) | → MAX3232 R1IN |
| 7 | GND | Common ground |
| 4 | RTS | Looped to pin 5 |
| 5 | CTS | Looped to pin 4 |
| 6 | DSR | Tied to pins 8 + 20 |
| 8 | DCD | Tied to pins 6 + 20 |
| 20 | DTR | Tied to pins 6 + 8 |

Pins 4↔5 shorted, and pins 6+8+20 tied together — this satisfies the
gauge's handshake check without requiring active flow control from the Pico.

---

## DB9 Output Connector (Printer Side)

| DB9 Pin | Signal | Connection |
|---|---|---|
| 2 | RX (printer RX) | ← MAX3232 T2OUT |
| 5 | GND | Common ground |
| 7 | RTS | Looped to pin 8 |
| 8 | CTS | Looped to pin 7 |
| 1 | DCD | Tied to pins 4 + 6 |
| 4 | DTR | Tied to pins 1 + 6 |
| 6 | DSR | Tied to pins 1 + 4 |

Same loopback strategy as the gauge side — the printer sees its handshake
lines asserted and accepts data normally.

**If your printer has a DB25 port:** use a standard DB9 female → DB25 male
serial adapter. These are widely available and require no special wiring.

---

## Pico W Pin Assignment

| Pico Pin | GPIO | Function |
|---|---|---|
| 1 | GP0 | UART0 TX (unused — gauge is receive-only) |
| 2 | GP1 | UART0 RX — receives gauge data |
| 6 | GP4 | UART1 TX — sends to printer |
| 7 | GP5 | UART1 RX (unused — printer is send-only) |
| "LED" | — | Onboard LED (storage warning blink) |

---

## Serial Settings

Both UART ports use identical settings to match the gauge:

| Setting | Value |
|---|---|
| Baud rate | 1200 (configurable in config.json) |
| Data bits | 8 |
| Parity | None |
| Stop bits | 1 |

---

## How Pass-Through Works

Every byte received from the gauge on UART0 is written to UART1
immediately — before any parsing occurs. The dot-matrix printer receives
the data at the same rate and in the same format as if it were connected
directly to the gauge. No buffering delay is introduced.

The gauge handshakes with the DB25 input connector and considers its
transmission complete once the Pico acknowledges. It has no visibility
into whether the downstream printer received the data. If the printer is
offline or out of paper, the gauge will not report an error — the tech
must notice the missing printout directly.
