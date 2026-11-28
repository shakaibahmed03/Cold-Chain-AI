import hashlib
import os
from pathlib import Path

from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter
)

# Load the latest environment variables
load_dotenv(override=True)

INDEX_NAME = os.getenv("PINECONE_INDEX")

# Number of values in each embedding vector
DIMENSION = 1536

# Location of our SOP document
SOP_PATH = Path("data/policy/Cold_Chain_Incident_SOP_v2.md")

# Define Markdown heading levels
headers = [
    ("#", "Header_1"),
    ("##", "Header_2"),
    ("###", "Header_3")
]

# Split the document into logical sections
sections = MarkdownHeaderTextSplitter(
    headers_to_split_on=headers
).split_text(SOP_PATH.read_text())

# Split larger sections into smaller chunks
chunks = RecursiveCharacterTextSplitter(
    chunk_size=600,
    chunk_overlap=60
).split_documents(sections)

# Attach the original filename to each chunk
for c in chunks:
    c.metadata["source"] = SOP_PATH.name


# Connect to Pinecone
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))

# Create the index only if it doesn't exist
if not pc.has_index(INDEX_NAME):
    pc.create_index(
        name=INDEX_NAME,
        dimension=DIMENSION,
        metric="cosine",
        spec=ServerlessSpec(
            cloud="aws",
            region="us-east-1"
        )
    )

# Ensure the index is ready before uploading
while not pc.describe_index(INDEX_NAME).status["ready"]:
    time.sleep(1)


# Generate a consistent ID for each chunk
ids = [
    hashlib.md5(c.page_content.encode()).hexdigest()
    for c in chunks
]

# Configure Pinecone and the embedding model
store = PineconeVectorStore(
    index_name=INDEX_NAME,
    embedding=OpenAIEmbeddings(
        model=os.getenv("EMBEDDING_MODEL")
    )
)

# Generate embeddings and upload documents
store.add_documents(chunks, ids=ids)

print(f"Uploaded {len(chunks)} chunks to '{INDEX_NAME}'")