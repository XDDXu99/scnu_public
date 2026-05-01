"""CLI and import wrapper for SCNU Youth League announcements."""

from scnu_public.youth import fetch_youth_announcements, main

__all__ = ["fetch_youth_announcements"]


if __name__ == "__main__":
    main()
