import os
from google.cloud import storage
from google.oauth2 import service_account
import logging

logger = logging.getLogger(__name__)

class GCSBlobManager:
    """
    A manager class to handle read/write operations for Google Cloud Storage.

    Provides methods to upload and delete test cases as blobs in GCS.
    """
    def __init__(self, credentials_path=None):
        """
        Initializes the GCS Client.

        Args:
            credentials_path (str, optional): Path to the service account JSON file.
                                              If None, uses GOOGLE_APPLICATION_CREDENTIALS env var.
        """
        self.storage_client = None
        
        logger.info("Attempting to authenticate with Google Cloud Storage...")
        try:
            if credentials_path:
                self.storage_client = storage.Client.from_service_account_json(credentials_path)
            else:
                # excessive explicitly check for env var to provide better error message
                if not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
                     logger.warning("GOOGLE_APPLICATION_CREDENTIALS environment variable is not set.")
                self.storage_client = storage.Client()
                
            logger.info("Authentication successful. GCS Client created.")
        except Exception as e:
            logger.error(f"An unexpected error occurred during GCS initialization: {e}")
            raise

    def upload_test_case(self, bucket_name, db_problem_id, test_number, input_data, output_data):
        """
        Uploads a test case's input and output to Google Cloud Storage.

        Args:
            bucket_name (str): The name of the GCS bucket.
            db_problem_id (str|int): The database problem ID (not Polygon ID).
            test_number (int): The test case number (1-based).
            input_data (str): The input data as a string.
            output_data (str): The output data as a string.

        Returns:
            None
        """
        input_blob_name = f"test_cases/{db_problem_id}/{test_number:02d}"
        output_blob_name = f"test_cases/{db_problem_id}/{test_number:02d}.a"
        
        try:
            bucket = self.storage_client.bucket(bucket_name)
            
            # Upload input
            input_blob = bucket.blob(input_blob_name)
            input_blob.upload_from_string(input_data, content_type='text/plain')
            logger.info(f"Uploaded input for test #{test_number} to {input_blob_name}")
            
            # Upload output
            output_blob = bucket.blob(output_blob_name)
            output_blob.upload_from_string(output_data, content_type='text/plain')
            logger.info(f"Uploaded output for test #{test_number} to {output_blob_name}")
            
        except Exception as e:
            logger.error(f"Error uploading test case #{test_number}: {e}")
            raise

    def empty_blob(self, bucket_name, problem_id):
        """
        Deletes all blobs for a given problem_id from the GCS bucket.

        Args:
            bucket_name (str): The name of the GCS bucket.
            problem_id (str|int): The problem ID (database problem ID).

        Returns:
            None
        """
        prefix = f"test_cases/{problem_id}/"
        try:
            bucket = self.storage_client.bucket(bucket_name)
            blobs_to_delete = list(bucket.list_blobs(prefix=prefix))
            
            if not blobs_to_delete:
                logger.info(f"No blobs found to delete for problem {problem_id}")
                return

            for blob in blobs_to_delete:
                logger.info(f"Deleting blob: {blob.name}")
                blob.delete()
                
            logger.info(f"Deleted {len(blobs_to_delete)} blobs for problem {problem_id} in bucket {bucket_name}.")
        except Exception as e:
            logger.error(f"Error deleting blobs for problem {problem_id}: {e}")
            raise
