
import os
import re
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from openai import OpenAI
from langchain_openai import ChatOpenAI

from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

# return history
def _history_to_messages(history) -> List:
    """
    Gradio ChatInterface history is list of tuples: [(user, bot), ...]
    Convert to LangChain messages.
    """
    messages = []
    if not history:
        return messages

    for user_text, bot_text in history:
        if user_text:
            messages.append(HumanMessage(content=str(user_text)))
        if bot_text:
            messages.append(AIMessage(content=str(bot_text)))
    return messages

# Load secrets reliably (absolute path)
SECRETS_PATH = Path(__file__).resolve().parents[2] / ".secrets"
load_dotenv(SECRETS_PATH)

API_GATEWAY_KEY = os.getenv("API_GATEWAY_KEY")
if not API_GATEWAY_KEY:
    raise ValueError("API_GATEWAY_KEY is not set. Check your .secrets file and load_dotenv path.")

BASE_URL = "https://k7uffyg03f.execute-api.us-east-1.amazonaws.com/prod/openai/v1"

# Gateway OpenAI client (for embeddings)
client = OpenAI(
    base_url=BASE_URL,
    api_key="any value",
    default_headers={"x-api-key": API_GATEWAY_KEY},
)

# LangChain chat model through same gateway
CHAT_MODEL_NAME = os.getenv("CHAT_MODEL_NAME", "gpt-4o-mini")
_chat = ChatOpenAI(
    model=CHAT_MODEL_NAME,
    api_key="any value",
    base_url=BASE_URL,
    default_headers={"x-api-key": API_GATEWAY_KEY},
)

EMBED_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
_openai_client = client




# -----------------------------
# Embedding function for Chroma
# -----------------------------
class OpenAIEmbeddingFunction:
    def __init__(self, model: str = EMBED_MODEL):
        self.model = model
        self._name = f"openai-{model}"

    def name(self) -> str:
        return self._name

    @staticmethod
    def _to_text(x) -> str:
    # Chroma/LangChain sometimes passes dicts or other objects
        if x is None:
            return ""
        if isinstance(x, str):
            return x
        if isinstance(x, dict):
            # common keys
            for k in ("text", "content", "query", "document"):
                if k in x and isinstance(x[k], str):
                    return x[k]
            return str(x)
        return str(x)

    def embed_query(self, input=None, text=None, **kwargs) -> List[List[float]]:
        q_raw = input if input is not None else text
        q = self._to_text(q_raw).strip()
        if not q:
            raise ValueError(f"embed_query: empty query after normalization (got {type(q_raw)}: {q_raw})")

        resp = _openai_client.embeddings.create(model=self.model, input=[q])
        vec = resp.data[0].embedding
        return [vec]  # <-- IMPORTANT: wrap in list

    def embed_documents(self, texts=None, documents=None, input=None, **kwargs) -> List[List[float]]:
        batch_raw = texts or documents or input
        if batch_raw is None:
            raise ValueError("embed_documents: missing texts/documents")

        # ensure list[str]
        batch = []
        for item in batch_raw:
            t = self._to_text(item).strip()
            if t:
                batch.append(t)

        if not batch:
            raise ValueError("embed_documents: all documents became empty after normalization")

        resp = _openai_client.embeddings.create(model=self.model, input=batch)
        return [d.embedding for d in resp.data]

    # 
    def __call__(self, input: List[str]) -> List[List[float]]:
        return self.embed_documents(input)


# -----------------------------
# Chunking utils
# -----------------------------
def _clean_text(t: str) -> str:
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _chunk_text(text: str, chunk_size: int = 900, overlap: int = 150) -> List[str]:
    text = text.strip()
    chunks = []
    i = 0
    while i < len(text):
        chunk = text[i : i + chunk_size]
        chunk = chunk.strip()
        if chunk:
            chunks.append(chunk)
        i += max(1, chunk_size - overlap)
    return chunks


import chromadb
from chromadb.api.models.Collection import Collection

# -----------------------------
# Config
# -----------------------------
BASE_DIR = os.path.dirname(os.path.dirname(__file__))  # assignment_chat/
DATA_PATH = os.path.join(BASE_DIR, "data", "notes_small.txt")
DB_DIR = os.path.join(BASE_DIR, "vectordb")
COLLECTION_NAME = "dsi_notes"


# -----------------------------
# Chroma init + ingest (persist)
# -----------------------------
def _get_collection() -> Collection:
    os.makedirs(DB_DIR, exist_ok=True)

    client = chromadb.PersistentClient(path=DB_DIR)
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=OpenAIEmbeddingFunction(),
        metadata={"hnsw:space": "cosine"},
    )
    return collection


def _ensure_index(collection: Collection) -> None:
    if collection.count() > 0:
        return

    if not os.path.exists(DATA_PATH):
        raise FileNotFoundError(f"notes file not found at: {DATA_PATH}")

    with open(DATA_PATH, "r", encoding="utf-8") as f:
        raw = f.read()

    raw = _clean_text(raw)
    chunks = _chunk_text(raw)

    ids = [f"chunk-{i}" for i in range(len(chunks))]
    metadatas = [{"source": "notes_small.txt", "chunk_index": i} for i in range(len(chunks))]

    collection.add(
        ids=ids,
        documents=chunks,
        metadatas=metadatas,
    )


# -----------------------------
# Public service function
# -----------------------------
def semantic_service(user_message: str, history=None) -> str:
    """
    Service 2: answer using semantic retrieval over local notes with Chroma persistence.
    """
    try:
        collection = _get_collection()
        _ensure_index(collection)

        # Retrieve top matches
        res = collection.query(
            query_texts=[user_message],
            n_results=4,
            include=["documents", "metadatas", "distances"],
        )

        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]

        if not docs:
            return "I couldn’t find anything relevant in the notes. Try rephrasing your question."

        # Build a compact context
        context_blocks: List[str] = []
        citations: List[str] = []
        for i, (doc, meta, dist) in enumerate(zip(docs, metas, dists), start=1):
            snippet = doc[:260].strip()
            citations.append(f"[{i}] {meta.get('source')} (chunk {meta.get('chunk_index')}, distance={dist:.3f})")
            context_blocks.append(f"[{i}] {doc}")

        context = "\n\n".join(context_blocks)

        # Ask the LLM to answer using retrieved context (not pure copy-paste)
        prompt = f"""You are InsightBot, a practical UofT DSI study assistant.
Use ONLY the provided notes context to answer.
If the context is insufficient, say what is missing and suggest what to ask next.
Keep it short and clear.

User question: {user_message}

Notes context:
{context}
"""

        messages = []

        # 1) System personality
        messages.append(SystemMessage(content="You are InsightBot, a practical UofT DSI study assistant."))

        # 2) Add conversation history (short-term memory)
        messages.extend(_history_to_messages((history or [])[-6:]))

        # 3) Add the current user query with retrieved context
        messages.append(HumanMessage(content=f"""
        You are InsightBot.

        FIRST:
        - If the user message is personal conversation (name, greeting, small talk),
        respond naturally using conversation history.

        SECOND:
        - If the question is about AI/ML concepts,
        use the provided notes context.

        If the context is insufficient, say what is missing.

        User question: {user_message}

        Notes context:
        {context}
        """))

        answer = _chat.invoke(messages).content.strip()

        # Return answer + small citations section
        return (
            answer
            + "\n\n---\n"
            + "Sources (semantic matches):\n"
            + "\n".join(f"- {c}" for c in citations)
        )

    except Exception as e:
        return f"Semantic service error: {repr(e)}"