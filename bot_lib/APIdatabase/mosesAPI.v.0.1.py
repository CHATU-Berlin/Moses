# -*- coding: utf-8 -*-
"""
This class takes the `nested_dict` dict from  `mosesAPIJSONSchemas` as a base structure of the API endpoints and data to be collected, and 
crawl the data for each API that has been defined as the key of the `nested_dict`. This class also has the recursive ability
to crawl nested structures defined in the `mosesAPIJSONSchemas`.

The resulting data are stored in a large JSON file, one for each API endpoint. 
"""

import requests
import json
import os
from apiTokens import APITokens
import pprint
from mosesAPIJSONSchemas import MosesAPIJSONSchemas
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime


import logging

# Clear the log file at the beginning of every run
with open("data/MTS/APIdatabase/api_requests.log", "w"):
    pass

logging.basicConfig(
    filename="data/MTS/APIdatabase/api_requests.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

# get API tokens
tokens = APITokens()

# get API data JSON schema structure
schemas = MosesAPIJSONSchemas()

# Define the folder path relative to the current script's location
directory = os.path.join(os.getcwd(), "data/MTS/APIdatabase/data")

print(directory)



# Check if the folder exists, if not, create it
if not os.path.exists(directory):
    os.makedirs(directory)


class BolognaModulVersionAPI:
    def __init__(self):
        """
        Initialize the BolognaModulVersionAPI object.

        :param api_token: The API token for authentication.
        :type api_token: str
        :param api_url: The URL of the BolognaModul API.
        :type api_url: str
        """
        # get the `nested_dicts` from `mosesAPIJSONSchemas`
        self.nested_dicts = schemas.get_schemas()

        self.page_size = 50
        self.request_count = 0  # Initialize a request counter

        # each key of the `nested_dicts` is an API endpoint
        for key in self.nested_dicts:
            logging.info("Start getting data for :" + key)
            print("Start getting data for :" + key)
            print("====================")

            self.nested_dict = self.nested_dicts[key]

            endpoint_root = key
            filename = "module_" + endpoint_root + "_output.json"
            output_file_path = os.path.join(directory, filename)

            if not os.path.exists(output_file_path):

                # Set the root API endpoint
                ENDPOINT_ROOT = key

                
                # set API endpoints, demo or live
                self.api_root = tokens.API_ROOT_MOSES_LIVE
                self.api_token = tokens.API_TOKEN_MOSES_LIVE
                self.api_url = self.api_root + ENDPOINT_ROOT

                self.headers = {
                    "Authorization": f"Bearer {self.api_token}",
                    "accept": "application/json",
                }
                '''

                # set API endpoints, demo or live
                self.api_root = tokens.API_ROOT_MOSES_DEMO
                self.api_token = tokens.API_TOKEN_MOSES_DEMO
                self.api_url = self.api_root + ENDPOINT_ROOT

                self.headers = {
                    "Authorization": f"Bearer {self.api_token}",
                    "accept": "application/json",
                }
                '''

                # Get the total number of pages
                self.total_page_number = self._get_total_page_numbers()
                logging.info("Total pages :" + str(self.total_page_number))

                # get the nested structure defination for a particular API endpoint (key)
                self.nested_dict = self.nested_dict[ENDPOINT_ROOT]

                # collect the whole data from the API server based on the nested structure
                self.data = self.collect_data(self.nested_dict)

                # save the data in a file
                self.save_data(self.data, ENDPOINT_ROOT)
                time.sleep(10)

    def is_server_update_time(self):
        # Get the current time
        current_time = datetime.now().time()

        # Define the time range
        start_time = datetime.strptime("00:00:00", "%H:%M:%S").time()
        end_time = datetime.strptime("00:10:00", "%H:%M:%S").time()

        # Check if the current time falls within the range
        if start_time <= current_time <= end_time:
            return True
        else:
            return False

    def retry_request(self, func, *args, max_retries=3, delay=10, **kwargs):
        """
        Retry logic for API requests.

        :param func: The function to execute.
        :type func: function
        :param args: Positional arguments for func.
        :type args: tuple
        :param max_retries: The maximum number of retries. Defaults to 1.
        :type max_retries: int, optional
        :param delay: The delay between retries in seconds. Defaults to 10.
        :type delay: int, optional
        :param kwargs: Keyword arguments for func.
        :type kwargs: dict
        :return: The result from the func execution.
        :rtype: dict or None
        """
        retries = 0
        while self.is_server_update_time():
            logging.info("Server is updating. Waiting...")
            time.sleep(
                delay * 10 * 5
            )  # Sleep for 'delay' seconds before checking again

        while retries <= max_retries:
            self.request_count += 1  # Increment the request counter
            try:
                result = func(*args, **kwargs)
                if result.status_code == 403:
                    raise requests.exceptions.RequestException("Access Denied")
                if self.request_count % 5 == 0:  # Check if 5 requests have been made
                    time.sleep(1)  # Wait for 1 second
                return result.json()
            except requests.exceptions.RequestException as e:
                if "404" not in str(e):
                    logging.error(f"Error in {func.__name__}: {e}")
                    retries += 1
                    if retries <= max_retries:
                        logging.info(f"Retrying... Attempt {retries} of {max_retries}")
                        time.sleep(delay)
                else:
                    logging.error(f"Not retrying for error: {e}")
                    break
        return None

    def _make_request(self, url):
        """
        Make an API request to a given URL.

        :param url: The URL to request data from.
        :type url: str
        :return: The HTTP response.
        :rtype: requests.Response
        :raises requests.exceptions.RequestException: If an error occurs during the API request.
        """
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response

    def _get_page_data(self, page_number):
        """
        Get the data of a single page.

        :param page_number: The page number to retrieve.
        :type page_number: int
        :param page_size: The number of items per page. Defaults to 20.
        :type page_size: int, optional
        :return: The data of the requested page.
        :rtype: list
        """
        api_url = (
            self.api_url
            + "?pageNumber="
            + str(page_number)
            + "&pageSize="
            + str(self.page_size)
        )
        response_json = self.retry_request(self._make_request, api_url)
        if response_json:
            return response_json["data"]
        return []

    def _get_total_page_numbers(self):
        """
        Get the total number of pages in the API request.

        :param page_size: The number of items per page. Defaults to 20.
        :type page_size: int, optional
        :return: The total number of pages.
        :rtype: int
        """
        api_url = self.api_url + "?pageSize=" + str(self.page_size)
        response_json = self.retry_request(self._make_request, api_url)
        if response_json:
            return response_json["totalPages"]
        return 0

    def filter_entry(self, entry, structure):
        def filter_dict(d, struct):
            # Initialize an empty dictionary to store filtered entries
            filtered = {}
            for key, value in d.items():
                if isinstance(value, dict):
                    # If it's a dictionary, recurse
                    filtered[key] = filter_dict(value, struct.get(key, {}))
                elif isinstance(value, list) and key in struct:
                    # Only include lists that are explicitly mentioned in the structure
                    filtered[key] = value
                elif not isinstance(value, list):
                    # Include all non-list items
                    filtered[key] = value
            return filtered

        # Begin the filtering process with the top-level structure
        return filter_dict(entry, structure)

    def collect_data(self, nested_dict):
        """
        Get the data structure of selected attributes for each data in all pages.

        :return: The list of dictionaries containing the selected attributes for each data.
        :rtype: list
        """

        def process_page(page_number):
            """
            Process a single page.
            """
            temp_list_data = []
            data = self._get_page_data(page_number)

            for entry in data:

                entry = self.filter_entry(entry, nested_dict)
                temp_list_data.append(entry)

            print(f"Got data of page {page_number}")
            return temp_list_data

        list_data = []
        for page_number in range(1, self.total_page_number + 1):
            list_data.extend(process_page(page_number))

        return list_data

    def save_data(self, data, endpoint_root):
        """save the data to a json file"""

        data = {endpoint_root: data}

        filename = "module_" + endpoint_root + "_output.json"
        output_file_path = os.path.join(directory, filename)

        # Save
        with open(output_file_path, "w") as f:
            f.write(str(json.dumps(data, indent=3)))

        logging.info("saved json file " + filename + " in ")  # + output_file_path)
        print("saved json file " + filename + " in ")  # + output_file_path)


api = BolognaModulVersionAPI()


# black --line-length 100
