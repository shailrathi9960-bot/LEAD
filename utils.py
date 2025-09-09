import csv
from typing import List, Dict, Any

def save_to_csv(data: List[Dict[str, Any]], filename: str = "leads.csv") -> None:
    """
    Saves a list of dictionaries to a CSV file.

    Args:
        data (List[Dict[str, Any]]): The list of lead data to save.
        filename (str): The name of the output CSV file.
    """
    if not data:
        print("No data to save.")
        return

    # Define the headers based on the blueprint's requirements
    fieldnames = ["URL", "CompanyName", "Emails", "PhoneNumbers", "SocialLinks"]

    print(f"Saving {len(data)} leads to {filename}...")

    with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        for row in data:
            # Ensure all keys are present to avoid errors, defaulting to empty string
            filtered_row = {key: row.get(key, "") for key in fieldnames}
            writer.writerow(filtered_row)

    print(f"Successfully saved data to {filename}")
