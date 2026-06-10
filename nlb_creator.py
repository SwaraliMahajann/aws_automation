import boto3

def create_network_load_balancer(name, subnets, scheme, region): 
    """
    Creates a Network Load Balancer (NLB) in AWS.

    Args:
        name (str): Name of the NLB.
        subnets (list): List of subnet IDs.
        scheme (str): Scheme of the NLB ('internet-facing' or 'internal').
        region (str): AWS Region.

    Returns:
        str: Success or error message.
    """
    try:
        # Correct session initialization with region
        session = boto3.Session(region_name=region)
        elbv2 = session.client('elbv2')

        # Create the NLB
        response = elbv2.create_load_balancer(
            Name=name,
            Subnets=subnets,
            Scheme=scheme,
            Type='network'
        )

        lb_arn = response['LoadBalancers'][0]['LoadBalancerArn']
        dns_name = response['LoadBalancers'][0]['DNSName']

        return f"✅ Network Load Balancer '{name}' created successfully.\n- ARN: {lb_arn}\n- DNS Name: {dns_name}"

    except Exception as e:
        return f"❌ Error creating Network Load Balancer: {e}"
