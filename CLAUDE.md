# CLAUDE.md - Claude Code Development Context

This file provides Claude Code with essential information about this ESP32 water meter MTU/Meter system for efficient development assistance.

## Project Overview

**ESP32 Water Meter MTU/Meter System** - Complete water meter testing system with MTU (Meter Transmission Unit) reader and Meter simulator for ESP32 using Rust and ESP-IDF.

### Key Technologies
- **ESP-IDF Framework**: Espressif IoT Development Framework with std Rust
- **ESP32**: Espressif Xtensa dual-core microcontroller
- **esp-idf-hal**: ESP32 Hardware Abstraction Layer for Rust
- **espflash**: Modern flashing tool for ESP32 devices
- **FreeRTOS**: Real-time operating system (via ESP-IDF)

## Application Features

The project provides **two separate applications**:

### MTU App (`src/bin/mtu_app.rs`)
**Purpose**: Reads water meter data by generating clock signals and capturing serial responses

**Features**:
- Hardware timer ISR for precise 1200 baud clock generation
- Automatic idle line synchronization for reliable message capture
- Early exit on complete message reception
- Message validation with parity checking and statistics
- **Configurable UART formats**: 7E1, 7E2, 8N1, 8E1, 7O1, 8N2
- **On-demand WiFi/MQTT**: Connects only when publishing data (50-76% power savings)
- **Per-device MQTT control**: Device-specific and broadcast control topics
- **Remote configuration**: Change baud rate, UART format, trigger reads via MQTT
- **Device identification**: Unique chip_id, WiFi MAC, and IP in every message
- **Geolocation**: IP-based geolocation (city, lat/lon, timezone) fetched at startup
- **WiFi Network Scan**: Top 10 nearby networks captured at startup for location context
- **LED Status Indicator**: GPIO2 LED with different patterns (Off, Solid On, Slow Blink)

### Meter App (`src/bin/meter_app.rs`)
**Purpose**: Simulates a water meter responding to MTU clock signals

**Features**:
- GPIO interrupt-based clock detection (rising edge)
- **Configurable UART formats**: Pre-computed frame generation for 7E1, 7E2, 8N1, 8E1, 7O1, 8N2
- Wake-up threshold (10 pulses) before transmission
- Configurable meter types (Sensus 7E1, Neptune 7E2)
- Customizable response messages via CLI
- ISR → Notification pattern (minimal ISR work)

## Build System Architecture

### Cargo Configuration
- **Target**: `xtensa-esp32-espidf`
- **Runner**: `espflash flash --monitor`
- **Multiple Binaries**: `mtu_app` and `meter_app`

### Build Profiles
- **Debug**: Fast compile, larger binary, debug symbols
- **Release**: Optimized, smaller binary, longer compile

### Makefile Targets
```bash
# MTU App
make build              # Build MTU (debug)
make flash              # Flash MTU (debug)
make flash-release      # Flash MTU (release)

# Meter App
make build-meter        # Build Meter (debug)
make flash-meter        # Flash Meter (debug)
make flash-meter-release # Flash Meter (release)

# Utilities
make monitor            # Serial monitor
make clean              # Clean build
make format             # Format code
make check              # Clippy + format check
make help               # Show all commands
```

## Hardware Configuration (ESP32)

### GPIO Mapping - MTU App
- **UART0 (USB-C)**: GPIO1 (TX), GPIO3 (RX) - 115200 baud CLI
- **MTU Clock**: GPIO4 (output, initial LOW) - Generates 1200 baud clock
- **MTU Data**: GPIO5 (floating input) - Reads meter response
- **Status LED**: GPIO2 (output) - Visual status indicator

### GPIO Mapping - Meter App
- **UART0 (USB-C)**: GPIO1 (TX), GPIO3 (RX) - 115200 baud CLI
- **Clock Input**: GPIO4 (floating input + rising edge interrupt)
- **Data Output**: GPIO5 (push-pull output, idle HIGH)

### LED Status Patterns (MTU App)
- **Off**: Idle state
- **Solid On**: MTU reading meter
- **Slow Blink (1 Hz)**: WiFi/MQTT operations
- **Fast Blink (5 Hz)**: Error state (reserved)

### ESP32-to-ESP32 Testing
```
MTU GPIO4 (output) ──→ Meter GPIO4 (input + interrupt)
MTU GPIO5 (input)  ←── Meter GPIO5 (output)
MTU GND            ──── Meter GND
```

No external pull-up/pull-down resistors needed for ESP32-to-ESP32.

### Connecting to Real Water Meters
**⚠️ For 5V water meters**: Use bidirectional level shifter (TXS0102/BSS138)

See `docs/HARDWARE_SETUP.md` for detailed wiring diagrams.

## Module Structure

### Core Modules
- **`src/bin/mtu_app.rs`**: Main MTU application entry point
- **`src/bin/meter_app.rs`**: Main Meter application entry point
- **`src/lib.rs`**: Library exports
- **`src/cli/`**: Command-line interface implementation
  - `terminal.rs`: UART terminal with line editing, history, TAB completion
  - `commands.rs`: MTU CLI command execution
  - `parser.rs`: MTU command parsing
  - `meter_commands.rs`: Meter CLI command execution
  - `meter_parser.rs`: Meter command parsing
  - `mod.rs`: CLI module interface
- **`src/mtu/`**: MTU communication implementation
  - `gpio_mtu.rs`: GPIO-based MTU with hardware timer ISR
  - `config.rs`: MTU configuration structures
  - `error.rs`: Error types and conversions
  - `mod.rs`: MTU module interface
- **`src/meter/`**: Meter simulation implementation
  - `handler.rs`: GPIO interrupt + frame transmission
  - `config.rs`: Meter types (Sensus/Neptune)
  - `mod.rs`: Meter module interface
- **`src/uart_format.rs`**: UART format support (7E1, 7E2, 8N1, 8E1, 7O1, 8N2)
- **`src/led.rs`**: LED manager with status patterns
- **`src/wifi.rs`**: WiFi manager with on-demand connectivity
- **`src/mqtt.rs`**: MQTT client with per-device topics
- **`src/network_config.rs`**: WiFi/MQTT configuration structures
- **`src/geolocation.rs`**: IP geolocation and WiFi scanning
- **`src/gpio_tasks.rs`**: Shared GPIO task utilities

## Architecture Details

### MTU App Architecture

#### Thread Model
- **Main Thread**: UART CLI loop processing user input
- **MTU Thread**: Background thread owning GPIO pins and hardware timer
  - Receives commands via `mpsc::channel`
  - Hardware timer ISR for precise 1200 baud clock generation
  - Reusable timer ISR for unlimited operations
- **MQTT Thread**: Created on-demand for each publish cycle
  - Connection handler thread for event processing
  - Graceful shutdown prevents reconnect errors

#### Operation Flow
1. Power-up sequence (clock HIGH, 10ms delay)
2. Hardware timer generates 4-phase clock signal (4800 Hz for 1200 baud)
3. Timer ISR increments cycle counter and notifies GPIO task
4. GPIO task toggles clock pin and samples data line
5. UART framing task processes bit stream into frames (7E1/7E2/8N1/8E1/7O1/8N2)
6. Validates parity and stop bit, extracts ASCII characters
7. Exits early on carriage return (`\r`) or timeout
8. Clock pin set LOW to simulate no power to meter
9. **LED set to Solid On during MTU reading**
10. **On-demand publish** (if WiFi configured):
    - **LED switches to Slow Blink**
    - Connect WiFi (~2-5s)
    - Fetch geolocation and WiFi scan (first time only, cached afterward)
    - Create MQTT client and subscribe to control topics
    - Publish meter data with device identification (chip_id, wifi_mac, wifi_ip)
    - Include cached geolocation and wifi_networks in payload
    - Wait 5s for queued downlink messages
    - Gracefully shutdown MQTT connection handler
    - Disconnect WiFi
    - **LED turns Off**

#### Technical Details
- **Timer ISR → Task Pattern**: Hardware timer ISR for precise timing, FreeRTOS task for GPIO
- **Idle Line Sync**: Waits for 10 consecutive 1-bits before frame detection
- **Efficiency**: ~83-84% ISR notification → task handling efficiency
- **Early Exit**: Completes immediately upon receiving `\r`
- **Power Simulation**: Clock LOW at bootup and after operations

### Meter App Architecture

#### Thread Model
- **Main Thread**: UART CLI loop processing user input
- **Meter Thread**: Background thread with GPIO interrupt handler
  - Clock pin interrupt (rising edge) triggers ISR
  - ISR notifies task via FreeRTOS notification
  - Task outputs pre-computed bits on data line

#### Operation Flow
1. Clock pin idle (LOW from MTU)
2. Clock rising edge triggers GPIO interrupt (ISR)
3. ISR sends notification to meter task (minimal work)
4. Task increments pulse counter
5. After 10 pulses (wake-up threshold), builds response frames
6. On each subsequent clock pulse, outputs next bit on data line
7. Returns to idle after complete message transmitted

#### Technical Details
- **ISR → Notification Pattern**: Minimal ISR work, heavy lifting in task
- **Wake-up Threshold**: 10 pulses before transmission starts
- **Pre-computed Frames**: Message → ASCII → UART frames → bit array
- **State Machine**: Idle → Wake-up → Transmitting → Complete

### WiFi/MQTT Integration (MTU App)

#### On-Demand Mode
WiFi/MQTT operates in **on-demand mode**:
1. Disconnected by default while idle (power savings)
2. After MTU read: Connects WiFi → MQTT
3. Subscribes to TWO control topics:
   - Shared: `istorrs/mtu/control` (broadcast)
   - Device-specific: `istorrs/mtu/{chip_id}/control`
4. Publishes meter data to `istorrs/mtu/data`
5. Waits 5s for queued downlink messages
6. Disconnects MQTT → WiFi

**Power savings**: 50-76% compared to always-on WiFi/MQTT

#### MQTT Payload Format
```json
{
  "timestamp": "2025-10-13T14:32:15Z",
  "chip_id": "24:0a:c4:12:34:56",
  "wifi_mac": "24:0a:c4:12:34:57",
  "wifi_ip": "192.168.1.119",
  "message": "V;RB00000200;IB61564400;...",
  "baud_rate": 1200,
  "uart_format": "7E1",
  "cycles": 15,
  "successful": 2,
  "corrupted": 0,
  "count": 5,
  "geolocation": {
    "city": "Hartford",
    "region": "CT",
    "country": "US",
    "latitude": 41.7658,
    "longitude": -72.6734,
    "timezone": "America/New_York"
  },
  "wifi_networks": [
    {
      "ssid": "HomeNetwork",
      "signal_strength": -42,
      "channel": 6
    }
  ]
}
```

#### Remote Configuration
Send commands via MQTT while ESP32 is listening:

```bash
# Set baud rate (device-specific, persists with retain)
mosquitto_pub -h test.mosquitto.org \
  -t "istorrs/mtu/24:0a:c4:12:34:56/control" \
  -m '{"baud_rate":1200}' -q 1 -r

# Set UART format
mosquitto_pub -h test.mosquitto.org \
  -t "istorrs/mtu/control" \
  -m '{"uart_format":"7E1"}' -q 1 -r

# Trigger MTU read remotely
mosquitto_pub -h test.mosquitto.org \
  -t "istorrs/mtu/control" \
  -m '{"command":"start","duration":60}' -q 1
```

See `docs/mqtt-control.md` for complete MQTT documentation.

### Geolocation and WiFi Scanning

#### Implementation
- Fetches IP-based geolocation from `https://ipapi.co/json` at startup
- Performs WiFi scan at startup to capture top 10 nearby networks
- Both cached in global static storage (device is stationary)
- Included in all MQTT messages as optional fields

#### Benefits
- Adds location context without GPS hardware
- One-time fetch minimizes API calls and power
- WiFi fingerprinting useful for approximate indoor location
- Helps identify which meter reading came from which location

## Common Development Tasks

### Building and Flashing
```bash
# Build MTU app
make build
cargo build --bin mtu_app

# Flash using Makefile (recommended)
make flash              # Debug build
make flash-release      # Release build

# Flash Meter app
make flash-meter        # Debug build
make flash-meter-release # Release build

# Direct espflash usage
espflash flash target/xtensa-esp32-espidf/release/mtu_app --monitor
```

### Monitoring
```bash
# Monitor serial output
make monitor

# Flash and monitor
make flash  # Automatically monitors after flash
```

### Code Quality
```bash
make format         # Format code with rustfmt
make check          # Run clippy + format check
```

### Development Setup (One-time)
```bash
# Install Rust
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh

# Install ESP Rust toolchain
cargo install espup
espup install
source ~/export-esp.sh  # Add to your shell profile

# Install espflash
cargo install espflash
```

## CLI Commands

### MTU App Commands
- `help` - Show available commands
- `version` - Show firmware version
- `status` - Show system status
- `uptime` - Show system uptime
- `clear` - Clear terminal
- `reset` - Reset system
- `echo <text>` - Echo text back
- `mtu_start [duration]` - Start MTU operation (default 30s)
- `mtu_stop` - Stop MTU operation
- `mtu_status` - Show MTU status and statistics
- `mtu_baud <rate>` - Set MTU baud rate (1-115200, default 1200)
- `mtu_format <fmt>` - Set UART format (7E1, 7E2, 8N1, 8E1, 7O1, 8N2)
- `mtu_reset` - Reset MTU statistics
- `wifi_connect [ssid] [password]` - Connect to WiFi
- `wifi_reconnect` - Quick reconnect to default WiFi
- `wifi_status` - Show WiFi connection status
- `wifi_scan` - Scan for available WiFi networks
- `mqtt_status` - Show MQTT connection status (on-demand mode)

### Meter App Commands
- `help` - Show available commands
- `version` - Show firmware version
- `status` - Show meter status and statistics
- `uptime` - Show system uptime
- `clear` - Clear terminal
- `reset` - Reset system
- `enable` - Enable meter response to clock signals
- `disable` - Disable meter response
- `type <sensus|neptune>` - Set meter type (7E1 or 7E2)
- `format <fmt>` - Set UART format (7E1, 7E2, 8N1, 8E1, 7O1, 8N2)
- `message <text>` - Set response message (`\r` added automatically)

## Testing and Validation

### Build Test
```bash
make build          # Verify MTU app compiles
make build-meter    # Verify Meter app compiles
make check          # Run clippy and format checks
```

### Hardware Testing Workflow
1. **Flash MTU App** to ESP32 #1:
   ```bash
   make flash-release
   ```

2. **Flash Meter App** to ESP32 #2:
   ```bash
   make flash-meter-release
   ```

3. **Wire the devices**:
   - MTU GPIO4 → Meter GPIO4
   - MTU GPIO5 ← Meter GPIO5
   - MTU GND — Meter GND

4. **Configure Meter** (ESP32 #2):
   ```
   ESP32 CLI> status
   ESP32 CLI> message V;RB00000200;IB61564400;A1000;Z3214
   ESP32 CLI> type sensus
   ```

5. **Read from MTU** (ESP32 #1):
   ```
   ESP32 CLI> mtu_start 30
   ESP32 CLI> mtu_status
   ```

## Troubleshooting Guide

### Common Build Issues
1. **espup not installed**: Run `cargo install espup && espup install`
2. **Missing xtensa target**: Run `espup install` and `source ~/export-esp.sh`
3. **espflash not found**: Run `cargo install espflash`
4. **UART permission denied**: Add user to dialout group: `sudo usermod -a -G dialout $USER` (logout required)

### Runtime Issues
1. **No serial output**: Verify USB cable supports data (not just charging)
2. **App not starting**: Check espflash output for errors
3. **GPIO not responding**: Verify pin assignments match your board
4. **WiFi connection fails**: Check SSID/password in `src/main.rs`
5. **MQTT not publishing**: Check broker URL and topics
6. **Geolocation fetch fails**: Verify internet connectivity and HTTPS support

### Performance Issues
1. **MTU read errors**: Check wire length (<30cm for clean signals)
2. **Corrupted messages**: Verify baud rate matches meter (default 1200)
3. **Frame errors**: Ensure UART format matches meter (7E1 for Sensus, 7E2 for Neptune)

## Development Workflow

### Adding New Features
1. **Modify application**: Edit `src/bin/mtu_app.rs` or `src/bin/meter_app.rs`
2. **Update modules**: Modify module files in `src/mtu/`, `src/meter/`, `src/cli/`
3. **Update GPIO mappings**: Adjust pin assignments in app initialization
4. **Test build**: `make build` or `make build-meter`
5. **Flash and test**: `make flash` or `make flash-meter`

### WiFi/MQTT Configuration
Edit `src/main.rs` WiFi and MQTT credentials:
```rust
// WiFi Configuration
const WIFI_SSID: &str = "YOUR_SSID";
const WIFI_PASSWORD: &str = "YOUR_PASSWORD";

// MQTT Configuration
const MQTT_BROKER: &str = "mqtt://test.mosquitto.org:1883";
const MQTT_PUBLISH_TOPIC: &str = "istorrs/mtu/data";
const MQTT_CONTROL_TOPIC_SHARED: &str = "istorrs/mtu/control";
```

### GPIO Pin Customization
To change GPIO assignments, modify the initialization section:
```rust
// Example: Change MTU pins
let mtu_clock = PinDriver::output(peripherals.pins.gpio6)?;  // Was GPIO4
let mtu_data = PinDriver::input(peripherals.pins.gpio7)?;    // Was GPIO5
```

## Message Format
- **Protocol**: 7E1 or 7E2 UART (configurable: 7E1, 7E2, 8N1, 8E1, 7O1, 8N2)
  - 7E1: 7 data bits, even parity, 1 stop bit (Sensus)
  - 7E2: 7 data bits, even parity, 2 stop bits (Neptune)
- **Baud Rate**: 1200 bps (default, configurable 1-115200)
- **Message**: ASCII text ending with `\r`
- **Example**: `V;RB00000200;IB61564400;A1000;Z3214;XT0746;MT0683;...`

## Documentation Files
- **README.md** - User-facing documentation and setup guide
- **docs/mqtt-control.md** - MQTT control messages and payload format
- **docs/HARDWARE_SETUP.md** - Hardware wiring and level shifter guide
- **WORK_STATUS.md** - Project status and recent work
- **TIMER_NOTES.md** - Technical notes on timer implementation
- **CLAUDE.md** - This file (development context)

## Key Architectural Decisions
1. **Separate Binaries**: Prevents flash space issues, cleaner separation of MTU/Meter
2. **ISR → Notification Pattern**: Minimal ISR work, GPIO operations in FreeRTOS task
3. **On-Demand WiFi/MQTT**: 50-76% power savings compared to always-on
4. **Per-Device MQTT Topics**: Allows multi-device deployments with individual config
5. **Cached Geolocation**: One-time fetch at startup, stationary device assumption
6. **LED Status Patterns**: Clear visual indication of operation state
7. **Thread Safety**: Arc/Mutex pattern for shared state across threads

This project provides a complete, production-ready water meter testing system with remote monitoring and control capabilities.
