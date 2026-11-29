"""Edge-device command-line entry point."""

import argparse
import sys

from sender import EdgeSender


def build_parser() -> argparse.ArgumentParser:
    """Create command-line arguments.

    Args:
        None.

    Returns:
        Configured ArgumentParser.
    """
    parser = argparse.ArgumentParser(description="Send Site SOS test events")
    parser.add_argument(
        "event",
        choices=["health", "environment", "human", "fall"],
        help="Operation to execute",
    )
    parser.add_argument("--details", default=None, help="Optional event details")
    return parser


def main() -> int:
    """Execute an edge sender operation.

    Args:
        None.

    Returns:
        Process exit code.
    """
    args = build_parser().parse_args()
    sender = EdgeSender()

    try:
        if args.event == "health":
            result = sender.check_health()
        elif args.event == "environment":
            result = sender.send_environment(args.details)
        elif args.event == "human":
            result = sender.send_human(args.details)
        else:
            result = sender.send_fall(args.details)
        print(result)
        return 0
    except Exception as error:
        print(f"Edge transmission failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())