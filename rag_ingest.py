# rag_ingest.py

from langchain_community.document_loaders import WebBaseLoader
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores.pgvector import PGVector
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
import requests
from bs4 import BeautifulSoup

# Define AWS documentation URLs
urls = [
    "https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies.html",
    "https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_examples.html",
    "https://docs.aws.amazon.com/vpc/latest/userguide/what-is-amazon-vpc.html",
    "https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Subnets.html",
    "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/concepts.html",
    "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instances.html",  # <-- NEW
    "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/launching-instance.html"
]

docs = []

# Load all URLs except S3 using WebBaseLoader
for url in urls:
    try:
        print(f"🔍 Loading: {url}")
        loader = WebBaseLoader(url)
        loaded_docs = loader.load()
        docs.extend(loaded_docs)
        print(f"✅ Loaded: {url}")
    except Exception as e:
        print(f"❌ Failed to load {url}: {e}")

# Add S3 docs manually using requests + BeautifulSoup
s3_urls = [
    "https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html",
    "https://docs.aws.amazon.com/AmazonS3/latest/userguide/create-bucket-overview.html"
]

for url in s3_urls:
    try:
        print(f"🔄 Fetching S3 doc: {url}")
        res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")
        text = soup.get_text()
        docs.append(Document(page_content=text, metadata={"source": url}))
        print(f"✅ Added S3 doc: {url}")
    except Exception as e:
        print(f"❌ Failed to fetch S3 doc {url}: {e}")

# Load custom memory file from Google Drive
drive_url = "https://drive.google.com/uc?export=download&id=1Msek24o1My2z5yg3VK0qaFsG1bi4m9Z2"
try:
    print("🔄 Loading memory file from Google Drive...")
    response = requests.get(drive_url, headers={"User-Agent": "Mozilla/5.0"})
    response.raise_for_status()
    memory_text = response.text
    memory_doc = Document(page_content=memory_text, metadata={"source": "custom-memory"})
    docs.append(memory_doc)
    print("✅ Loaded custom memory file.")
except Exception as e:
    print(f"❌ Failed to load custom memory file: {e}")

# Split into chunks
splitter = RecursiveCharacterTextSplitter(
    chunk_size=700,
    chunk_overlap=100
)
chunks = splitter.split_documents(docs)

# Create embeddings
embedding = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

# Connect to pgvector (Supabase)
PGVECTOR_CONNECTION = "postgresql://postgres:Wipro123$@db.obvcyoagrgwypkykhyxs.supabase.co:5432/postgres"

vectorstore = PGVector(
    collection_name="aws_docs",
    connection_string=PGVECTOR_CONNECTION,
    embedding_function=embedding,
)

# Store chunks in DB
print(f"📦 Storing {len(chunks)} chunks in vector DB...")
vectorstore.add_documents(chunks)
print("✅ Embedding and storing complete.")
