"""Tool registry."""

from .bash import BashTool
from .read import ReadFileTool
from .write import WriteFileTool
from .edit import EditFileTool
from .glob_tool import GlobTool
from .grep import GrepTool
from .agent import AgentTool
from .read_paper import ReadPaperTool
from .paper_index import BuildPaperIndexTool, SearchPaperTool
from .paper_library_langchain import AddPaperToLibraryTool, SearchPaperLibraryTool
from .compare_papers import ComparePapersTool
from .paper_library import (
    AddPaperRecordTool,
    ListPaperLibraryTool,
    UpdatePaperMetadataTool,
    RemovePaperRecordTool,
    ExportPaperLibraryTool,
)

ALL_TOOLS = [
    BashTool(),
    ReadFileTool(),
    WriteFileTool(),
    EditFileTool(),
    GlobTool(),
    GrepTool(),
    AgentTool(),
    ReadPaperTool(),
    BuildPaperIndexTool(),
    SearchPaperTool(),
    AddPaperToLibraryTool(),
    SearchPaperLibraryTool(),
    ComparePapersTool(),
    AddPaperRecordTool(),
    ListPaperLibraryTool(),
    UpdatePaperMetadataTool(),
    RemovePaperRecordTool(),
    ExportPaperLibraryTool(),
]


def get_tool(name: str):
    """Look up a tool by name."""
    for t in ALL_TOOLS:
        if t.name == name:
            return t
    return None
