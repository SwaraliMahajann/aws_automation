# rag.py
from langchain_community.vectorstores.pgvector import PGVector
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_huggingface import HuggingFaceEmbeddings

PGVECTOR_CONN = "postgresql://postgres:Wipro123$@db.obvcyoagrgwypkykhyxs.supabase.co:5432/postgres"

def get_vectorstore():
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    return PGVector(
        collection_name="aws_docs",
        connection_string=PGVECTOR_CONN,
        embedding_function=embeddings,
    )
