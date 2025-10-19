"""Tests for diff parsing functionality."""

import json
from pathlib import Path

import pytest

from scripts.utils.diff_parser import DiffParser
from scripts.utils.models import DiffData, DiffHunk, FileChange


class TestDiffParser:
    """Test cases for DiffParser."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.parser = DiffParser()
        
        # Load sample diff data
        fixtures_dir = Path(__file__).parent / "fixtures"
        with open(fixtures_dir / "sample_diff.json") as f:
            diff_dict = json.load(f)
        self.diff_data = DiffData(**diff_dict)
    
    def test_extract_added_functions_python(self):
        """Test extraction of added Python functions."""
        # Find the api.py file change
        api_file = next(f for f in self.diff_data.files if f.path == "src/api.py")
        
        functions = self.parser.extract_added_functions(api_file)
        
        assert "get_items" in functions
        assert len(functions) == 1
    
    def test_extract_api_routes(self):
        """Test extraction of API routes."""
        # Find the routes.py file change
        routes_file = next(f for f in self.diff_data.files if f.path == "src/routes.py")
        
        routes = self.parser.extract_api_routes(routes_file)
        
        assert "/v1/items" in routes
        assert len(routes) == 1
    
    def test_extract_cli_commands(self):
        """Test extraction of CLI commands."""
        # Find the commands.py file change
        cli_file = next(f for f in self.diff_data.files if f.path == "cli/commands.py")
        
        commands = self.parser.extract_cli_commands(cli_file)
        
        # Should extract the command name and format option
        assert any("format" in cmd for cmd in commands)
    
    def test_extract_dependency_changes(self):
        """Test extraction of dependency changes."""
        # Find the requirements.txt file change
        req_file = next(f for f in self.diff_data.files if f.path == "requirements.txt")
        
        deps = self.parser.extract_dependency_changes(req_file)
        
        assert "fastapi" in deps
        assert "uvicorn" in deps
        assert len(deps) == 2
    
    def test_get_hunk_line_range(self):
        """Test line range extraction from hunks."""
        hunk = DiffHunk(
            old_start=10,
            old_lines=0,
            new_start=10,
            new_lines=5,
            patch="test patch"
        )
        
        line_range = self.parser.get_hunk_line_range(hunk, added_only=True)
        assert line_range == "+10-14"
        
        line_range = self.parser.get_hunk_line_range(hunk, added_only=False)
        assert line_range == "+10"  # No old lines to show
    
    def test_extract_functions_no_language(self):
        """Test function extraction when language is not detected."""
        file_change = FileChange(
            path="unknown.txt",
            status="M",
            language=None,
            hunks=[
                DiffHunk(
                    old_start=1,
                    old_lines=0,
                    new_start=1,
                    new_lines=1,
                    patch="+def some_function():"
                )
            ]
        )
        
        functions = self.parser.extract_added_functions(file_change)
        assert len(functions) == 0
    
    def test_extract_classes_python(self):
        """Test extraction of Python classes."""
        file_change = FileChange(
            path="test.py",
            status="M",
            language="python",
            hunks=[
                DiffHunk(
                    old_start=1,
                    old_lines=0,
                    new_start=1,
                    new_lines=2,
                    patch="+class TestClass:\n+    pass"
                )
            ]
        )
        
        classes = self.parser.extract_added_classes(file_change)
        assert "TestClass" in classes
    
    def test_extract_config_keys_env_file(self):
        """Test extraction of config keys from .env files."""
        file_change = FileChange(
            path=".env.example",
            status="M",
            language=None,
            hunks=[
                DiffHunk(
                    old_start=1,
                    old_lines=0,
                    new_start=1,
                    new_lines=2,
                    patch='+DATABASE_URL="sqlite:///test.db"\n+API_KEY="your_key_here"'
                )
            ]
        )
        
        keys = self.parser.extract_config_keys(file_change)
        assert "DATABASE_URL" in keys
        assert "API_KEY" in keys
    
    def test_extract_config_keys_non_config_file(self):
        """Test that config extraction ignores non-config files."""
        file_change = FileChange(
            path="src/main.py",
            status="M",
            language="python",
            hunks=[
                DiffHunk(
                    old_start=1,
                    old_lines=0,
                    new_start=1,
                    new_lines=1,
                    patch='+DATABASE_URL = "test"'
                )
            ]
        )
        
        keys = self.parser.extract_config_keys(file_change)
        assert len(keys) == 0  # Should not extract from non-config files


class TestDiffHunkParsing:
    """Test cases for diff hunk parsing."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.parser = DiffParser()
    
    def test_parse_simple_hunk(self):
        """Test parsing a simple diff hunk."""
        diff_output = """@@ -10,0 +10,3 @@
+def new_function():
+    return True
+"""
        
        hunks = self.parser._parse_diff_hunks(diff_output)
        
        assert len(hunks) == 1
        hunk = hunks[0]
        assert hunk.old_start == 10
        assert hunk.old_lines == 0
        assert hunk.new_start == 10
        assert hunk.new_lines == 3
        assert "def new_function():" in hunk.patch
    
    def test_parse_multiple_hunks(self):
        """Test parsing multiple diff hunks."""
        diff_output = """@@ -10,0 +10,2 @@
+line 1
+line 2
@@ -20,1 +22,2 @@
-old line
+new line 1
+new line 2"""
        
        hunks = self.parser._parse_diff_hunks(diff_output)
        
        assert len(hunks) == 2
        
        # First hunk
        assert hunks[0].old_start == 10
        assert hunks[0].new_start == 10
        assert hunks[0].new_lines == 2
        
        # Second hunk
        assert hunks[1].old_start == 20
        assert hunks[1].new_start == 22
        assert hunks[1].old_lines == 1
        assert hunks[1].new_lines == 2
    
    def test_parse_empty_diff(self):
        """Test parsing empty diff output."""
        hunks = self.parser._parse_diff_hunks("")
        assert len(hunks) == 0
    
    def test_parse_hunk_with_context(self):
        """Test parsing hunk with context lines."""
        diff_output = """@@ -5,3 +5,4 @@
 context line 1
 context line 2
+new line
 context line 3"""
        
        hunks = self.parser._parse_diff_hunks(diff_output)
        
        assert len(hunks) == 1
        hunk = hunks[0]
        assert "context line 1" in hunk.patch
        assert "+new line" in hunk.patch
        assert "context line 3" in hunk.patch
