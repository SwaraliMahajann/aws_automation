# iam_tool.py

import boto3
import json
import re
from rag import get_vectorstore
from llm_mcp import call_llama_bedrock


def extract_first_json_object(text):
    """
    Extracts the first valid JSON object from a given string using bracket matching.
    """
    stack = []
    start_idx = None

    for i, char in enumerate(text):
        if char == '{':
            if not stack:
                start_idx = i
            stack.append('{')
        elif char == '}':
            if stack:
                stack.pop()
                if not stack and start_idx is not None:
                    return text[start_idx:i+1]
    return None


def generate_iam_policy(permissions, region):
    """
    Uses LLaMA to generate an IAM policy from a plain-text permission description.
    Ensures only a valid JSON is parsed and returned.
    """
    prompt = f"""
You are an AWS IAM expert.
Generate a valid IAM policy JSON based on this request: "{permissions}"
Respond ONLY with valid JSON. No explanations or text outside the JSON block.
Do NOT include any markdown formatting or labels like ```json.
"""

    response = call_llama_bedrock(prompt, region=region)

    try:
        # Remove markdown formatting or any accidental backticks
        response_clean = re.sub(r"```(?:json)?", "", response).strip()

        # Use stack-based approach to extract first JSON object
        json_str = extract_first_json_object(response_clean)

        if not json_str:
            raise ValueError("No valid JSON object found in LLM response.")

        policy = json.loads(json_str)
        return policy

    except Exception as e:
        raise ValueError(f"❌ Error parsing IAM policy JSON: {e}\n\n🔎 Raw response:\n{response}")


def apply_policy(policy_json, policy_name, region):
    """
    Applies the generated IAM policy to AWS using the given policy name.
    Returns success or error message.
    """
    try:
        session = boto3.Session(region_name=region)
        iam = session.client("iam")

        response = iam.create_policy(
            PolicyName=policy_name,
            PolicyDocument=json.dumps(policy_json)
        )

        return f"✅ Policy created! ARN: {response['Policy']['Arn']}"
    except Exception as e:
        return f"❌ Error creating IAM policy: {e}"
