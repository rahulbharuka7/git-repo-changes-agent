"""README editor for applying targeted section updates."""

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .models import DocUpdateItem, DocUpdatePlan


class ReadmeEditor:
    """Edits README.md files with section-based updates."""
    
    def __init__(self, readme_path: str) -> None:
        """Initialize editor with README file path."""
        self.readme_path = Path(readme_path)
        self.original_content = ""
        self.modified_content = ""
        
        if self.readme_path.exists():
            self.original_content = self.readme_path.read_text(encoding='utf-8')
            self.modified_content = self.original_content
    
    def apply_plan(self, plan: DocUpdatePlan) -> bool:
        """Apply a documentation update plan to the README."""
        
        if not plan.doc_update_plan:
            return False  # No changes to apply
        
        content_changed = False
        
        for item in plan.doc_update_plan:
            if self._apply_update_item(item):
                content_changed = True
        
        return content_changed
    
    def _apply_update_item(self, item: DocUpdateItem) -> bool:
        """Apply a single update item to the README."""
        
        section_anchor = item.section_anchor.strip()
        
        # Find the section in the content
        section_start, section_end = self._find_section_bounds(section_anchor)
        
        if section_start == -1:
            # Section doesn't exist
            if item.change_type == "add":
                return self._add_new_section(section_anchor, item.replacement_text)
            else:
                return False  # Can't modify/remove non-existent section
        
        # Apply the change based on type
        if item.change_type == "modify":
            return self._modify_section(section_start, section_end, item.replacement_text)
        elif item.change_type == "remove":
            return self._remove_section(section_start, section_end)
        elif item.change_type == "add":
            # Section exists, so we'll modify it instead
            return self._modify_section(section_start, section_end, item.replacement_text)
        
        return False
    
    def _find_section_bounds(self, section_anchor: str) -> Tuple[int, int]:
        """Find the start and end positions of a section."""
        
        lines = self.modified_content.split('\n')
        section_start = -1
        section_end = len(lines)
        
        # Normalize section anchor for comparison
        target_header = section_anchor.strip().lower()
        if not target_header.startswith('#'):
            target_header = f"## {target_header}"
        
        # Find section start
        for i, line in enumerate(lines):
            line_stripped = line.strip().lower()
            if line_stripped == target_header or line_stripped.startswith(target_header + ' '):
                section_start = i
                break
        
        if section_start == -1:
            return -1, -1
        
        # Find section end (next heading at same or higher level)
        section_level = len(re.match(r'^#+', lines[section_start]).group())
        
        for i in range(section_start + 1, len(lines)):
            line = lines[i].strip()
            if line.startswith('#'):
                heading_level = len(re.match(r'^#+', line).group())
                if heading_level <= section_level:
                    section_end = i
                    break
        
        return section_start, section_end
    
    def _modify_section(self, start: int, end: int, new_content: str) -> bool:
        """Modify an existing section with new content."""
        
        lines = self.modified_content.split('\n')
        
        # Keep the section header
        section_header = lines[start]
        
        # Prepare new content lines
        new_lines = [section_header]
        if new_content.strip():
            # Add empty line after header if content doesn't start with one
            if not new_content.startswith('\n'):
                new_lines.append('')
            new_lines.extend(new_content.strip().split('\n'))
        
        # Replace the section
        new_content_lines = lines[:start] + new_lines + lines[end:]
        new_content_str = '\n'.join(new_content_lines)
        
        if new_content_str != self.modified_content:
            self.modified_content = new_content_str
            return True
        
        return False
    
    def _remove_section(self, start: int, end: int) -> bool:
        """Remove a section entirely."""
        
        lines = self.modified_content.split('\n')
        
        # Remove the section (including header)
        new_content_lines = lines[:start] + lines[end:]
        new_content_str = '\n'.join(new_content_lines)
        
        if new_content_str != self.modified_content:
            self.modified_content = new_content_str
            return True
        
        return False
    
    def _add_new_section(self, section_anchor: str, content: str) -> bool:
        """Add a new section to the README."""
        
        # Find the best place to insert the new section
        insertion_point = self._find_insertion_point(section_anchor)
        
        lines = self.modified_content.split('\n')
        
        # Prepare new section
        new_section_lines = []
        if insertion_point > 0 and lines[insertion_point - 1].strip():
            new_section_lines.append('')  # Add blank line before section
        
        new_section_lines.append(section_anchor)
        if content.strip():
            new_section_lines.append('')  # Add blank line after header
            new_section_lines.extend(content.strip().split('\n'))
        
        # Insert the new section
        new_content_lines = (
            lines[:insertion_point] + 
            new_section_lines + 
            lines[insertion_point:]
        )
        new_content_str = '\n'.join(new_content_lines)
        
        if new_content_str != self.modified_content:
            self.modified_content = new_content_str
            return True
        
        return False
    
    def _find_insertion_point(self, section_anchor: str) -> int:
        """Find the best insertion point for a new section."""
        
        lines = self.modified_content.split('\n')
        
        # Define section order preferences
        section_order = [
            "overview", "installation", "install", "setup", "usage", 
            "api", "configuration", "config", "examples", "changelog"
        ]
        
        # Extract section name from anchor
        section_name = re.sub(r'^#+\s*', '', section_anchor.lower()).strip()
        
        # Find where this section should go based on order
        try:
            target_index = section_order.index(section_name)
        except ValueError:
            # Unknown section, add at end
            return len(lines)
        
        # Find existing sections and their positions
        section_positions = []
        for i, line in enumerate(lines):
            if line.strip().startswith('##'):
                existing_section = re.sub(r'^#+\s*', '', line.lower()).strip()
                try:
                    existing_index = section_order.index(existing_section)
                    section_positions.append((existing_index, i))
                except ValueError:
                    continue
        
        # Find insertion point
        for order_idx, line_idx in section_positions:
            if order_idx > target_index:
                return line_idx
        
        # Add at end if no later section found
        return len(lines)
    
    def save(self) -> bool:
        """Save the modified content to file."""
        
        if self.modified_content == self.original_content:
            return False  # No changes to save
        
        self.readme_path.write_text(self.modified_content, encoding='utf-8')
        return True
    
    def get_diff_preview(self) -> str:
        """Get a preview of changes that would be made."""
        
        if self.modified_content == self.original_content:
            return "No changes"
        
        # Simple diff preview
        original_lines = self.original_content.split('\n')
        modified_lines = self.modified_content.split('\n')
        
        diff_lines = []
        max_lines = max(len(original_lines), len(modified_lines))
        
        for i in range(max_lines):
            orig_line = original_lines[i] if i < len(original_lines) else ""
            mod_line = modified_lines[i] if i < len(modified_lines) else ""
            
            if orig_line != mod_line:
                if orig_line and not mod_line:
                    diff_lines.append(f"- {orig_line}")
                elif mod_line and not orig_line:
                    diff_lines.append(f"+ {mod_line}")
                elif orig_line != mod_line:
                    diff_lines.append(f"- {orig_line}")
                    diff_lines.append(f"+ {mod_line}")
        
        return '\n'.join(diff_lines[:50])  # Limit preview length
    
    def validate_markdown(self) -> List[str]:
        """Validate markdown structure and return any issues."""
        
        issues = []
        lines = self.modified_content.split('\n')
        
        # Check for proper heading hierarchy
        prev_level = 0
        for i, line in enumerate(lines):
            if line.strip().startswith('#'):
                match = re.match(r'^(#+)', line.strip())
                if match:
                    level = len(match.group(1))
                    if level > prev_level + 1:
                        issues.append(f"Line {i+1}: Heading level jumps from {prev_level} to {level}")
                    prev_level = level
        
        # Check for empty sections
        section_start = None
        for i, line in enumerate(lines):
            if line.strip().startswith('##'):
                if section_start is not None:
                    # Check if previous section was empty
                    section_content = lines[section_start+1:i]
                    if not any(line.strip() for line in section_content):
                        issues.append(f"Line {section_start+1}: Empty section detected")
                section_start = i
        
        return issues
    
    def get_section_content(self, section_anchor: str) -> Optional[str]:
        """Get the content of a specific section."""
        
        start, end = self._find_section_bounds(section_anchor)
        if start == -1:
            return None
        
        lines = self.modified_content.split('\n')
        section_lines = lines[start+1:end]  # Exclude the header
        
        # Remove leading empty lines
        while section_lines and not section_lines[0].strip():
            section_lines.pop(0)
        
        return '\n'.join(section_lines)
    
    def list_sections(self) -> List[str]:
        """List all sections in the README."""
        
        sections = []
        lines = self.modified_content.split('\n')
        
        for line in lines:
            if line.strip().startswith('##'):
                sections.append(line.strip())
        
        return sections
