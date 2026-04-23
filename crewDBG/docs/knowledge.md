# CrewDBG Knowledge Integration Guide

CrewDBG supports PDF files as knowledge bases, giving agents contextual intelligence from vulnerability research papers, API documentation, exploit technique guides, and any other reference material.

## Table of Contents

- [Overview](#overview)
- [How Knowledge Works](#how-knowledge-works)
- [Loading PDFs](#loading-pdfs)
  - [Via API Upload](#via-api-upload)
  - [Via Analysis Request](#via-analysis-request)
  - [Programmatically](#programmatically)
- [How Agents Use Knowledge](#how-agents-use-knowledge)
- [Configuration](#configuration)
  - [Chunk Size and Overlap](#chunk-size-and-overlap)
  - [Embeddings](#embeddings)
  - [Storage](#storage)
- [Recommended PDFs by Workflow](#recommended-pdfs-by-workflow)
- [Knowledge Manager API](#knowledge-manager-api)
- [Architecture Details](#architecture-details)
- [Troubleshooting](#troubleshooting)

## Overview

When you provide PDF files to CrewDBG, they are:

1. **Extracted** -- Text is pulled from each PDF page using `pdfplumber`
2. **Chunked** -- Text is split into overlapping segments (default: 4000 chars with 200 char overlap)
3. **Embedded** -- Each chunk is converted to a vector using an embedding model
4. **Stored** -- Vectors are saved in a ChromaDB collection for similarity search
5. **Queried** -- During analysis, agents automatically search the knowledge base for context relevant to their current task

## How Knowledge Works

```
PDF files
    │
    ▼
PDFKnowledgeSource (pdfplumber extracts text)
    │
    ▼
Chunking (split into ~4000 char segments with overlap)
    │
    ▼
Embedding (OpenAI text-embedding-3-small by default)
    │
    ▼
ChromaDB vector store (persistent on disk)
    │
    ▼
Agent queries during task execution
    │
    ├── "How does VirtualProtect work?" → finds relevant API docs
    ├── "What are common DEP bypass techniques?" → finds exploit technique refs
    └── "What does CreateRemoteThread do?" → finds Windows API documentation
```

## Loading PDFs

### Via API Upload

Upload PDF files to the running CrewDBG server:

```bash
# Upload one or more PDFs
curl -X POST http://localhost:8000/knowledge/upload \
  -F "files=@windows_api_reference.pdf" \
  -F "files=@rop_techniques.pdf" \
  -F "files=@heap_exploitation.pdf"

# Response:
# {"uploaded": ["/tmp/crewdbg_knowledge/windows_api_reference.pdf", ...], "total_knowledge_pdfs": 3}
```

Uploaded PDFs persist for the lifetime of the server and are automatically used in all subsequent analysis requests.

```bash
# List loaded PDFs
curl http://localhost:8000/knowledge/list

# Clear all knowledge
curl -X DELETE http://localhost:8000/knowledge/clear
```

### Via Analysis Request

Specify PDF paths directly in an analysis request:

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Find ROP gadgets for a VirtualProtect call",
    "crew_type": "exploit",
    "pdf_paths": [
      "/path/to/dep_bypass_techniques.pdf",
      "/path/to/virtualprotect_api.pdf"
    ]
  }'
```

These PDFs are used for that specific request in addition to any previously uploaded PDFs.

### Programmatically

Use the `KnowledgeManager` directly in Python:

```python
from crewdbg.knowledge.manager import KnowledgeManager

km = KnowledgeManager(
    storage_path="./my_knowledge_db",
    chunk_size=4000,
    chunk_overlap=200,
)

# Load PDFs into a Knowledge instance
knowledge = km.load_pdf_knowledge([
    "/path/to/paper1.pdf",
    "/path/to/paper2.pdf",
])

# Or get raw PDFKnowledgeSource instances for agent construction
sources = km.get_pdf_sources(["/path/to/paper.pdf"])

# Use with an agent factory
from crewdbg.agents import ExploitAnalystFactory
from crewdbg.tools.bridge_client import BridgeClient

agent = ExploitAnalystFactory.create(
    bridge_client=BridgeClient(),
    knowledge_sources=sources,
)
```

## How Agents Use Knowledge

Knowledge retrieval happens automatically during task execution. When an agent starts working on a task:

1. The agent's current context (task description, previous results) generates a query
2. The knowledge store performs similarity search against the embedded chunks
3. The top results (default: 5) are injected into the agent's context
4. The agent can reference this information while reasoning and using tools

**You don't need to do anything special** -- just load the PDFs and the agents will use them when relevant.

### Example

Given a PDF about DEP bypass techniques and the prompt "Build a ROP chain for DEP bypass":

1. Agent starts the exploit construction task
2. Knowledge query: "DEP bypass ROP chain techniques"
3. Knowledge returns chunks about VirtualProtect, VirtualAlloc, and WriteProcessMemory techniques
4. Agent reads the technique descriptions and applies them using the debugger tools
5. Agent finds specific gadgets and builds the chain informed by the reference material

## Configuration

### Chunk Size and Overlap

In `src/crewdbg/config/settings.yaml`:

```yaml
knowledge:
  chunk_size: 4000        # Characters per chunk
  chunk_overlap: 200      # Overlap between consecutive chunks
```

**Guidelines:**
- **Larger chunks** (6000-8000): Better context per result, fewer results fit in context window. Good for detailed technical documents.
- **Smaller chunks** (2000-3000): More granular retrieval, more results possible. Good for API references with many short entries.
- **Overlap**: Prevents information loss at chunk boundaries. 200-400 chars is usually sufficient.

### Embeddings

Configure the embedding model in `settings.yaml`:

```yaml
embedder:
  provider: "openai"
  config:
    model: "text-embedding-3-small"    # Fast, good quality
    # model: "text-embedding-3-large"  # Higher quality, slower
```

**Supported providers** (via crewAI's embedding system):
- `openai` -- OpenAI embeddings (requires `OPENAI_API_KEY`)
- `huggingface` -- Local HuggingFace sentence transformers (no API key needed)
- `cohere` -- Cohere embeddings
- `google` -- Google embeddings
- `ollama` -- Local Ollama models

**Using HuggingFace for offline/free embeddings:**

```yaml
embedder:
  provider: "huggingface"
  config:
    model: "sentence-transformers/all-MiniLM-L6-v2"
```

### Storage

```yaml
knowledge:
  storage_path: "./knowledge_db"    # Where ChromaDB stores vectors
```

The storage is persistent -- PDFs are only re-processed if the storage is cleared. This means subsequent server starts reuse existing embeddings.

## Recommended PDFs by Workflow

### Exploit Development (`!crewdbg exploit`)

- Windows API documentation (VirtualProtect, VirtualAlloc, WriteProcessMemory)
- ROP technique papers (e.g., Corelan tutorials)
- DEP/ASLR bypass research
- Format string exploitation guides
- SEH exploitation references

### Malware Analysis (`!crewdbg malware`)

- Windows API documentation (file, registry, network, process APIs)
- Common packer documentation (UPX, Themida, etc.)
- C2 protocol references
- Anti-analysis technique catalogs
- MITRE ATT&CK technique descriptions

### Vulnerability Research (`!crewdbg vuln`)

- CWE descriptions for common vulnerability types
- Fuzzing methodology papers
- Memory corruption vulnerability taxonomies
- CVSS scoring guidelines
- Platform-specific vulnerability patterns

### General Analysis

- Target application documentation
- Protocol specifications
- Architecture reference manuals (x86/x64 instruction set)
- Compiler-specific patterns (MSVC, GCC)

## Knowledge Manager API

**Source:** `src/crewdbg/knowledge/manager.py`

### KnowledgeManager

```python
KnowledgeManager(
    storage_path: str = "./knowledge_db",    # ChromaDB storage path
    chunk_size: int = 4000,                  # Characters per chunk
    chunk_overlap: int = 200,                # Overlap between chunks
    embedder: dict | None = None,            # Embedding config (provider + config)
)
```

**Methods:**

#### `load_pdf_knowledge(pdf_paths, collection_name=None)`

Load PDFs into a `Knowledge` instance with vector storage.

- `pdf_paths`: List of file paths to PDF files
- `collection_name`: Optional name for the vector collection (auto-generated from path hash if omitted)
- Returns: `crewai.Knowledge` instance
- Caches results -- repeated calls with the same paths return the cached instance

#### `get_pdf_sources(pdf_paths)`

Get raw `PDFKnowledgeSource` instances for passing to agent `knowledge_sources`.

- `pdf_paths`: List of file paths
- Returns: `list[PDFKnowledgeSource]`

#### `clear_cache()`

Clear the in-memory knowledge cache. Does not delete the ChromaDB storage on disk.

## Architecture Details

CrewDBG's knowledge system builds on crewAI's existing infrastructure:

```
KnowledgeManager (crewdbg)
    │
    ▼
PDFKnowledgeSource (crewai.knowledge.source)
    │
    ├── pdfplumber: PDF text extraction
    ├── _chunk_text(): Split into overlapping segments
    └── _save_documents(): Store chunks
    │
    ▼
Knowledge (crewai.knowledge)
    │
    ├── sources: List[BaseKnowledgeSource]
    ├── storage: KnowledgeStorage (ChromaDB wrapper)
    └── query(): Similarity search
    │
    ▼
KnowledgeStorage (crewai.knowledge.storage)
    │
    ├── save(): Store chunks with embeddings
    └── search(): Find relevant chunks by query
    │
    ▼
ChromaDB / Vector Store
```

The `KnowledgeManager` is a thin layer that:
1. Creates `PDFKnowledgeSource` instances from file paths
2. Wraps them in a `Knowledge` object
3. Caches results to avoid re-processing
4. Generates stable collection names from path hashes

## Troubleshooting

### "No relevant knowledge found" / agents don't use PDF context

- Check that PDFs contain extractable text (not scanned images). Use `pdfplumber` directly to verify:
  ```python
  import pdfplumber
  with pdfplumber.open("my_file.pdf") as pdf:
      for page in pdf.pages:
          print(page.extract_text()[:200])
  ```
- Try reducing `chunk_size` for more granular retrieval
- Ensure your embedding API key is set and working

### PDFs with scanned pages

`pdfplumber` extracts text from PDF text layers, not from images. For scanned PDFs, you'll need OCR preprocessing. Consider using crewAI's `CrewDoclingSource` instead, which handles complex layouts.

### Large PDFs are slow to load

- First load involves extraction + embedding, which can take minutes for large PDFs
- Subsequent loads use cached embeddings (stored in `knowledge_db/`)
- Consider splitting very large PDFs into topic-specific smaller files

### Embedding costs

OpenAI's `text-embedding-3-small` costs ~$0.02 per 1M tokens. A typical 100-page PDF generates ~50K tokens of text. For cost-free operation, use HuggingFace embeddings (see [Configuration](#embeddings)).

### ChromaDB errors

- Delete the `knowledge_db/` directory to reset the vector store
- Ensure you have write permissions to the `storage_path`
- ChromaDB requires `sqlite3` -- this is included in Python's standard library
