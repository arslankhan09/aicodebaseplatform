AI Codebase Intelligence Platform

An AI-powered codebase intelligence platform that enables developers to ingest, understand, search, and interact with large software repositories using natural language.

The system processes source-code repositories, extracts meaningful code chunks and metadata, generates semantic embeddings, and stores them in PostgreSQL with pgvector. Developers can then ask questions about their codebase and retrieve the most relevant files, code sections, and implementation details using a RAG (Retrieval-Augmented Generation) pipeline.

Key Features
🔍 Semantic Code Search — Search source code using natural-language questions.
🧠 RAG-based Code Understanding — Retrieve relevant code before generating an answer.
📦 Repository Ingestion — Scan and process software repositories automatically.
✂️ Semantic Code Chunking — Break source files into meaningful searchable chunks.
🧬 Vector Embeddings — Generate 768-dimensional embeddings using all-mpnet-base-v2.
🗄️ PostgreSQL + pgvector — Store and perform similarity searches over code embeddings.
🤖 LLM-powered Answers — Generate contextual answers from retrieved code.
📚 Source-aware Responses — Return relevant repository, file, chunk, and line information.
⚡ FastAPI Backend — Expose the codebase intelligence system through APIs.
🌐 Interactive Frontend — Chat with the codebase using a developer-friendly interface.



GitHub Repository
       ↓
Repository Scanner
       ↓
Metadata Extraction
       ↓
Code Parser
       ↓
Semantic Chunking
       ↓
Embedding Model
       ↓
PostgreSQL + pgvector
       ↓
Semantic Vector Search
       ↓
Relevant Code Chunks
       ↓
RAG Pipeline
       ↓
LLM
       ↓
Natural Language Answer



Tech Stack

Backend

Python
FastAPI
PostgreSQL
pgvector

AI / ML

Large Language Models
Retrieval-Augmented Generation (RAG)
Sentence Transformers
Semantic Search
Vector Embeddings

Code Intelligence

Repository scanning
Code metadata extraction
Semantic code chunking
Source-aware retrieval
Project Goal

The goal of this project is to build an AI developer assistant that understands software repositories, allowing developers to interact with their codebase through natural language rather than manually navigating files and searching through source code.






