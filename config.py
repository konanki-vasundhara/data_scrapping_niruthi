"""
Configuration for USDA PSD Data Scraper
"""
from typing import Dict, List
import re

# Commodity categories
COMMODITY_CATEGORIES = {
    "grains": ["Wheat", "Corn", "Rice, Milled", "Barley", "Oats", "Rye", "Millet", "Mixed Grain", "Sorghum"],
    "oilseeds": ["Oilseed, Soybean", "Oilseed, Soybean (Local)", "Oilseed, Rapeseed", 
                 "Oilseed, Peanut", "Oilseed, Sunflowerseed", "Oilseed, Cottonseed",
                 "Oilseed, Copra", "Oilseed, Palm Kernel"],
    "meals": ["Meal, Soybean", "Meal, Soybean (Local)", "Meal, Rapeseed", "Meal, Peanut",
              "Meal, Sunflowerseed", "Meal, Cottonseed", "Meal, Copra", "Meal, Palm Kernel",
              "Meal, Fish"],
    "oils": ["Oil, Soybean", "Oil, Soybean (Local)", "Oil, Rapeseed", "Oil, Peanut",
             "Oil, Sunflowerseed", "Oil, Cottonseed", "Oil, Coconut", "Oil, Palm",
             "Oil, Palm Kernel", "Oil, Olive"],
    "cotton": ["Cotton", "Cotton (Metric Tons)"],
    "dairy": ["Dairy, Butter", "Dairy, Cheese", "Dairy, Dry Whole Milk Powder",
              "Dairy, Milk, Fluid", "Dairy, Milk, Nonfat Dry"],
    "livestock": ["Meat, Beef and Veal", "Meat, Swine", "Meat, Chicken",
                  "Poultry, Meat, Broiler", "Animal Numbers, Cattle", "Animal Numbers, Swine"],
    "fruits": ["Apples, Fresh", "Cherries (Sweet&Sour), Fresh", "Grapefruit, Fresh",
               "Grapes, Fresh Table", "Oranges, Fresh", "Orange Juice",
               "Peaches & Nectarines, Fresh", "Pears, Fresh"],
    "nuts": ["Almonds, Shelled Basis", "Pistachios, Inshell Basis", "Walnuts, Inshell Basis"],
    "other": ["Coffee, Green", "Sugar, Centrifugal"]
}

# All commodities dictionary
COMMODITIES = {}
for category_items in COMMODITY_CATEGORIES.values():
    for commodity in category_items:
        COMMODITIES[commodity] = True

# Country codes
COUNTRIES = {
    "US": "United States",
    "IN": "India",
    "CN": "China",
    "BR": "Brazil",
    "AR": "Argentina",
    "RU": "Russia",
    "EU": "European Union",
    "WORLD": "World Total",
    "AU": "Australia",
    "CA": "Canada",
    "MX": "Mexico",
    "ID": "Indonesia",
    "MY": "Malaysia",
    "PK": "Pakistan",
    "BD": "Bangladesh",
    "NG": "Nigeria",
    "ZA": "South Africa"
}

# USDA attributes
USDA_ATTRIBUTES = [
    "Area Harvested",
    "Beginning Stocks",
    "Production",
    "Imports",
    "Total Supply",
    "Crush",
    "Food Use Domestic",
    "Feed Waste Domestic",
    "Total Domestic",
    "Exports",
    "Ending Stocks",
    "Total Distribution",
    "Yield"
]

# Attribute units
ATTRIBUTE_UNITS = {
    "Area Harvested": "1000 HA",
    "Beginning Stocks": "1000 MT",
    "Production": "1000 MT",
    "Imports": "1000 MT",
    "Total Supply": "1000 MT",
    "Crush": "1000 MT",
    "Food Use Domestic": "1000 MT",
    "Feed Waste Domestic": "1000 MT",
    "Total Domestic": "1000 MT",
    "Exports": "1000 MT",
    "Ending Stocks": "1000 MT",
    "Total Distribution": "1000 MT",
    "Yield": "MT/HA"
}

# Download directory
DOWNLOAD_DIR = "downloads"

# Year constraints
MIN_YEAR = 1960
CURRENT_YEAR = 2026

def get_commodities_by_category(category: str) -> List[str]:
    """Get commodities for a specific category."""
    return COMMODITY_CATEGORIES.get(category.lower(), [])

def get_commodities_by_pattern(pattern: str) -> List[Dict]:
    """Get commodities matching a pattern."""
    pattern_lower = pattern.lower()
    matching = []
    
    for commodity in COMMODITIES:
        if pattern_lower in commodity.lower():
            # Find category for this commodity
            category = None
            for cat_name, cat_items in COMMODITY_CATEGORIES.items():
                if commodity in cat_items:
                    category = cat_name
                    break
            
            matching.append({
                "name": commodity,
                "category": category
            })
    
    return matching

def get_all_commodity_names() -> List[str]:
    """Get all commodity names."""
    return list(COMMODITIES.keys())

def clean_commodity_name(name: str) -> str:
    """Clean commodity name for safe filename usage."""
    # First, handle specific problematic characters
    cleaned = name.strip()
    
    # Replace & with 'and' (but only when not part of a word)
    cleaned = re.sub(r'\s*&\s*', '_and_', cleaned)
    
    # Replace other problematic characters with underscores
    cleaned = re.sub(r'[,\/\\()]', '_', cleaned)
    
    # Remove any remaining parentheses
    cleaned = cleaned.replace('(', '_').replace(')', '_')
    
    # Replace multiple underscores with single underscore
    cleaned = re.sub(r'_+', '_', cleaned)
    
    # Remove leading/trailing underscores
    cleaned = cleaned.strip('_')
    
    # Replace spaces with underscores
    cleaned = cleaned.replace(' ', '_')
    
    # Convert to lowercase
    cleaned = cleaned.lower()
    
    return cleaned