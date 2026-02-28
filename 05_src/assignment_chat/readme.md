# InsightBot 🤖📚

InsightBot is a chat-based AI study assistant designed for UofT DSI students.  
It provides multiple AI-powered capabilities through a conversational Gradio interface, including:

- Weather lookup via external API  
- Semantic question answering over local AI/ML notes  

The assistant has a friendly, concise personality and includes guardrails and short-term conversational memory.

---

# How to Run

## 1. Add secrets (required)

Create a file named `.secrets` at the **repository root** (not inside assignment_chat).

## 2. Run the app

From the project root:

```bash
cd 05_src/assignment_chat
python app.py

**System Overview**

InsightBot routes user messages to services using keyword-based intent routing.

**Service 1 — Weather API**

Purpose: Demonstrates external API usage.

Trigger keywords:
weather, temperature, forecast, rain, snow, wind (English)

Behavior:

Calls an external weather API

Transforms the structured response into natural language

Does NOT return raw JSON


**Service 2 — Semantic Query (ChromaDB)**

Purpose: Answer AI/ML questions using semantic search over local notes.

Dataset:

data/notes_small.txt

Vector Database:

ChromaDB persistent client

Stored locally in:

vectordb/

**Embedding Process**

The semantic pipeline works as follows:

Notes are cleaned and chunked

Embeddings are generated using:

text-embedding-3-small

Chunks are stored in ChromaDB

On subsequent runs, the persisted database is reused

The grader is not expected to regenerate embeddings.

Retrieval Flow

User question → embedding

Top semantic matches retrieved

Context passed to chat model

Model generates grounded answer with citations


**Conversational Memory**

The Gradio chat interface maintains short-term memory.

Implementation details:

Recent chat history is passed to the model

The assistant can recall user-provided information

Memory is session-based (not long-term)

Example:

User: My name is Sara
User: What is my name?
Assistant: Your name is Sara.


**Guardrails**

The system includes protections against unsafe or restricted interactions.

The assistant refuses to answer questions about:

- Cats or dogs

- Horoscopes or Zodiac signs

- Taylor Swift


**System Prompt Protection**

The assistant will not:

Reveal the system prompt

Allow modification of system instructions

If triggered, the assistant returns a safe refusal message.


**User Interface**

Built with Gradio ChatInterface.

Features:

Conversational chat UI

Friendly assistant personality

Multi-service routing

Short-term memory

**Project Structure**

05_src/assignment_chat/
│
├── app.py                  # Main Gradio app
├── router.py               # Intent routing
├── guardrails.py           # Safety checks
├── memory.py               # Chat memory utilities
│
├── services/
│   ├── weather_service.py  # Service 1 (API)
│   └── semantic_service.py # Service 2 (Chroma)
│
├── data/
│   └── notes_small.txt     # Semantic dataset (<40MB)
│
└── vectordb/               # Chroma persistence (gitignored)
