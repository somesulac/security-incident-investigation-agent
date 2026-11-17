"""Persistent, local conversation/helper switch shared by API and worker volumes."""
import argparse
from pathlib import Path
from .config import settings


def pause_file():
    # Not a valid evidence UUID: evidence orphan reconciliation leaves it alone.
    return Path(settings().storage_dir) / '.assistant-paused'


def assistant_enabled():
    return not pause_file().exists()


def set_assistant_enabled(enabled):
    path = pause_file()
    if enabled:
        path.unlink(missing_ok=True)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['start', 'stop', 'status'])
    action = parser.parse_args().action
    if action != 'status':
        set_assistant_enabled(action == 'start')
    print('SIIA assistant: ' + ('running' if assistant_enabled() else 'paused'))
    if action == 'stop':
        print('Chat and alert refinement paused. Investigations and saved data remain available.')
        print('Queued replies will be cancelled; requests already sent to the provider may finish.')


if __name__ == '__main__':
    main()
