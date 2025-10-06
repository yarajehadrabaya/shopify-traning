import argparse
import requests
import xml.etree.ElementTree as ET
import csv
import time
import os
from dotenv import load_dotenv

load_dotenv()  # يقرأ القيم من .env

TOKEN = os.getenv("SHOPIFY_TOKEN")
SHOP_URL = "https://yarayara2003.myshopify.com"
API_VERSION = "2024-10"

def read_xml_file(file_path):
    tree = ET.parse(file_path)
    root = tree.getroot()
    updates = []
    for record in root.findall('record'):
        sku = record.get('product-id')
        quantity = int(record.find('quantity').text)
        updates.append({"sku": sku, "quantity": quantity})
    return updates

def read_csv_file(file_path):
    updates = []
    with open(file_path, newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            if "Variant SKU" in row and "quantity" in row:
                updates.append({"sku": row["Variant SKU"], "quantity": int(row["quantity"])})
    return updates

def get_inventory_item_id(sku):
    query = """
    query ($sku: String!) {
      productVariants(first: 1, query: $sku) {
        edges {
          node {
            id
            sku
            inventoryItem {
              id
            }
          }
        }
      }
    }
    """
    url = f"{SHOP_URL}/admin/api/{API_VERSION}/graphql.json"
    headers = {
        "X-Shopify-Access-Token": ACCESS_TOKEN,
        "Content-Type": "application/json"
    }
    response = requests.post(url, json={"query": query, "variables": {"sku": sku}}, headers=headers)
    data = response.json()
    try:
        node = data["data"]["productVariants"]["edges"][0]["node"]
        return node["inventoryItem"]["id"]
    except (KeyError, IndexError, TypeError):
        print(f"⚠️ SKU not found: {sku}")
        return None

def get_primary_location_id():
    url = f"{SHOP_URL}/admin/api/{API_VERSION}/locations.json"
    headers = {"X-Shopify-Access-Token": ACCESS_TOKEN}
    response = requests.get(url, headers=headers)
    data = response.json()
    print("Shopify locations response:", data)  # ← added print for debugging
    if "locations" in data and len(data["locations"]) > 0:
        return data["locations"][0]["id"]
    else:
        raise Exception("No location found in store.")
    
def set_inventory_level(inventory_item_id, location_id, quantity, dry_run=False):
    url = f"{SHOP_URL}/admin/api/{API_VERSION}/inventory_levels/set.json"
    headers = {
        "X-Shopify-Access-Token": ACCESS_TOKEN,
        "Content-Type": "application/json"
    }
    payload = {
        "location_id": location_id,
        "inventory_item_id": inventory_item_id.split("/")[-1],
        "available": quantity
    }
    if dry_run:
        print(f"[DRY-RUN] Would set quantity {quantity} for {inventory_item_id} at location {location_id}")
    else:
        response = requests.post(url, json=payload, headers=headers)
        if response.status_code == 200:
            print(f"✅ Updated quantity to {quantity} for {inventory_item_id}")
        else:
            print(f"❌ Failed to update {inventory_item_id}: {response.text}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Shopify Bulk Inventory Update Service")
    parser.add_argument("--xml", help="Path to XML file for inventory update")
    parser.add_argument("--csv", help="Path to CSV file for inventory update")
    parser.add_argument("--dry-run", action="store_true", help="Run in test mode without actual changes")
    args = parser.parse_args()

    updates = []
    if args.xml:
        updates = read_xml_file(args.xml)
    elif args.csv:
        updates = read_csv_file(args.csv)
    else:
        print("Please specify an XML or CSV file.")
        exit()

    print(f"Processing {len(updates)} products...")
    location_id = get_primary_location_id()

    for update in updates:
        sku = update["sku"]
        qty = update["quantity"]
        inventory_item_id = get_inventory_item_id(sku)
        if inventory_item_id:
            set_inventory_level(inventory_item_id, location_id, qty, dry_run=args.dry_run)
            time.sleep(0.5)

    print("All products processed successfully.")
