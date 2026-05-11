import os
import re
from typing import List
from dataclasses import dataclass, field


@dataclass
class Chunk:
    content: str
    source_file: str
    section: str = ""
    chunk_index: int = 0
    metadata: dict = field(default_factory=dict)


class KnowledgeLoader:
    def __init__(self, knowledge_path: str, chunk_size: int = 800, chunk_overlap: int = 100):
        self.knowledge_path = knowledge_path
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def load_all(self) -> List[Chunk]:
        chunks = []
        for root, _, files in os.walk(self.knowledge_path):
            for file in files:
                if file.endswith(".md"):
                    filepath = os.path.join(root, file)
                    relative_path = os.path.relpath(filepath, self.knowledge_path)
                    chunks.extend(self._load_file(filepath, relative_path))
        return chunks

    def _load_file(self, filepath: str, source_file: str) -> List[Chunk]:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        chunks = []
        sections = self._split_by_headers(content)

        for section_title, section_content in sections:
            if not section_content.strip():
                continue
            section_chunks = self._chunk_text(section_content.strip())
            for i, chunk_text in enumerate(section_chunks):
                chunks.append(Chunk(
                    content=f"## {section_title}\n{chunk_text}" if section_title else chunk_text,
                    source_file=source_file,
                    section=section_title,
                    chunk_index=i,
                    metadata={"source": source_file, "section": section_title},
                ))

        return chunks

    def _split_by_headers(self, content: str) -> List[tuple]:
        header_pattern = re.compile(r"^(#{1,4})\s+(.+)$", re.MULTILINE)
        matches = list(header_pattern.finditer(content))

        if not matches:
            return [("", content)]

        sections = []
        for i, match in enumerate(matches):
            title = match.group(2).strip()
            start = match.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
            sections.append((title, content[start:end].strip()))

        return sections

    def _chunk_text(self, text: str) -> List[str]:
        if len(text) <= self.chunk_size:
            return [text]

        chunks = []
        start = 0
        while start < len(text):
            end = start + self.chunk_size
            if end >= len(text):
                chunks.append(text[start:])
                break

            break_point = text.rfind("\n", start, end)
            if break_point == -1 or break_point < start + self.chunk_size // 2:
                break_point = text.rfind("。", start, end)
            if break_point == -1 or break_point < start + self.chunk_size // 2:
                break_point = text.rfind("；", start, end)
            if break_point == -1 or break_point < start + self.chunk_size // 2:
                break_point = end

            chunks.append(text[start:break_point + 1].strip())
            start = break_point + 1 - self.chunk_overlap
            if start < 0:
                start = 0

        return chunks


knowledge_loader = None


def get_knowledge_loader(knowledge_path: str, chunk_size: int = 800, chunk_overlap: int = 100) -> KnowledgeLoader:
    global knowledge_loader
    if knowledge_loader is None:
        knowledge_loader = KnowledgeLoader(knowledge_path, chunk_size, chunk_overlap)
    return knowledge_loader
