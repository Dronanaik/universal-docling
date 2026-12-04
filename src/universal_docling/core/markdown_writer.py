"""Self-contained Markdown renderer and collision-safe file writer."""

from __future__ import annotations

from pathlib import Path

from universal_docling.exceptions import MarkdownGenerationError
from universal_docling.models import (
    CollisionPolicy,
    ContentUnit,
    DocumentSource,
    ExtractionOutput,
    FormatGroup,
    TableData,
)


def escape_markdown_cell(value: str) -> str:
    """Escape pipe characters and newlines for clean Markdown table cells."""
    return value.replace("|", "\\|").replace("\r\n", " ").replace("\n", " ").strip()


def render_table_markdown(table: TableData) -> str:
    """Render a TableData model as a GitHub-Flavored Markdown table."""
    lines: list[str] = []
    if table.caption:
        lines.append(f"**{table.caption}**")
        lines.append("")

    headers = table.headers
    rows = table.rows
    if not headers and rows:
        column_count = max(len(row) for row in rows)
        headers = [f"Column {index + 1}" for index in range(column_count)]

    if not headers:
        return ""

    column_count = len(headers)
    lines.append("| " + " | ".join(escape_markdown_cell(h) for h in headers) + " |")
    lines.append("| " + " | ".join("---" for _ in range(column_count)) + " |")
    for row in rows:
        padded = list(row) + [""] * max(0, column_count - len(row))
        cells = [escape_markdown_cell(str(cell)) for cell in padded[:column_count]]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


class MarkdownWriter:
    """Generates self-contained Markdown output and writes a single .md file."""

    def render_markdown(
        self, source: DocumentSource, extraction_output: ExtractionOutput
    ) -> str:
        """Render normalized extraction units into clean, self-contained Markdown."""
        sections: list[str] = [f"# {source.original_filename}"]

        for unit in extraction_output.units:
            rendered_unit = self.render_unit(unit, source.format_group)
            if rendered_unit:
                sections.append(rendered_unit)

        return "\n\n".join(sections).strip() + "\n"

    def render_unit(
        self, unit: ContentUnit, format_group: FormatGroup | None
    ) -> str:
        """Render a single ContentUnit with format-appropriate structural markers."""
        parts: list[str] = []

        if format_group == FormatGroup.PDF or unit.unit_type == "page":
            parts.append(f"<!-- Page {unit.unit_index} -->\n## Page {unit.unit_index}")
        elif format_group == FormatGroup.POWERPOINT or unit.unit_type == "slide":
            slide_heading = (
                f"## Slide {unit.unit_index}: {unit.title}"
                if unit.title and unit.title != f"Slide {unit.unit_index}"
                else f"## Slide {unit.unit_index}"
            )
            parts.append(slide_heading)
        elif format_group == FormatGroup.EXCEL or unit.unit_type == "sheet":
            sheet_name = unit.title or f"Sheet {unit.unit_index}"
            hidden_suffix = " (Hidden)" if unit.is_hidden else ""
            parts.append(f"## Sheet: {sheet_name}{hidden_suffix}")
        elif unit.title and unit.unit_type == "image":
            parts.append(f"## Image: {unit.title}")

        if unit.text.strip():
            parts.append(unit.text.strip())

        for table in unit.tables:
            rendered_table = render_table_markdown(table)
            if rendered_table:
                parts.append(rendered_table)

        for visual in unit.visual_descriptions:
            visual_lines = [f"### Visual Content ({visual.label})"]
            if visual.description.strip():
                visual_lines.append(visual.description.strip())
            if visual.extracted_text and visual.extracted_text.strip():
                visual_lines.append(f"**Extracted Visual Text:**\n\n{visual.extracted_text.strip()}")
            parts.append("\n\n".join(visual_lines))

        if unit.speaker_notes and unit.speaker_notes.strip():
            parts.append(f"> **Speaker Notes:** {unit.speaker_notes.strip()}")

        return "\n\n".join(parts).strip()

    def resolve_output_path(
        self,
        original_filename: str,
        output_directory: Path,
        collision_policy: CollisionPolicy,
    ) -> Path:
        """Resolve the target .md path while enforcing the configured collision policy."""
        stem = Path(original_filename).stem or "document"
        candidate = output_directory / f"{stem}.md"

        if not candidate.exists():
            return candidate

        if collision_policy == CollisionPolicy.OVERWRITE:
            return candidate

        if collision_policy == CollisionPolicy.FAIL:
            raise MarkdownGenerationError(
                f"Output file already exists at '{candidate}'. "
                "Configure collision_policy='rename' or 'overwrite' to handle duplicates.",
                filename=original_filename,
                stage="markdown_writer",
            )

        counter = 1
        while True:
            renamed = output_directory / f"{stem}_{counter}.md"
            if not renamed.exists():
                return renamed
            counter += 1

    def write_markdown_file(
        self,
        source: DocumentSource,
        extraction_output: ExtractionOutput,
        output_directory: Path,
        collision_policy: CollisionPolicy,
    ) -> tuple[Path, str]:
        """Render and write a single .md file to output_directory."""
        markdown_content = self.render_markdown(source, extraction_output)
        try:
            output_directory.mkdir(parents=True, exist_ok=True)
            target_path = self.resolve_output_path(
                original_filename=source.original_filename,
                output_directory=output_directory,
                collision_policy=collision_policy,
            )
            target_path.write_text(markdown_content, encoding="utf-8")
            return target_path, markdown_content
        except MarkdownGenerationError:
            raise
        except OSError as exc:
            raise MarkdownGenerationError(
                f"Failed to write Markdown output to '{output_directory}': {exc}",
                filename=source.original_filename,
                stage="markdown_writer",
            ) from exc
