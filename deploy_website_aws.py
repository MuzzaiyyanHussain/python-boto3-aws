import boto3
import time
import requests
import os

REGION = "ap-south-1"           
AMI_ID = "ami-0dee22c13ea7a9a67"  
INSTANCE_TYPE = "t2.micro"
KEY_NAME = "myweb-key"
SEC_GROUP_NAME = "web-sec-group"
ELB_NAME = "tooplate-elb"
TOOPLATE_URL = "https://www.tooplate.com/zip-templates/2131_wedding_lite.zip"

ec2 = boto3.client('ec2', region_name=REGION)
elb = boto3.client('elbv2', region_name=REGION)

def create_key_pair():
    try:
        response = ec2.create_key_pair(KeyName=KEY_NAME)
        with open(f"{KEY_NAME}.pem", "w") as file:
            file.write(response['KeyMaterial'])
        os.chmod(f"{KEY_NAME}.pem", 0o400)
        print(f"✅ Key pair '{KEY_NAME}' created and saved as {KEY_NAME}.pem")
    except ec2.exceptions.ClientError as e:
        if "InvalidKeyPair.Duplicate" in str(e):
            print(f"ℹ️ Key pair '{KEY_NAME}' already exists.")
        else:
            raise

def create_security_group():
    try:
        vpc_id = ec2.describe_vpcs()['Vpcs'][0]['VpcId']
        response = ec2.create_security_group(
            GroupName=SEC_GROUP_NAME,
            Description="Allow HTTP and SSH",
            VpcId=vpc_id
        )
        sg_id = response['GroupId']
        ec2.authorize_security_group_ingress(
            GroupId=sg_id,
            IpPermissions=[
                {'IpProtocol': 'tcp', 'FromPort': 22, 'ToPort': 22,
                 'IpRanges': [{'CidrIp': '0.0.0.0/0'}]},
                {'IpProtocol': 'tcp', 'FromPort': 80, 'ToPort': 80,
                 'IpRanges': [{'CidrIp': '0.0.0.0/0'}]}
            ]
        )
        print(f"✅ Security group '{SEC_GROUP_NAME}' created with ID {sg_id}")
        return sg_id
    except ec2.exceptions.ClientError as e:
        if "InvalidGroup.Duplicate" in str(e):
            sgs = ec2.describe_security_groups(GroupNames=[SEC_GROUP_NAME])
            sg_id = sgs['SecurityGroups'][0]['GroupId']
            print(f"ℹ️ Security group '{SEC_GROUP_NAME}' already exists.")
            return sg_id
        else:
            raise

def launch_instance(sg_id):
    user_data = """#!/bin/bash
    yum update -y
    yum install -y httpd wget unzip
    cd /var/www/html
    wget {url} -O site.zip
    unzip site.zip
    mv 2131_wedding_lite/* .
    systemctl start httpd
    systemctl enable httpd
    """.format(url=TOOPLATE_URL)

    response = ec2.run_instances(
        ImageId=AMI_ID,
        InstanceType=INSTANCE_TYPE,
        KeyName=KEY_NAME,
        SecurityGroupIds=[sg_id],
        MinCount=1,
        MaxCount=1,
        UserData=user_data
    )

    instance_id = response['Instances'][0]['InstanceId']
    print(f"🚀 Launched EC2 instance: {instance_id}")

    print("⏳ Waiting for instance to be running...")
    ec2.get_waiter('instance_running').wait(InstanceIds=[instance_id])

    instance_desc = ec2.describe_instances(InstanceIds=[instance_id])
    public_ip = instance_desc['Reservations'][0]['Instances'][0]['PublicIpAddress']
    print(f"✅ Instance is running at: http://{public_ip}")
    return instance_id, public_ip

def create_elb(sg_id):
    subnets = [sub['SubnetId'] for sub in ec2.describe_subnets()['Subnets'][:2]]
    lb = elb.create_load_balancer(
        Name=ELB_NAME,
        Subnets=subnets,
        SecurityGroups=[sg_id],
        Scheme='internet-facing',
        Type='application',
        IpAddressType='ipv4'
    )
    lb_arn = lb['LoadBalancers'][0]['LoadBalancerArn']
    print(f"✅ ELB '{ELB_NAME}' created with ARN: {lb_arn}")
    return lb_arn

if __name__ == "__main__":
    print("🚀 Starting AWS Web Deployment...")

    create_key_pair()
    sg_id = create_security_group()
    instance_id, public_ip = launch_instance(sg_id)
    lb_arn = create_elb(sg_id)

    print("\n🎉 Deployment complete!")
    print(f"Visit your site at: http://{public_ip}")
