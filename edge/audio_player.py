"""Play local audio alerts on the Edge laptop."""

import sys
from pathlib import Path


ALERT_AUDIO = Path(__file__).resolve().with_name("co-detector-hallway-pulse.mp3")


def play_environment_alert():
    """Play the configured environment-anomaly MP3 if it is not already playing.

    Args:
        None.

    Returns:
        True when playback started or is already active; otherwise False.
    """
    if not ALERT_AUDIO.is_file():
        print(f"Environment alert audio file not found: {ALERT_AUDIO}", file=sys.stderr)
        return False

    try:
        import pygame

        if not pygame.mixer.get_init():
            pygame.mixer.init()
        if pygame.mixer.music.get_busy():
            return True

        pygame.mixer.music.load(str(ALERT_AUDIO))
        pygame.mixer.music.play()
        return True
    except ImportError as error:
        print(f"Cannot play environment alert audio: {error}", file=sys.stderr)
    except OSError as error:
        print(f"Cannot initialize audio output: {error}", file=sys.stderr)
    except pygame.error as error:
        print(f"Cannot play environment alert audio: {error}", file=sys.stderr)
    return False
