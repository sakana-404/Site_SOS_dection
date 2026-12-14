"""Forward periodic ESP32 USB test messages to the backend."""

import argparse
import json
import time

import serial

from sender import EdgeSender


DEFAULT_BAUD_RATE = 115200
PERIODIC_TEST_SIGNAL = "ESP32_PERIODIC_TEST"


def build_parser():
    """Create command-line options for the ESP32 USB test listener.

    Args:
        None.

    Returns:
        ArgumentParser with serial port options.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="ESP32 serial port, e.g. COM5")
    parser.add_argument(
        "--baud",
        type=int,
        default=DEFAULT_BAUD_RATE,
        help="Serial baud rate (default: 115200)",
    )
    return parser


def run_listener(port, baud_rate=DEFAULT_BAUD_RATE, sender=None):
    """Listen for periodic ESP32 test signals and forward them to the host.

    Args:
        port: Serial port connected to the ESP32.
        baud_rate: ESP32 serial baud rate.
        sender: Optional EdgeSender, primarily for tests.

    Returns:
        None.

    Raises:
        RuntimeError: When the serial device cannot be opened or read.
    """
    if sender is None:
        sender = EdgeSender()

    try:
        connection = serial.Serial(port, baudrate=baud_rate, timeout=1)
    except (serial.SerialException, OSError, ValueError) as error:
        raise RuntimeError(f"Unable to open ESP32 serial port {port}: {error}") from error

    print(
        f"Listening for periodic ESP32 test signals on {port} at {baud_rate} baud.",
        flush=True,
    )
    try:
        while True:
            raw_line = connection.readline()
            if not raw_line:
                continue

            signal = raw_line.decode("utf-8", errors="replace").strip()
            if signal != PERIODIC_TEST_SIGNAL:
                continue

            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            details = f"[{timestamp}] ESP32 USB 每分鐘連線測試訊息"
            response = sender.send_test(details)
            print(json.dumps(response, ensure_ascii=False), flush=True)
    except KeyboardInterrupt:
        print("Stopped periodic ESP32 USB test listener.", flush=True)
    except serial.SerialException as error:
        raise RuntimeError(f"ESP32 serial connection failed: {error}") from error
    finally:
        connection.close()


def main(argv=None, sender=None):
    """Parse listener options and begin monitoring the ESP32.

    Args:
        argv: Optional command-line argument list.
        sender: Optional EdgeSender, primarily for tests.

    Returns:
        None.
    """
    args = build_parser().parse_args(argv)
    run_listener(args.port, args.baud, sender=sender)


if __name__ == "__main__":
    main()
