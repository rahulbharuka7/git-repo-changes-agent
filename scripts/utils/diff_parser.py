"""Diff parsing utilities."""

import re
from typing import List, Set

from .models import DiffData, DiffHunk, FileChange


class DiffParser:
    """Parses diff content to extract meaningful information."""
    
    def __init__(self) -> None:
        """Initialize parser with language-specific patterns."""
        
        # Python patterns
        self.python_patterns = {
            "function": re.compile(r'^\+\s*def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\('),
            "class": re.compile(r'^\+\s*class\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*[\(:]'),
            "import": re.compile(r'^\+\s*(?:from\s+\S+\s+)?import\s+(.+)'),
            "decorator": re.compile(r'^\+\s*@([a-zA-Z_][a-zA-Z0-9_.]*)'),
        }
        
        # JavaScript/TypeScript patterns
        self.js_patterns = {
            "function": re.compile(r'^\+\s*(?:export\s+)?(?:async\s+)?function\s+([a-zA-Z_$][a-zA-Z0-9_$]*)\s*\('),
            "arrow_function": re.compile(r'^\+\s*(?:export\s+)?(?:const|let|var)\s+([a-zA-Z_$][a-zA-Z0-9_$]*)\s*=\s*(?:async\s+)?\('),
            "class": re.compile(r'^\+\s*(?:export\s+)?class\s+([a-zA-Z_$][a-zA-Z0-9_$]*)\s*'),
            "interface": re.compile(r'^\+\s*(?:export\s+)?interface\s+([a-zA-Z_$][a-zA-Z0-9_$]*)\s*'),
            "type": re.compile(r'^\+\s*(?:export\s+)?type\s+([a-zA-Z_$][a-zA-Z0-9_$]*)\s*='),
        }
        
        # HTTP/API patterns
        self.api_patterns = {
            "route": re.compile(r'^\+.*[@\.](?:route|get|post|put|delete|patch)\s*\(\s*["\']([^"\']+)["\']'),
            "endpoint": re.compile(r'^\+.*["\']/((?:[^/"\s]+/?)*)["\']'),
            "fastapi": re.compile(r'^\+\s*@app\.(?:get|post|put|delete|patch)\s*\(\s*["\']([^"\']+)["\']'),
            "flask": re.compile(r'^\+\s*@app\.route\s*\(\s*["\']([^"\']+)["\']'),
        }
        
        # CLI patterns
        self.cli_patterns = {
            "click_command": re.compile(r'^\+\s*@(?:click\.)?command\s*\(\s*["\']?([^"\')\s]*)["\']?'),
            "argparse": re.compile(r'^\+.*\.add_argument\s*\(\s*["\']([^"\']+)["\']'),
            "flag": re.compile(r'^\+.*["\']--?([a-zA-Z0-9-_]+)["\']'),
        }
        
        # Config patterns
        self.config_patterns = {
            "env_var": re.compile(r'^\+.*["\']([A-Z][A-Z0-9_]*)["\']'),
            "yaml_key": re.compile(r'^\+\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:'),
            "json_key": re.compile(r'^\+\s*["\']([a-zA-Z_][a-zA-Z0-9_]*)["\']s*:'),
        }
    
    def extract_added_functions(self, file_change: FileChange) -> List[str]:
        """Extract names of added functions from a file change."""
        functions = []
        
        if not file_change.language:
            return functions
        
        patterns = {}
        if file_change.language == "python":
            patterns = self.python_patterns
        elif file_change.language in ["javascript", "typescript"]:
            patterns = self.js_patterns
        
        for hunk in file_change.hunks:
            for line in hunk.patch.split('\n'):
                if line.startswith('+'):
                    # Check function patterns
                    if "function" in patterns:
                        match = patterns["function"].search(line)
                        if match:
                            functions.append(match.group(1))
                    
                    # Check arrow function patterns (JS/TS)
                    if "arrow_function" in patterns:
                        match = patterns["arrow_function"].search(line)
                        if match:
                            functions.append(match.group(1))
        
        return functions
    
    def extract_added_classes(self, file_change: FileChange) -> List[str]:
        """Extract names of added classes from a file change."""
        classes = []
        
        if not file_change.language:
            return classes
        
        patterns = {}
        if file_change.language == "python":
            patterns = self.python_patterns
        elif file_change.language in ["javascript", "typescript"]:
            patterns = self.js_patterns
        
        for hunk in file_change.hunks:
            for line in hunk.patch.split('\n'):
                if line.startswith('+') and "class" in patterns:
                    match = patterns["class"].search(line)
                    if match:
                        classes.append(match.group(1))
        
        return classes
    
    def extract_api_routes(self, file_change: FileChange) -> List[str]:
        """Extract API routes from a file change."""
        routes = []
        
        for hunk in file_change.hunks:
            for line in hunk.patch.split('\n'):
                if line.startswith('+'):
                    # Check various API route patterns
                    for pattern in self.api_patterns.values():
                        match = pattern.search(line)
                        if match:
                            route = match.group(1)
                            if route and route not in routes:
                                routes.append(route)
        
        return routes
    
    def extract_cli_commands(self, file_change: FileChange) -> List[str]:
        """Extract CLI commands and flags from a file change."""
        commands = []
        
        for hunk in file_change.hunks:
            for line in hunk.patch.split('\n'):
                if line.startswith('+'):
                    # Check CLI patterns
                    for pattern in self.cli_patterns.values():
                        match = pattern.search(line)
                        if match:
                            cmd = match.group(1)
                            if cmd and cmd not in commands:
                                commands.append(cmd)
        
        return commands
    
    def extract_config_keys(self, file_change: FileChange) -> List[str]:
        """Extract configuration keys from a file change."""
        keys = []
        
        # Check if this is a config file
        config_files = {
            ".env", ".env.example", "config.yml", "config.yaml", 
            "settings.json", "package.json", "pyproject.toml",
            "requirements.txt", "Dockerfile"
        }
        
        file_name = file_change.path.split('/')[-1]
        if not any(file_name.endswith(cf) or file_name == cf for cf in config_files):
            return keys
        
        for hunk in file_change.hunks:
            for line in hunk.patch.split('\n'):
                if line.startswith('+'):
                    # Check config patterns
                    for pattern in self.config_patterns.values():
                        match = pattern.search(line)
                        if match:
                            key = match.group(1)
                            if key and key not in keys:
                                keys.append(key)
        
        return keys
    
    def extract_dependency_changes(self, file_change: FileChange) -> List[str]:
        """Extract dependency changes from package files."""
        deps = []
        
        # Check if this is a dependency file
        dep_files = {
            "requirements.txt", "pyproject.toml", "package.json", 
            "Pipfile", "poetry.lock", "yarn.lock", "go.mod"
        }
        
        file_name = file_change.path.split('/')[-1]
        if file_name not in dep_files:
            return deps
        
        for hunk in file_change.hunks:
            for line in hunk.patch.split('\n'):
                if line.startswith('+'):
                    # Extract package names from different formats
                    if file_name == "requirements.txt":
                        # Format: package==version or package>=version
                        match = re.search(r'^[+]\s*([a-zA-Z0-9_-]+)', line)
                        if match:
                            deps.append(match.group(1))
                    elif file_name == "package.json":
                        # Format: "package": "version"
                        match = re.search(r'^[+]\s*["\']([^"\']+)["\']s*:', line)
                        if match:
                            deps.append(match.group(1))
        
        return deps
    
    def get_hunk_line_range(self, hunk: DiffHunk, added_only: bool = True) -> str:
        """Get line range string for a hunk."""
        if added_only and hunk.new_lines > 0:
            end_line = hunk.new_start + hunk.new_lines - 1
            return f"+{hunk.new_start}-{end_line}"
        elif not added_only and hunk.old_lines > 0:
            end_line = hunk.old_start + hunk.old_lines - 1
            return f"-{hunk.old_start}-{end_line}"
        else:
            return f"+{hunk.new_start}"
