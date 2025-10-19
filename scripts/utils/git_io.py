"""Git I/O utilities for collecting diffs and repository information."""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple

from .models import DiffData, DiffHunk, FileChange, PRInfo


class GitError(Exception):
    """Git operation error."""
    pass


class DiffCollector:
    """Collects and processes Git diffs."""
    
    def __init__(self, repo_path: str = ".") -> None:
        """Initialize with repository path."""
        self.repo_path = Path(repo_path)
        
    def _run_git_command(self, args: List[str]) -> str:
        """Run a git command and return output."""
        try:
            result = subprocess.run(
                ["git"] + args,
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                check=True
            )
            return result.stdout.strip()
        except subprocess.CalledProcessError as e:
            raise GitError(f"Git command failed: {e.stderr}") from e
    
    def _get_file_language(self, file_path: str) -> Optional[str]:
        """Determine file language from extension."""
        ext_map = {
            ".py": "python",
            ".js": "javascript", 
            ".ts": "typescript",
            ".go": "go",
            ".java": "java",
            ".cpp": "cpp",
            ".c": "c",
            ".rs": "rust",
            ".rb": "ruby",
            ".php": "php",
            ".sh": "bash",
            ".yml": "yaml",
            ".yaml": "yaml",
            ".json": "json",
            ".toml": "toml",
            ".md": "markdown",
            ".dockerfile": "dockerfile",
        }
        
        suffix = Path(file_path).suffix.lower()
        return ext_map.get(suffix)
    
    def _parse_diff_hunks(self, diff_output: str) -> List[DiffHunk]:
        """Parse unified diff output into hunks."""
        hunks = []
        lines = diff_output.split('\n')
        
        current_hunk = None
        hunk_lines = []
        
        for line in lines:
            # Match hunk header: @@ -old_start,old_count +new_start,new_count @@
            hunk_match = re.match(r'^@@\s+-(\d+)(?:,(\d+))?\s+\+(\d+)(?:,(\d+))?\s+@@', line)
            if hunk_match:
                # Save previous hunk if exists
                if current_hunk is not None:
                    current_hunk.patch = '\n'.join(hunk_lines)
                    hunks.append(current_hunk)
                
                # Start new hunk
                old_start = int(hunk_match.group(1))
                old_lines = int(hunk_match.group(2) or 1)
                new_start = int(hunk_match.group(3))
                new_lines = int(hunk_match.group(4) or 1)
                
                current_hunk = DiffHunk(
                    old_start=old_start,
                    old_lines=old_lines,
                    new_start=new_start,
                    new_lines=new_lines,
                    patch=""
                )
                hunk_lines = []
            elif current_hunk is not None:
                hunk_lines.append(line)
        
        # Save last hunk
        if current_hunk is not None:
            current_hunk.patch = '\n'.join(hunk_lines)
            hunks.append(current_hunk)
        
        return hunks
    
    def _get_commit_messages(self, base_sha: str, head_sha: str) -> List[str]:
        """Get commit messages between base and head."""
        try:
            output = self._run_git_command([
                "log", "--pretty=format:%s", f"{base_sha}..{head_sha}"
            ])
            return [msg.strip() for msg in output.split('\n') if msg.strip()]
        except GitError:
            return []
    
    def collect_diff(
        self, 
        base_sha: str, 
        head_sha: str,
        pr_info: Optional[PRInfo] = None
    ) -> DiffData:
        """Collect diff data between two commits."""
        
        # Ensure we have the commits
        try:
            self._run_git_command(["fetch", "--depth=2"])
        except GitError:
            pass  # May fail in shallow repos, continue anyway
        
        # Get file status changes
        name_status_output = self._run_git_command([
            "diff", "--name-status", f"{base_sha}...{head_sha}"
        ])
        
        files = []
        for line in name_status_output.split('\n'):
            if not line.strip():
                continue
                
            parts = line.split('\t')
            if len(parts) < 2:
                continue
                
            status = parts[0][0]  # First character is the status
            file_path = parts[1]
            
            # Get detailed diff for this file
            try:
                diff_output = self._run_git_command([
                    "diff", "--unified=0", f"{base_sha}...{head_sha}", "--", file_path
                ])
                hunks = self._parse_diff_hunks(diff_output)
            except GitError:
                hunks = []
            
            files.append(FileChange(
                path=file_path,
                status=status,  # type: ignore
                language=self._get_file_language(file_path),
                hunks=hunks
            ))
        
        # Get commit messages
        commit_messages = self._get_commit_messages(base_sha, head_sha)
        
        return DiffData(
            base=base_sha,
            head=head_sha,
            files=files,
            commit_messages=commit_messages,
            pr=pr_info
        )
    
    def resolve_merge_base(self, base_ref: str, head_ref: str) -> str:
        """Resolve merge base between two refs."""
        return self._run_git_command(["merge-base", base_ref, head_ref])
    
    def get_current_sha(self) -> str:
        """Get current HEAD SHA."""
        return self._run_git_command(["rev-parse", "HEAD"])
    
    def commit_changes(
        self, 
        files: List[str], 
        message: str,
        author_name: str = "README Bot",
        author_email: str = "readme-bot@github-actions"
    ) -> str:
        """Commit changes to repository."""
        
        # Configure git user
        self._run_git_command(["config", "user.name", author_name])
        self._run_git_command(["config", "user.email", author_email])
        
        # Add files
        for file_path in files:
            self._run_git_command(["add", file_path])
        
        # Check if there are changes to commit
        try:
            self._run_git_command(["diff", "--cached", "--quiet"])
            return ""  # No changes to commit
        except GitError:
            pass  # There are changes, continue with commit
        
        # Commit changes
        return self._run_git_command(["commit", "-m", message])
    
    def create_branch(self, branch_name: str, base_ref: str = "HEAD") -> None:
        """Create and checkout a new branch."""
        self._run_git_command(["checkout", "-b", branch_name, base_ref])
    
    def push_branch(self, branch_name: str, remote: str = "origin") -> None:
        """Push branch to remote."""
        self._run_git_command(["push", "-u", remote, branch_name])
