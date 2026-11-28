import os
from dotenv import load_dotenv
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore

load_dotenv(override=True)

# Connect to our existing vector index
store = PineconeVectorStore(
    index_name=os.getenv("PINECONE_INDEX"),
    embedding=OpenAIEmbeddings(
        model=os.getenv("EMBEDDING_MODEL")
    )
)

# Retrieve the two most relevant chunks
results = store.similarity_search(
    "fresh perishables temperature", k=2
)

# Display retrieved text and metadata
for doc in results:
    print(doc.metadata)
    print(doc.page_content)