import boto3

def publish_monthly_totals(totals: dict) -> None:
    s3 = boto3.client("s3")
    s3.put_object(Bucket="finance-reports", Key="monthly.json", Body=str(totals))
