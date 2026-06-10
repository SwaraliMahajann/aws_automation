from rag import get_vectorstore
from nlb_creator import create_network_load_balancer
from llm_mcp import call_llama_bedrock

def get_qa_response(question, access_key=None, secret_key=None, region=None, return_sources=False):
    # Check if the question is about creating an NLB
    if "create network load balancer" in question.lower():
        try:
            # Extract parameters from the question (you can improve this logic)
            name = "harshmane-internal-nlb"  # Default name, replace with parsing logic
            subnets = ["subnet-07a7b7d2283ac3989", "subnet-0565f9b71fa1e7c40"]  # Replace with parsing logic
            scheme = "internal"  # Default scheme, replace with parsing logic

            # Call the NLB creation function
            return create_network_load_balancer(
                name=name,
                subnets=subnets,
                scheme=scheme,
                access_key=access_key,
                secret_key=secret_key,
                region=region or "us-west-2"
            )
        except Exception as e:
            return f"❌ Missing or invalid parameters: {e}"

    # If not an NLB request, proceed with the existing QA logic
    vectorstore = get_vectorstore()

    try:
        docs = vectorstore.similarity_search(question, k=5)
    except Exception as e:
        return f"❌ Error retrieving from pgvector: {e}"

    if not docs:
        return "🤖 I couldn’t find anything relevant in the knowledge base. Try rephrasing or check the AWS docs."

    context = "\n\n".join([doc.page_content for doc in docs])
    prompt = f"""You are an AWS expert.
Use the context below to answer the user’s question. Be concise and accurate.
If the answer is not in the context, say "I'm not sure, please check the AWS docs."

Context:
{context}

Question:
{question}

Answer:"""

    response = call_llama_bedrock(
        prompt,
        access_key=access_key,
        secret_key=secret_key,
        region=region or "us-west-2"  # fallback if not given
    )

    if return_sources:
        return {
            "answer": response,
            "sources": [doc.metadata.get("source", "custom memory") for doc in docs]
        }

    return response