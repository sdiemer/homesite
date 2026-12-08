#!/usr/bin/env python3
import os
from pathlib import Path
import sys


def main():
    sys.path.pop(0)

    base_dir = Path(__file__).resolve().parent.parent
    if str(base_dir) not in sys.path:
        sys.path.append(str(base_dir))

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'homesite.settings')

    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
