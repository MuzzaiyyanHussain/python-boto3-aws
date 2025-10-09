import boto3

s3 = boto3.client('s3', region_name='us-east-1')

bucket_name = 'botopython31212131313'

try:
    s3.create_bucket(Bucket=bucket_name)
    print(f"Bucket '{bucket_name}' created in us-east-1 successfully.")
except Exception as e:
    print(f"Error creating bucket: {e}")
