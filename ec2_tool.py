# ec2_tool.py
import boto3

def launch_ec2_instance(region, ami_id, instance_type, key_name):
    try:
        # Correct: use a session with the provided region
        session = boto3.Session(region_name=region)
        ec2 = session.client('ec2')

        response = ec2.run_instances(
            ImageId=ami_id,
            InstanceType=instance_type,
            KeyName=key_name,
            MinCount=1,
            MaxCount=1
        )

        instance_id = response['Instances'][0]['InstanceId']
        return f"✅ EC2 instance launched successfully: {instance_id}"
    except Exception as e:
        return f"❌ Error launching EC2 instance: {e}"
