# vpc_tool.py
import subprocess
import os
import json
import boto3

aws_path = r"C:\Program Files\Amazon\AWSCLIV2\aws.exe"  # Update path for your OS

def create_vpc_and_subnets(vpc_name, vpc_cidr, region, subnets):
    env = os.environ.copy()
    ec2 = boto3.client('ec2', region_name = 'none')
    env["PATH"] += os.pathsep + os.path.dirname(aws_path)
    env["AWS_DEFAULT_REGION"] = region

    responses = []

    vpc_cmd = f'"{aws_path}" ec2 create-vpc --cidr-block {vpc_cidr} --region {region} --output json'
    vpc_result = subprocess.run(vpc_cmd, shell=True, capture_output=True, text=True, env=env)
    if vpc_result.returncode != 0:
        return f" Error creating VPC:\n{vpc_result.stderr.strip()}"

    vpc_data = json.loads(vpc_result.stdout.strip())
    vpc_id = vpc_data["Vpc"]["VpcId"]

    tag_cmd = f'"{aws_path}" ec2 create-tags --resources {vpc_id} --tags Key=Name,Value={vpc_name} --region {region}'
    subprocess.run(tag_cmd, shell=True, env=env)
    responses.append(f" VPC '{vpc_name}' created with ID: {vpc_id}")

    for subnet in subnets:
        subnet_cmd = f'"{aws_path}" ec2 create-subnet --vpc-id {vpc_id} --cidr-block {subnet["cidr"]} --region {region} --output json'
        subnet_result = subprocess.run(subnet_cmd, shell=True, capture_output=True, text=True, env=env)
        if subnet_result.returncode != 0:
            responses.append(f" Error creating {subnet['type']} subnet '{subnet['name']}':\n{subnet_result.stderr.strip()}")
            continue

        subnet_data = json.loads(subnet_result.stdout.strip())
        subnet_id = subnet_data["Subnet"]["SubnetId"]
        tag_cmd = f'"{aws_path}" ec2 create-tags --resources {subnet_id} --tags Key=Name,Value={subnet["name"]} --region {region}'
        subprocess.run(tag_cmd, shell=True, env=env)
        responses.append(f" {subnet['type'].capitalize()} Subnet '{subnet['name']}' created with ID: {subnet_id}")

    return "\n".join(responses)