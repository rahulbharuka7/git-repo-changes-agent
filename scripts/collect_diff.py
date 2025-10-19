#!/usr/bin/env python3
"""Collect Git diff data between commits."""

import json
import os
import sys
from pathlib import Path
from typing import Optional

import click

# Add utils to path
sys.path.insert(0, str(Path(__file__).parent))

from utils.git_io import DiffCollector, GitError
from utils.models import PRInfo


@click.command()
@click.option(
    "--base", 
    help="Base commit SHA", 
    default=lambda: os.getenv("BASE_SHA", "")
)
@click.option(
    "--head", 
    help="Head commit SHA", 
    default=lambda: os.getenv("HEAD_SHA", "")
)
@click.option(
    "--event", 
    type=click.Choice(["push", "pull_request"]),
    help="Event type",
    default=lambda: os.getenv("EVENT_TYPE", "push")
)
@click.option(
    "--pr-number",
    type=int,
    help="Pull request number",
    default=lambda: int(os.getenv("PR_NUMBER", "0")) or None
)
@click.option(
    "--output",
    type=click.Path(),
    help="Output file path",
    default="artifacts/diff.json"
)
@click.option(
    "--repo-path",
    type=click.Path(exists=True),
    help="Repository path",
    default="."
)
def main(
    base: str,
    head: str,
    event: str,
    pr_number: Optional[int],
    output: str,
    repo_path: str
) -> None:
    """Collect Git diff data between commits."""
    
    try:
        # Initialize collector
        collector = DiffCollector(repo_path)
        
        # Resolve SHAs if needed
        if not base or not head:
            if event == "push":
                # For push events, try to get from GitHub context
                base = base or os.getenv("GITHUB_EVENT_BEFORE", "")
                head = head or os.getenv("GITHUB_SHA", "")
                
                if not base:
                    # Fallback to HEAD~1
                    try:
                        head = head or collector.get_current_sha()
                        base = collector._run_git_command(["rev-parse", f"{head}~1"])
                    except GitError:
                        click.echo("Error: Could not determine base SHA", err=True)
                        sys.exit(1)
            
            elif event == "pull_request":
                # For PR events, get from GitHub context
                base = base or os.getenv("GITHUB_BASE_REF", "")
                head = head or os.getenv("GITHUB_HEAD_REF", "")
                
                if base and head:
                    # Resolve refs to SHAs
                    try:
                        base = collector._run_git_command(["rev-parse", f"origin/{base}"])
                        head = collector._run_git_command(["rev-parse", f"origin/{head}"])
                    except GitError:
                        # Try without origin prefix
                        try:
                            base = collector._run_git_command(["rev-parse", base])
                            head = collector._run_git_command(["rev-parse", head])
                        except GitError:
                            click.echo("Error: Could not resolve PR refs", err=True)
                            sys.exit(1)
        
        if not base or not head:
            click.echo("Error: Base and head SHAs are required", err=True)
            sys.exit(1)
        
        click.echo(f"Collecting diff: {base[:8]}...{head[:8]}")
        
        # Collect PR info if available
        pr_info = None
        if pr_number:
            # In a real implementation, you might fetch PR info from GitHub API
            # For now, we'll use environment variables if available
            pr_info = PRInfo(
                number=pr_number,
                title=os.getenv("PR_TITLE", ""),
                body=os.getenv("PR_BODY", ""),
                labels=os.getenv("PR_LABELS", "").split(",") if os.getenv("PR_LABELS") else []
            )
        
        # Collect diff data
        diff_data = collector.collect_diff(base, head, pr_info)
        
        # Ensure output directory exists
        output_path = Path(output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save to file
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(diff_data.model_dump(), f, indent=2)
        
        # Also output to stdout for pipeline use
        print(json.dumps(diff_data.model_dump(), indent=2))
        
        click.echo(f"Diff data saved to {output_path}")
        click.echo(f"Found {len(diff_data.files)} changed files")
        
        # Summary
        if diff_data.files:
            click.echo("\nChanged files:")
            for file_change in diff_data.files[:10]:  # Show first 10
                status_map = {
                    "A": "Added",
                    "M": "Modified", 
                    "D": "Deleted",
                    "R": "Renamed",
                    "C": "Copied"
                }
                status = status_map.get(file_change.status, file_change.status)
                click.echo(f"  {status}: {file_change.path}")
            
            if len(diff_data.files) > 10:
                click.echo(f"  ... and {len(diff_data.files) - 10} more files")
        
    except GitError as e:
        click.echo(f"Git error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"Unexpected error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
