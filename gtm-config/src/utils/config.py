import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """
    Configuration class for application settings
    """
    
    # MongoDB Configuration (for utilities)
    MONGODB_CONNECTION_STRING = os.getenv('MONGODB_CONNECTION_STRING')
    MONGODB_DATABASE_NAME = 'settings'
    MONGODB_COLLECTION_NAME = 'product-tour'
    
    # Connection timeout settings
    MONGODB_SERVER_SELECTION_TIMEOUT_MS = 5000
    MONGODB_CONNECT_TIMEOUT_MS = 10000
    MONGODB_SOCKET_TIMEOUT_MS = 10000
    
    # Crawler Configuration
    CRAWLER_DEFAULT_MAX_CONCURRENT = 5
    CRAWLER_SCREENSHOT_DIR = "screenshots"
    CRAWLER_RESULTS_DIR = "crawl_results"
    
    @classmethod
    def validate_mongo_config(cls):
        """
        Validate that MongoDB configuration is present
        
        Returns:
            bool: True if configuration is valid, False otherwise
        """
        if not cls.MONGODB_CONNECTION_STRING:
            print("ERROR: MONGODB_CONNECTION_STRING environment variable is not set")
            print("Please set it in your .env file or environment variables")
            return False
        return True
    
    @classmethod
    def get_mongo_connection_string(cls):
        """
        Get the MongoDB connection string
        
        Returns:
            str: MongoDB connection string
        """
        return cls.MONGODB_CONNECTION_STRING 