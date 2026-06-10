# s3_tool.py
import boto3

def create_s3_bucket(bucket_name, region):
    s3 = boto3.client("s3")
    try:
        session = boto3.Session(
            
            region_name=region
        )
        s3 = session.client("s3")
        s3.create_bucket(
            Bucket=bucket_name,
            CreateBucketConfiguration={"LocationConstraint": region}
        )
        return f"✅ S3 bucket '{bucket_name}' created successfully."
    except Exception as e:
        return f"❌ Error creating S3 bucket: {e}"
