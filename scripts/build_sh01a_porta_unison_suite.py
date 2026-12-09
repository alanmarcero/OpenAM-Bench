"""Thin wrapper around `openam_bench.suite_builders` to regenerate `suites/sh01a_porta_unison.json`."""

from __future__ import annotations

from openam_bench.suite_builders import write_suites


def main() -> None:
    for path in write_suites(profile_selector="sh01a", kind="porta_unison"):
        print(f"Wrote: {path}")


if __name__ == "__main__":
    main()
