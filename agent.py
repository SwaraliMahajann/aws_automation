from nlb_creator import create_network_load_balancer
from vpc_tool import create_vpc_and_subnets
from iam_tool import generate_iam_policy, apply_policy
from llm_mcp import generate_vpc_plan
from rag_qa import get_qa_response
from s3_tool import create_s3_bucket  # <-- S3 tool import added
from ec2_tool import launch_ec2_instance
from llm_mcp import call_llama_bedrock  # <-- EC2 import
import re
import json
import boto3

import re

def generate_llm_prompt_with_fields(resource, missing_fields):
    fields = ", ".join(missing_fields)
    prompt = (
        f"You are an AWS assistant helping a user create a {resource} resource. "
        f"The following required fields are still missing: {fields}. "
        f"Please craft a short, friendly, single-sentence message that starts with 'Please provide' "
        f"and lists only those fields. Do not explain anything, do not include additional notes, "
        f"and do not use code formatting (like markdown, backticks, or bold symbols). "
        f"Respond with only the sentence — no extra lines or commentary."
    )

    # 🔥 Call LLaMA to generate the message
    llm_response = call_llama_bedrock(prompt, region=session_data.get("region", "us-west-2"))

    # ✅ Extract the sentence starting with "Please provide"
    match = re.search(r"(Please provide[^.]*\.)", llm_response, re.IGNORECASE)
    if match:
        return match.group(1).strip()

    # 🔁 Fallback if LLaMA doesn't follow instructions
    return f"Please provide the following fields: {fields}."

session_data = {
    "intent": None,
    "intent_type": None,
    "inputs": {
        "access_key": None,
        "secret_key": None,
        "region": None,
        "vpc_name": None,
        "vpc_cidr": None,
        "subnets": [],
        "policy_name": None,
        "permissions": None,
        "bucket_name": None,  # <-- S3 bucket name added to inputs
        "ami_id": None,  # <-- EC2
        "instance_type": None,  # <-- EC2
        "key_name": None,  # <-- EC2
    },
    "conversation_log": []
}

def detect_intent(msg):
    msg_lower = msg.lower()
    creation_keywords = ["create", "generate", "add", "build", "setup", "provision"]
    is_creation = any(word in msg_lower for word in creation_keywords)

    if "vpc" in msg_lower:
        return ("vpc", "create" if is_creation else "question")
    elif "iam" in msg_lower or "policy" in msg_lower:
        return ("iam", "create" if is_creation else "question")
    elif "network load balancer" in msg_lower or "nlb" in msg_lower:
        return ("nlb", "create" if is_creation else "question")
    elif "s3" in msg_lower or "bucket" in msg_lower:  # <-- S3 intent detection added
        return ("s3", "create" if is_creation else "question")

    elif "ec2" in msg_lower or "instance" in msg_lower:
        return ("ec2", "create" if is_creation else "question")
    return (None, "question")

def validate_policy_json(policy_json):
    try:
        json.loads(policy_json)
        return True
    except json.JSONDecodeError as e:
        return f"❌ Error parsing IAM policy JSON: {str(e)}"

def parse_user_input(msg):
    s = session_data["inputs"]

    # Detect intent ONLY if it's not already set to a "create" intent
    if session_data["intent_type"] != "create":
        domain, intent_type = detect_intent(msg)
        session_data["intent"] = domain
        session_data["intent_type"] = intent_type


    intent = session_data["intent"]
    intent_type = session_data["intent_type"]
    session_data["conversation_log"].append(f"User: {msg}")

    # if not s["access_key"]:
    #     match = re.search(r"AKIA[0-9A-Z]{16}", msg)
    #     if match:
    #         s["access_key"] = match.group(0)

    # if not s["secret_key"]:
    #     match = re.search(r"[A-Za-z0-9/+=]{40}", msg)
    #     if match:
    #         s["secret_key"] = match.group(0)

    if not s["region"]:
        match = re.search(r"(us|ap|eu|me)-(north|south|east|west)-\d", msg)
        if match:
            s["region"] = match.group(0)

    # IAM input parsing
    if intent == "iam" and intent_type == "create":
        if not s["policy_name"]:
            name_patterns = [
                r"policy\s+named\s+([a-zA-Z0-9\-_]+)",
                r"name\s+it\s+([a-zA-Z0-9\-_]+)",
                r"policy\s+name\s+is\s+([a-zA-Z0-9\-_]+)",
                r"create\s+policy\s+([a-zA-Z0-9\-_]+)",
                r"named\s+([a-zA-Z0-9\-_]+)",
            ]
            for pattern in name_patterns:
                match = re.search(pattern, msg, re.IGNORECASE)
                if match:
                    s["policy_name"] = match.group(1)
                    break

        if not s["permissions"]:
            perm_patterns = [
                r"permissions\s+to\s+(.*)",
                r"grant\s+(.*?)\s+permissions",
                r"policy\s+that\s+allows\s+(.*)",
                r"allow\s+(.*?)\s+access",
            ]
            for pattern in perm_patterns:
                match = re.search(pattern, msg, re.IGNORECASE)
                if match:
                    s["permissions"] = match.group(1).strip()
                    break

    # NLB input parsing
    elif intent == "nlb" and intent_type == "create":
        if not s["subnets"]:
            match = re.findall(r"subnet-[a-z0-9]+", msg, re.IGNORECASE)
            if match:
                s["subnets"] = match

        if not s["vpc_name"]:
            match = re.search(r"named\s+([a-zA-Z0-9\-]+)", msg, re.IGNORECASE)
            if match:
                s["vpc_name"] = match.group(1)

    # VPC input parsing
    elif intent == "vpc" and intent_type == "create":
        if not s["vpc_name"]:
            for pattern in [
                r"vpc\s+named\s+([a-zA-Z0-9\-]+)",
                r"vpc\s+called\s+([a-zA-Z0-9\-]+)",
                r"vpc\s+name\s+is\s+([a-zA-Z0-9\-]+)",
                r"create\s+vpc\s+([a-zA-Z0-9\-]+)",
                r"vpc\s+is\s+([a-zA-Z0-9\-]+)",
                r"name\s+it\s+([a-zA-Z0-9\-]+)",
                r"name\s+the\s+vpc\s+([a-zA-Z0-9\-]+)"
            ]:
                match = re.search(pattern, msg, re.IGNORECASE)
                if match:
                    s["vpc_name"] = match.group(1)
                    break

        if not s["vpc_cidr"]:
            match = re.search(r"\d+\.\d+\.\d+\.\d+/\d+", msg)
            if match:
                s["vpc_cidr"] = match.group(0)

        patterns = [
            r"(public|private)\s+subnet(?:\s+named|\s+called)?\s+([a-zA-Z0-9\-]+)\s+(?:with\s+)?cidr\s+([0-9\./]+)",
            r"subnet\s+([a-zA-Z0-9\-]+)\s+([0-9\./]+)\s+(public|private)",
            r"add\s+(public|private)\s+subnet\s+([a-zA-Z0-9\-]+)\s+([0-9\./]+)",
            r"create\s+(public|private)\s+subnet\s+([a-zA-Z0-9\-]+)\s+cidr\s+([0-9\./]+)",
            r"(public|private)\s+subnet\s+name\s+([a-zA-Z0-9\-]+)\s+with\s+cidr\s+([0-9\./]+)"
        ]

        for pattern in patterns:
            matches = re.findall(pattern, msg, re.IGNORECASE)
            for m in matches:
                if len(m) == 3:
                    s_type, name, cidr = m
                else:
                    continue
                subnet = {"type": s_type.lower(), "name": name, "cidr": cidr}
                if not any(sn["name"] == subnet["name"] for sn in s["subnets"]):
                    s["subnets"].append(subnet)

        if any(not s[k] or (k == "subnets" and len(s["subnets"]) == 0) for k in ["vpc_name", "vpc_cidr", "subnets"]):
            if s["access_key"] and s["secret_key"] and s["region"]:
                plan = generate_vpc_plan(msg, s["access_key"], s["secret_key"], s["region"])
                if plan:
                    s["vpc_name"] = s["vpc_name"] or plan.get("vpc_name")
                    s["vpc_cidr"] = s["vpc_cidr"] or plan.get("vpc_cidr")
                    if not s["subnets"] and plan.get("subnets"):
                        s["subnets"] = plan["subnets"]

    # S3 input parsing (improved)
        if intent == "ec2" and intent_type == "create":
            required = ["region", "ami_id", "instance_type", "key_name"]
            missing = [key for key in required if not s.get(key)]
            if missing:
                return f"⏳ Missing: {", ".join(missing)}"
            result = launch_ec2_instance(
                
                region=s["region"],
                ami_id=s["ami_id"],
                instance_type=s["instance_type"],
                key_name=s["key_name"]
            )
            session_data["conversation_log"].append(f"Assistant: {result}")
            return result
    elif intent == "s3" and intent_type == "create":
        if not s.get("bucket_name"):
            patterns = [
                r"bucket name is ([a-z0-9\-\.]{3,63})",
                r"bucket name[:\s]+([a-z0-9\-\.]{3,63})",
                r"create bucket ([a-z0-9\-\.]{3,63})",
                r"named ([a-z0-9\-\.]{3,63})",
                r"name it ([a-z0-9\-\.]{3,63})",
                r"call it ([a-z0-9\-\.]{3,63})"
            ]
            msg_lower = msg.lower()
            for pattern in patterns:
                match = re.search(pattern, msg_lower)
                if match:
                    s["bucket_name"] = match.group(1)
                    break

    # EC2 input parsing
    elif intent == "ec2" and intent_type == "create":
        if not s["ami_id"]:
            match = re.search(r"ami-[a-z0-9]+", msg, re.IGNORECASE)
            if match:
                s["ami_id"] = match.group(0)

        if not s["instance_type"]:
            match = re.search(r"(t2\.micro|t2\.small|t3\.medium|m5\.large)", msg)
            if match:
                s["instance_type"] = match.group(0)

        if not s["key_name"]:
            match = re.search(r"key\s+name\s+is\s+([a-zA-Z0-9\-]+)", msg)
            if match:
                s["key_name"] = match.group(1)
def respond(msg):
    try:
        parse_user_input(msg)
        s = session_data["inputs"]
        intent = session_data["intent"]
        intent_type = session_data["intent_type"]

        # if not s["access_key"] or not s["secret_key"] or not s["region"]:
        #     return "🔐 Please provide your AWS Access Key, Secret Key, and Region to continue."

        if not s["region"]:
            return "🌍 Please provide your AWS Region to continue."

        if intent_type == "question":
            rag_answer = get_qa_response(
                msg,
                access_key=s.get("access_key"),
                secret_key=s.get("secret_key"),
                region=s.get("region")
            )
            session_data["conversation_log"].append(f"Assistant: {rag_answer}")
            return rag_answer or "🤖 I couldn’t find anything relevant. Try rephrasing your question."

        if intent == "iam" and intent_type == "create":
            required = ["region", "policy_name", "permissions"]
            missing = [key for key in required if not s.get(key)]
            if missing:
                return generate_llm_prompt_with_fields("IAM policy", missing)

            try:
                policy = generate_iam_policy(
                    s["permissions"],
                    s["region"]
                )
                if isinstance(policy, str):
                    validation_result = validate_policy_json(policy)
                    if validation_result is not True:
                        return validation_result
                    policy = json.loads(policy)

                result = apply_policy(
                    policy_json=policy,
                    policy_name=s["policy_name"],
                    region=s["region"]
                )
                session_data["conversation_log"].append(f"Assistant: {result}")
                return result
            except Exception as e:
                return f"❌ Failed to generate or apply IAM policy: {str(e)}"

        if intent == "nlb" and intent_type == "create":
            required = ["region", "subnets"]
            missing = [key for key in required if not s.get(key)]
            if missing:
                return generate_llm_prompt_with_fields("Network Load Balancer", missing)

            nlb_name = s.get("vpc_name", "default-nlb")
            result = create_network_load_balancer(
                name=nlb_name,
                subnets=s.get("subnets"),
                scheme="internal",
               
                region=s["region"]
            )
            session_data["conversation_log"].append(f"Assistant: {result}")
            return result

        if intent == "ec2" and intent_type == "create":
            required = ["region", "ami_id", "instance_type", "key_name"]
            missing = [key for key in required if not s.get(key)]
            if missing:
                return generate_llm_prompt_with_fields("EC2 instance", missing)
            result = launch_ec2_instance(
               
                region=s["region"],
                ami_id=s["ami_id"],
                instance_type=s["instance_type"],
                key_name=s["key_name"]
            )
            session_data["conversation_log"].append(f"Assistant: {result}")
            return result
        if intent == "s3" and intent_type == "create":
            required = ["region", "bucket_name"]
            missing = [key for key in required if not s.get(key)]
            if missing:
                return generate_llm_prompt_with_fields("S3 bucket", missing)
            result = create_s3_bucket(
                bucket_name=s["bucket_name"],
                region=s["region"],
              
            )
            session_data["conversation_log"].append(f"Assistant: {result}")
            return result

        if intent == "vpc" and intent_type == "create":
            required = ["region", "vpc_name", "vpc_cidr", "subnets"]
            missing = [key for key in required if not s.get(key) or (key == "subnets" and len(s["subnets"]) == 0)]
            if missing:
                return generate_llm_prompt_with_fields("VPC", missing)
            return f"✅ All info collected for {intent.upper()}. Click approve to run."

        return "🤖 Unsupported operation or missing data."

    except Exception as e:
        return f"❌ Error: {str(e)}"

def execute_final_plan():
    s = session_data["inputs"]
    if session_data["intent"] == "vpc":
        result = create_vpc_and_subnets(
            vpc_name=s["vpc_name"],
            vpc_cidr=s["vpc_cidr"],
            region=s["region"],
            subnets=s["subnets"],
            
        )
    elif session_data["intent"] == "iam":
        try:
            policy = generate_iam_policy(
                s["permissions"],
                s["access_key"],
                s["secret_key"],
                s["region"]
            )
            if isinstance(policy, str):
                policy = json.loads(policy)
            result = apply_policy(
                policy_json=policy,
                policy_name=s["policy_name"],
                access_key=s["access_key"],
                secret_key=s["secret_key"],
                region=s["region"]
            )
        except Exception as e:
            result = f"❌ Failed to generate or apply IAM policy: {str(e)}"
    elif session_data["intent"] == "ec2":
        result = launch_ec2_instance(
            access_key=s["access_key"],
            secret_key=s["secret_key"],
            region=s["region"],
            ami_id=s["ami_id"],
            instance_type=s["instance_type"],
            key_name=s["key_name"]
        )
    elif session_data["intent"] == "s3":
        result = create_s3_bucket(
            bucket_name=s["bucket_name"],
            region=s["region"],
            access_key=s["access_key"],
            secret_key=s["secret_key"]
        )
    else:
        result = "🤖 No valid operation to execute."
    session_data["conversation_log"].append(f"Assistant: {result}")
    return result

def get_user_inputs_summary():
    s = session_data["inputs"]
    intent = session_data["intent"]
    lines = []

    if intent == "vpc":
        lines.append(f"VPC Name: {s['vpc_name']}")
        lines.append(f"CIDR Block: {s['vpc_cidr']}")
        lines.append(f"Region: {s['region']}")
        lines.append("Subnets:")
        for subnet in s["subnets"]:
            lines.append(f"- {subnet['type'].capitalize()} subnet {subnet['name']} — {subnet['cidr']}")
    elif intent == "iam":
        lines.append(f"Policy Name: {s['policy_name']}")
        lines.append(f"Permissions Description: {s['permissions']}")
        lines.append(f"Region: {s['region']}")
        lines.append(f"Access Key: {s['access_key'][:4]}")
        lines.append(f"Secret Key: {s['secret_key'][:4]}")
    elif intent == "ec2":
        lines.append(f"AMI ID: {s['ami_id']}")
        lines.append(f"Instance Type: {s['instance_type']}")
        lines.append(f"Key Name: {s['key_name']}")
        lines.append(f"Region: {s['region']}")
        lines.append(f"Access Key: {s['access_key'][:4]}")
        lines.append(f"Secret Key: {s['secret_key'][:4]}")
    elif intent == "s3":
        lines.append(f"Bucket Name: {s['bucket_name']}")
        lines.append(f"Region: {s['region']}")
        lines.append(f"Access Key: {s['access_key'][:4]}")
        lines.append(f"Secret Key: {s['secret_key'][:4]}")

    return "\n".join(lines)

def get_conversation_log():
    return "\n".join(session_data["conversation_log"])