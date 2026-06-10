# llm_mcp.py
import json
import boto3

def call_llama_bedrock(prompt, region="us-west-2", access_key=None, secret_key=None):
    if access_key and secret_key:
        client = boto3.client(
            "bedrock-runtime",
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key
        )
    else:
        client = boto3.client("bedrock-runtime", region_name=region)

    response = client.invoke_model(
        modelId="meta.llama3-8b-instruct-v1:0",
        contentType="application/json",
        accept="application/json",
        body=json.dumps({
            "prompt": prompt,
            "max_gen_len": 512,
            "temperature": 0.5,
            "top_p": 0.9
        })
    )

    body = response["body"].read().decode("utf-8")
    try:
        result = json.loads(body)
        return result.get("generation", body)
    except:
        return body

def generate_vpc_plan(prompt, access_key, secret_key, region):
    structured_prompt = f"""
You are an AWS architecture expert. Based on the following user request, generate a valid JSON VPC creation plan.

The output must be a JSON like this:
{{
  "vpc_name": "string",
  "vpc_cidr": "CIDR",
  "region": "string",
  "subnets": [
    {{"type": "public|private", "name": "string", "cidr": "CIDR"}},
    ...
  ]
}}

User Request:
{prompt}
"""
    raw = call_llama_bedrock(structured_prompt, access_key=access_key, secret_key=secret_key, region=region)
    try:
        return json.loads(raw)
    except:
        return None
