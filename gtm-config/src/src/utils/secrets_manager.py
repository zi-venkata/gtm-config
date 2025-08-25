import json
import boto3
import os
import logging
from botocore.exceptions import ClientError, NoCredentialsError
from typing import Dict, Optional

logger = logging.getLogger(__name__)

class SecretsManager:
    def __init__(self, region_name: str = None):
        """
        Initialize Secrets Manager client

        Args:
            region_name: AWS region (defaults to environment variable or boto3 default)
        """
        self.region_name = region_name or os.getenv('AWS_DEFAULT_REGION', 'us-east-1')
        try:
            self.client = boto3.client('secretsmanager', region_name=self.region_name)
        except NoCredentialsError:
            logger.error("AWS credentials not found. Ensure IAM role or credentials are configured.")
            raise

    def get_secret(self, secret_name: str) -> Optional[Dict]:
        """
        Retrieve secret from AWS Secrets Manager

        Args:
            secret_name: The name or ARN of the secret

        Returns:
            Dictionary containing the secret data, or None if error
        """
        try:
            response = self.client.get_secret_value(SecretId=secret_name)
            secret_string = response['SecretString']
            return json.loads(secret_string)

        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'DecryptionFailureException':
                logger.error(f"Secrets Manager can't decrypt the protected secret text using the provided KMS key: {e}")
            elif error_code == 'InternalServiceErrorException':
                logger.error(f"An error occurred on the server side: {e}")
            elif error_code == 'InvalidParameterException':
                logger.error(f"Invalid parameter provided: {e}")
            elif error_code == 'InvalidRequestException':
                logger.error(f"Invalid request: {e}")
            elif error_code == 'ResourceNotFoundException':
                logger.error(f"The requested secret {secret_name} was not found: {e}")
            else:
                logger.error(f"Unknown error retrieving secret: {e}")
            return None

        except json.JSONDecodeError as e:
            logger.error(f"Error parsing secret JSON: {e}")
            return None

    def get_database_credentials(self, secret_name: str) -> Optional[Dict]:
        """
        Get database credentials from Secrets Manager
        Expected secret format:
        {
            "username": "postgres",
            "password": "your_password",
            "host": "your-rds-endpoint.region.rds.amazonaws.com",
            "port": 5432,
            "dbname": "your_app_db"
        }
        """
        return self.get_secret(secret_name)