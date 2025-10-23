# ESP32 Water Meter Project - Work Status

**Last Updated**: 2025-10-23
**Current Branch**: master
**Main Branch**: master
**GitHub**: https://github.com/istorrs/ESP32-water-meter

## ✅ Project Complete - Production Ready with Remote Monitoring

### Two Separate Applications
1. **MTU App** (`mtu_app`) - Reads water meter data with WiFi/MQTT remote monitoring
2. **Meter App** (`meter_app`) - Simulates water meter responses

Both apps fully functional with CLI control, tested builds, and production-ready features.

## 📁 Project Structure

```
src/
├── bin/
│   ├── mtu_app.rs            # MTU app entry point
│   └── meter_app.rs          # Meter app entry point
├── lib.rs                     # Library exports
├── cli/                      # CLI infrastructure (shared)
│   ├── mod.rs
│   ├── commands.rs           # MTU CLI commands
│   ├── parser.rs             # MTU command parser
│   ├── meter_commands.rs     # Meter CLI commands
│   ├── meter_parser.rs       # Meter command parser
│   └── terminal.rs           # UART terminal with line editing
├── mtu/                      # MTU (reader) implementation
│   ├── mod.rs
│   ├── config.rs
│   ├── error.rs
│   ├── gpio_mtu.rs           # ISR->Task timer implementation
│   └── uart_framing.rs
├── meter/                    # Meter (simulator) implementation
│   ├── mod.rs
│   ├── config.rs             # Meter types (Sensus/Neptune)
│   └── handler.rs            # GPIO interrupt + frame transmission
├── uart_format.rs            # UART format support (7E1, 7E2, 8N1, 8E1, 7O1, 8N2)
├── led.rs                    # LED manager with status patterns
├── wifi.rs                   # WiFi manager with on-demand connectivity
├── mqtt.rs                   # MQTT client with per-device topics
├── network_config.rs         # WiFi/MQTT configuration structures
├── geolocation.rs            # IP geolocation and WiFi scanning
└── gpio_tasks.rs             # Shared GPIO task utilities

Cargo.toml                    # Multiple binary configuration
Makefile                      # Build targets for both apps
docs/
├── mqtt-control.md           # MQTT control messages and payload format
└── HARDWARE_SETUP.md         # Hardware wiring and level shifter guide
```

## 🔧 GPIO Configuration

### MTU App (src/bin/mtu_app.rs)
- **UART0 CLI**: GPIO1 (TX), GPIO3 (RX) - 115200 baud
- **Clock**: GPIO4 (output, initial LOW) - Generates 1200 baud clock
- **Data**: GPIO5 (floating input) - Reads meter response
- **Status LED**: GPIO2 (output) - Visual status indicator
  - Off: Idle
  - Solid On: MTU reading meter
  - Slow Blink (1 Hz): WiFi/MQTT operations
  - Fast Blink (5 Hz): Error state (reserved)
- **Protocol**: Configurable UART format (7E1, 7E2, 8N1, 8E1, 7O1, 8N2), default 7E1

### Meter App (src/bin/meter_app.rs)
- **UART0 CLI**: GPIO1 (TX), GPIO3 (RX) - 115200 baud
- **Clock**: GPIO4 (input with interrupt) - Detects MTU clock
- **Data**: GPIO5 (output, idle HIGH) - Sends response
- **Protocol**: Configurable UART format (7E1, 7E2, 8N1, 8E1, 7O1, 8N2), default 7E1

### Testing Configuration
Connect two ESP32 devices:
```
MTU GPIO4 (clock out) ──→ Meter GPIO4 (clock in)
MTU GPIO5 (data in)  ←── Meter GPIO5 (data out)
MTU GND              ──── Meter GND
```

## 🎯 Implementation Summary

### Phase 1: MTU Implementation ✅
- Serial CLI over UART0 with history, line editing, TAB completion
- Background MTU thread with hardware timer ISR
- Idle line synchronization (10 consecutive 1-bits)
- Early exit on message completion (`\r`)
- Clock pin power control (LOW at boot/after operations)
- Statistics tracking (successful/corrupted reads)

### Phase 2: Meter Implementation ✅
- Separate `meter_app` binary
- GPIO interrupt on clock pin (rising edge)
- ISR → Notification pattern (minimal ISR work)
- Pre-computed UART frame generation (6 formats supported)
- Wake-up threshold (10 pulses before transmission)
- Configurable meter types (Sensus 7E1, Neptune 7E2)
- Configurable UART formats (7E1, 7E2, 8N1, 8E1, 7O1, 8N2)
- Customizable response messages via CLI
- Statistics tracking (pulses, bits, messages)

### Phase 3: WiFi/MQTT Integration ✅
- **On-demand WiFi/MQTT**: Connects only when publishing (50-76% power savings)
- **Per-device MQTT topics**: Broadcast + device-specific control topics
- **Remote configuration**: Baud rate, UART format, start/stop via MQTT
- **Device identification**: Unique chip_id, WiFi MAC, IP in every message
- **Retained messages**: Configuration persists across ESP32 reconnects
- **QoS 1 delivery**: Reliable message delivery with acknowledgment
- **Graceful shutdown**: Prevents MQTT reconnect errors

### Phase 4: Geolocation and LED Status ✅
- **IP-based geolocation**: City, region, lat/lon, timezone from ipapi.co
- **WiFi network scanning**: Top 10 nearby networks for location fingerprinting
- **Cached location data**: One-time fetch at startup, included in all MQTT messages
- **LED status indicator**: Off (idle), Solid On (MTU reading), Slow Blink (WiFi/MQTT)
- **Visual feedback**: Clear indication of operation state

## 📦 Build Commands

### Using Makefile (Recommended)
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
make help               # Show all commands
```

### Using Cargo Directly
```bash
# MTU App
cargo build --bin mtu_app --release
cargo run --bin mtu_app --release

# Meter App
cargo build --bin meter_app --release
cargo run --bin meter_app --release
```

## 🖥️ CLI Commands

### MTU App Commands
- `help` - Show help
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
- `wifi_connect [ssid] [password]` - Connect to WiFi (no args = default)
- `wifi_reconnect` - Quick reconnect to default WiFi
- `wifi_status` - Show WiFi connection status
- `wifi_scan` - Scan for available WiFi networks
- `mqtt_status` - Show MQTT connection status (on-demand mode)

### Meter App Commands
- `help` - Show help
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

## 🧪 Testing Workflow

1. **Flash MTU App** to ESP32 #1:
   ```bash
   cd /home/rtp-lab/work/github/ESP32-water-meter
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

## 📊 Recent Commits

Current branch: `master`

Latest work includes:
- **Geolocation and WiFi scanning**: IP-based location + network fingerprinting
- **LED status indicators**: Visual feedback for MTU/WiFi/MQTT operations
- **HTTPS support**: Fixed TLS configuration for ipapi.co geolocation
- **WiFi/MQTT on-demand mode**: 50-76% power savings
- **Per-device MQTT topics**: Broadcast + device-specific control
- **Remote configuration**: Baud rate, UART format via MQTT
- **Device identification**: chip_id, wifi_mac, wifi_ip in payload
- **Complete meter simulator**: Dual binary configuration
- **Comprehensive documentation**: README, CLAUDE.md, mqtt-control.md

## 🔮 Future Enhancements

### Potential Features
- OTA firmware updates (ESP-IDF supports this)
- Web-based CLI interface
- Data logging to SD card or flash storage
- Multiple meter support (bus architecture)
- Battery-powered operation with deep sleep
- Real-time dashboard (web interface)
- Historical data analysis and graphing

## 📝 Technical Notes

### Key Architectural Decisions
1. **Separate Binaries**: Prevents flash space issues, cleaner separation
2. **ISR → Notification Pattern**: Minimal ISR work, GPIO operations in task
3. **Pre-computed Frames**: Message converted to bits once, fast transmission
4. **Wake-up Threshold**: 10 pulses before transmission prevents false starts
5. **Thread Safety**: Arc/Atomic pattern for shared state

### Performance Characteristics
- **MTU**: ~83-84% ISR → task efficiency
- **Meter**: <1μs ISR latency, GPIO updates in task context
- **Baud Rate**: 1200 bps default, configurable 1-115200 bps
- **Message Size**: Typical 70-80 chars = 560-640 bits transmitted

### Reference Implementations
- nRF52840-DK version verified and working (Embassy async)
- ESP32 version uses ESP-IDF (std Rust, FreeRTOS)
- Shared meter/MTU module logic between platforms

## ✅ Production Ready

Both applications build successfully with no warnings or errors. The system is production-ready with:
- Complete MTU and Meter implementations
- WiFi/MQTT remote monitoring and control
- Geolocation and network fingerprinting
- LED status indicators
- Per-device configuration
- Comprehensive documentation
- Pre-commit hooks for code quality

Ready for deployment and field testing.
