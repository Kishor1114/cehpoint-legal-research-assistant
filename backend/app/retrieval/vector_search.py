
from pathlib import Path

import chromadb
from fastembed import TextEmbedding
from sqlalchemy.orm import Session

from app.config import PROJECT_ROOT
from app.database.models import LegalChunk, LegalSection, LegalDocument


MODEL_NAME = "BAAI/bge-small-en-v1.5"
COLLECTION_NAME = "legal_chunks"

VECTOR_STORE_DIR = PROJECT_ROOT / "data" / "vector_store"

_embedding_model = None


def get_embedding_model():

    global _embedding_model

    if _embedding_model is None:
        _embedding_model = TextEmbedding(
            model_name=MODEL_NAME
        )

    return _embedding_model


def generate_embeddings(texts: list[str]) -> list[list[float]]:

    model = get_embedding_model()

    return [
        embedding.tolist()
        for embedding in model.embed(texts)
    ]


def get_vector_collection():

    VECTOR_STORE_DIR.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(
        path=str(VECTOR_STORE_DIR)
    )

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    return collection


def build_vector_index(db: Session) -> dict:

    collection = get_vector_collection()

    records = (
        db.query(LegalChunk, LegalSection, LegalDocument)
        .join(
            LegalSection,
            LegalChunk.section_id == LegalSection.id
        )
        .join(
            LegalDocument,
            LegalSection.document_id == LegalDocument.id
        )
        .order_by(LegalChunk.id)
        .all()
    )

    if not records:
        return {
            "status": "empty",
            "chunks_indexed": 0,
        }

    indexed = 0
    batch_size = 64

    for start in range(0, len(records), batch_size):

        batch = records[start:start + batch_size]

        ids = []
        documents = []
        metadatas = []

        for chunk, section, document in batch:

            ids.append(str(chunk.id))
            documents.append(chunk.content)

            metadatas.append({
                "chunk_id": chunk.id,
                "section_id": section.id,
                "document_id": document.id,
                "section_number": section.section_number,
                "node_type": section.node_type,
                "document_title": document.title,
                "section_title": section.title or "",
                "page_start": section.page_start or -1,
                "page_end": section.page_end or -1,
                "source_filename": document.source_filename or "",
            })

        embeddings = generate_embeddings(documents)

        collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )

        indexed += len(batch)

    return {
        "status": "success",
        "chunks_indexed": indexed,
        "collection_count": collection.count(),
        "embedding_model": MODEL_NAME,
    }


def semantic_search(
    query: str,
    limit: int = 5,
) -> list[dict]:

    collection = get_vector_collection()

    if collection.count() == 0:
        return []

    query_embedding = generate_embeddings([query])[0]

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(limit, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    matches = []

    ids = results.get("ids", [[]])[0]
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    for chunk_id, content, metadata, distance in zip(
        ids, documents, metadatas, distances
    ):
        matches.append({
            "chunk_id": int(chunk_id),
            "section_id": metadata["section_id"],
            "document_id": metadata["document_id"],
            "section_number": metadata["section_number"],
            "node_type": metadata["node_type"],
            "document_title": metadata["document_title"],
            "title": metadata["section_title"],
            "page_start": metadata["page_start"],
            "page_end": metadata["page_end"],
            "source_filename": metadata["source_filename"],
            "content": content,
            "distance": float(distance),
        })

    return matches
