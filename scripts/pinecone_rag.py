"""Pinecone Vector RAG Integration for AI Research Agent.

Enables indexing documents and retrieving grounded evidence using Pinecone API.
Uses Pinecone's serverless vector store and integrated embedding inference.
"""
from pathlib import Path
import argparse
import os
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from research_agent.core import Source, pdf_sources, statements
from research_agent.tools import LLM

# Load environment variables
load_dotenv(ROOT / '.env')


def get_pinecone_client():
    """Initialize Pinecone client and ensure the index exists."""
    try:
        from pinecone import Pinecone, ServerlessSpec
    except ImportError:
        print("\n[ERROR] Pinecone SDK not installed. Run:\n   pip install pinecone\n", file=sys.stderr)
        sys.exit(1)

    api_key = os.getenv("PINECONE_API_KEY")
    if not api_key:
        print("\n[ERROR] PINECONE_API_KEY is not set in .env or environment.\n", file=sys.stderr)
        sys.exit(1)

    pc = Pinecone(api_key=api_key)
    index_name = os.getenv("PINECONE_INDEX_NAME", "research-agent-index")

    # Check or create serverless index
    existing_indexes = [idx["name"] for idx in pc.list_indexes()]
    if index_name not in existing_indexes:
        print(f"Creating Pinecone index '{index_name}' (dimension 1024, metric cosine)...")
        cloud = os.getenv("PINECONE_CLOUD", "aws")
        region = os.getenv("PINECONE_REGION", "us-east-1")
        pc.create_index(
            name=index_name,
            dimension=1024,
            metric="cosine",
            spec=ServerlessSpec(cloud=cloud, region=region)
        )
        print(f"Index '{index_name}' created successfully.")

    return pc, pc.Index(index_name), index_name


def chunk_text(text: str, max_chars: int = 1200) -> list[str]:
    """Split text into sentence-aware chunks."""
    sents = statements(text)
    if not sents:
        return [text[:max_chars]] if text.strip() else []

    chunks, current = [], []
    current_len = 0
    for s in sents:
        if current_len + len(s) > max_chars and current:
            chunks.append(" ".join(current))
            current = []
            current_len = 0
        current.append(s)
        current_len += len(s) + 1
    if current:
        chunks.append(" ".join(current))
    return chunks


def index_pdf_file(pdf_path: str, pc, index):
    """Parse a PDF, generate embeddings with Pinecone inference, and upsert vectors."""
    path = Path(pdf_path).resolve()
    if not path.exists():
        print(f"[ERROR] File not found: {path}", file=sys.stderr)
        return False

    print(f"Reading PDF: {path.name}...")
    data = path.read_bytes()
    sources = pdf_sources(data, path.name)

    records = []
    print(f"Extracting chunks from {len(sources)} pages...")

    texts_to_embed = []
    metadata_list = []

    for src in sources:
        chunks = chunk_text(src.text)
        for chunk_idx, chunk in enumerate(chunks):
            texts_to_embed.append(chunk)
            metadata_list.append({
                "source_id": src.id,
                "title": src.title,
                "location": f"{src.location} (chunk {chunk_idx + 1})",
                "text": chunk[:1000]  # Store excerpt in metadata
            })

    if not texts_to_embed:
        print("No text content found to index.")
        return False

    print(f"Generating embeddings for {len(texts_to_embed)} chunks via Pinecone Inference API...")
    # Embed in batches of 64
    batch_size = 64
    for i in range(0, len(texts_to_embed), batch_size):
        batch_texts = texts_to_embed[i:i + batch_size]
        batch_meta = metadata_list[i:i + batch_size]

        embeddings = pc.inference.embed(
            model="multilingual-e5-large",
            inputs=batch_texts,
            parameters={"input_type": "passage", "truncate": "END"}
        )

        vectors = []
        for text, meta, emb in zip(batch_texts, batch_meta, embeddings):
            vectors.append({
                "id": str(uuid.uuid4()),
                "values": emb.values,
                "metadata": meta
            })

        index.upsert(vectors=vectors)

    print(f"Successfully indexed {len(texts_to_embed)} chunks into Pinecone!")
    return True


def query_pinecone(query_text: str, pc, index, top_k: int = 5):
    """Retrieve top-k relevant chunks from Pinecone using vector similarity."""
    print(f"Generating query embedding...")
    query_emb = pc.inference.embed(
        model="multilingual-e5-large",
        inputs=[query_text],
        parameters={"input_type": "query", "truncate": "END"}
    )

    results = index.query(
        vector=query_emb[0].values,
        top_k=top_k,
        include_metadata=True
    )

    matches = results.get("matches", [])
    retrieved_sources = []
    for rank, m in enumerate(matches, 1):
        meta = m.get("metadata", {})
        score = m.get("score", 0.0)
        retrieved_sources.append({
            "citation": f"[S{rank}]",
            "score": round(score, 4),
            "title": meta.get("title", "Unknown"),
            "location": meta.get("location", ""),
            "text": meta.get("text", "")
        })
    return retrieved_sources


def answer_grounded(query_text: str, sources: list[dict]):
    """Send retrieved Pinecone context to the LLM for grounded answer generation."""
    if not sources:
        return "No relevant sources found in Pinecone vector index."

    context_lines = []
    for s in sources:
        context_lines.append(f"{s['citation']} Title: {s['title']} | Location: {s['location']}\nExcerpt: {s['text']}\n")
    context_str = "\n".join(context_lines)

    system_prompt = (
        "You are an AI research assistant. Answer the user query strictly using the provided source context. "
        "Cite your statements with the corresponding source citation (e.g. [S1], [S2]). "
        "If the context does not contain sufficient information, state that clearly."
    )

    user_prompt = f"Evidence from Pinecone Vector Index:\n\n{context_str}\n\nQuestion: {query_text}\n\nAnswer:"

    print("\nSynthesizing grounded answer with configured LLM...")
    llm = LLM()
    return llm.complete(system=system_prompt, prompt=user_prompt)


def main():
    parser = argparse.ArgumentParser(description="Pinecone Vector RAG for AI Research Agent")
    parser.add_argument("--index-pdf", type=str, help="Path to PDF file to index in Pinecone")
    parser.add_argument("--query", type=str, help="Search query or question to retrieve and answer")
    parser.add_argument("--top-k", type=int, default=4, help="Number of evidence chunks to retrieve (default: 4)")
    args = parser.parse_args()

    pc, index, index_name = get_pinecone_client()
    print(f"Connected to Pinecone Index: {index_name}")

    if args.index_pdf:
        index_pdf_file(args.index_pdf, pc, index)

    if args.query:
        print(f"\n--- Querying Pinecone for: '{args.query}' ---")
        sources = query_pinecone(args.query, pc, index, top_k=args.top_k)

        print("\n--- Retrieved Vector Evidence ---")
        for s in sources:
            print(f"{s['citation']} (Score: {s['score']}) {s['title']} - {s['location']}")
            print(f"    \"{s['text'][:140]}...\"\n")

        answer = answer_grounded(args.query, sources)
        print("--- Grounded Answer ---")
        print(answer)

    if not args.index_pdf and not args.query:
        parser.print_help()


if __name__ == "__main__":
    main()
