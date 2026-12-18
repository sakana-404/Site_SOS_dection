"""Forward ESP32 fall alarms received through a USB serial port."""

import argparse
import json
import sys
import time

import requests
import serial

from sender import EdgeSender


DEFAULT_BAUD_RATE = 115200


def build_parser():
    """Create command-line options for the ESP32 serial listener.

    Args:
        None.

    Returns:
        ArgumentParser with serial port options.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--port",
        required=True,
        help="ESP32 serial port, for example COM3",
    )
    parser.add_argument(
        "--baud",
        type=int,
        default=DEFAULT_BAUD_RATE,
        help="Serial baud rate (default: 115200)",
    )
    return parser


# 這裡
def is_confirmed_fall(line):
    """Return whether an ESP32 serial line marks a confirmed fall.

    Args:
        line: Decoded line printed by esp32/main.cpp.

    Returns:
        True only for the confirmed-fall message, not ordinary impact logs.
    """
    # return line.strip().startswith("疑似墜落")
    return line.strip().startswith("墜落警報")


def run_listener(port, baud_rate=DEFAULT_BAUD_RATE, sender=None):
    """Listen for confirmed ESP32 falls and forward them to the backend.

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

    print(f"Listening for ESP32 fall alarms on {port} at {baud_rate} baud.", flush=True)
    try:
        while True:
            raw_line = connection.readline()
            if not raw_line:
                continue

            line = raw_line.decode("utf-8", errors="replace").strip()
            print(f"ESP32: {line}", flush=True)
            if not is_confirmed_fall(line):
                continue

            print("Confirmed fall detected; sending to backend.", flush=True)
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            details = f"[{timestamp}] {line}"
            try:
                response = sender.send_fall(details)
            except (requests.RequestException, RuntimeError) as error:
                print(
                    f"Fall alert delivery failed: {error}",
                    file=sys.stderr,
                    flush=True,
                )
                continue

            print(
                f"Backend response: {json.dumps(response, ensure_ascii=False)}",
                flush=True,
            )
    except KeyboardInterrupt:
        print("Stopped ESP32 fall listener.", flush=True)
    except serial.SerialException as error:
        raise RuntimeError(f"ESP32 serial connection failed: {error}") from error
    finally:
        connection.close()


def main(argv=None, sender=None):
    """Parse serial listener options and begin monitoring.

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
