"""CLI and import wrapper for computer-related SCNU organization notices."""

from scnu_public.college import fetch_scnu_org_announcements, main

__all__ = ["fetch_scnu_org_announcements"]


if __name__ == "__main__":
    main()
