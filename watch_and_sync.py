#!/usr/bin/env python3
"""
Gridiron Live — Continuous GitHub Auto-Sync Daemon
=================================================
Watches the football-ticker directory for any file changes, then automatically
stages, commits, and pushes them to GitHub with debounce protection.

Usage:
    python3 watch_and_sync.py [--interval SECONDS]
"""

import os
import sys
import time
import subprocess
import argparse

REPO_DIR = os.path.dirname(os.path.abspath(__file__))


def get_git_status():
    res = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPO_DIR,
        capture_output=True,
        text=True
    )
    return res.stdout.strip()


def sync_to_github():
    status = get_git_status()
    if not status:
        return False

    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Changes detected:\n{status}")
    print("Staging all changes...")
    subprocess.run(["git", "add", "-A"], cwd=REPO_DIR, check=True)

    commit_msg = f"Auto-sync: {time.strftime('%Y-%m-%d %H:%M:%S')}"
    subprocess.run(["git", "commit", "-m", commit_msg], cwd=REPO_DIR, check=True)

    print("Pushing to GitHub (origin main)...")
    res = subprocess.run(["git", "push", "origin", "main"], cwd=REPO_DIR, capture_output=True, text=True)
    if res.returncode == 0:
        print("✓ Pushed successfully to GitHub!")
        return True
    else:
        print(f"Push warning/failed: {res.stderr.strip()}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Auto-sync football-ticker repository to GitHub.")
    parser.add_argument("--interval", type=int, default=10, help="Check interval in seconds (default: 10)")
    parser.add_argument("--once", action="store_true", help="Sync once and exit")
    args = parser.parse_args()

    if args.once:
        synced = sync_to_github()
        if not synced:
            print("Working tree is clean. Nothing to sync.")
        return

    print(f"Starting Gridiron Live auto-sync watcher (interval: {args.interval}s)...")
    print(f"Repository: {REPO_DIR}")

    try:
        while True:
            try:
                sync_to_github()
            except Exception as e:
                print(f"Auto-sync error: {e}")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopping auto-sync watcher.")


if __name__ == "__main__":
    main()
