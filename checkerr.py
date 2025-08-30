import json

def fix_categories_simple():
    """Fix categories using subcategory mapping - simple and clean"""
    
    print("🔧 FIXING CATEGORIES USING SUBCATEGORY MAPPING")
    print("="*50)
    
    # Load businesses
    with open('businesses.json', 'r') as f:
        businesses = json.load(f)
    
    # The mapping we already have from the scraper
    subcategory_to_category = {
        'Advertising/Promotions': 'Advertising & Media',
        'Graphic Design': 'Advertising & Media',
        'Marketing': 'Advertising & Media',
        'Printing & Typesetting Services': 'Advertising & Media',
        'Signs & Banners': 'Advertising & Media',
        'Website Design': 'Advertising & Media',
        'Art Galleries': 'Arts, Culture & Entertainment',
        'Artists, Arts & Crafts': 'Arts, Culture & Entertainment',
        'Entertainment': 'Arts, Culture & Entertainment',
        'Automotive': 'Automotive & Marine',
        'Marine Charters, Sales & Service': 'Automotive & Marine',
        'Biotech': 'Business & Professional Services',
        'Consultants': 'Business & Professional Services',
        'Event Planning': 'Business & Professional Services',
        'Human Resource Services': 'Business & Professional Services',
        'IT': 'Business & Professional Services',
        'Photography': 'Business & Professional Services',
        'Technology': 'Business & Professional Services',
        'Architectural Design & Building': 'Developers, Construction & Contractors',
        'Construction Management': 'Developers, Construction & Contractors',
        'Contractors': 'Developers, Construction & Contractors',
        'Community Organizations': 'Family, Community & Civic Organizations',
        'Accountants': 'Finance, Investments & Insurance',
        'Banks & Credit Unions': 'Finance, Investments & Insurance',
        'Financial & Investment Services': 'Finance, Investments & Insurance',
        'Insurance': 'Finance, Investments & Insurance',
        'Education': 'Government, Education & Individuals',
        'Government': 'Government, Education & Individuals',
        'Assisted Living': 'Health Care',
        'Chiropractors': 'Health Care',
        'CPR & First Aid Classes': 'Health Care',
        'Dental': 'Health Care',
        'Holistic Health': 'Health Care',
        'Hospitals & Clinics': 'Health Care',
        'Medical Supply': 'Health Care',
        'Medical, Dental & Nursing Care': 'Health Care',
        'Optical Services': 'Health Care',
        'Carpets & Interiors': 'Home & Garden',
        'Home Furnishings': 'Home & Garden',
        'Interior Design': 'Home & Garden',
        'Landscaping': 'Home & Garden',
        'Attorneys': 'Legal',
        'Tax Preparation': 'Legal',
        'Hotels/Motels': 'Lodging & Travel',
        'Travel Agencies': 'Lodging & Travel',
        'Manufacturing & Production': 'Manufacturing, Production & Wholesale',
        'Beauty Salons/Spas': 'Personal Services & Care',
        'Childcare': 'Personal Services & Care',
        'Cleaning Services': 'Personal Services & Care',
        'Counseling': 'Personal Services & Care',
        'Personal Services': 'Personal Services & Care',
        'Security Services': 'Personal Services & Care',
        'Pets': 'Pets & Veterinary',
        'Veterinarians': 'Pets & Veterinary',
        'Utilities': 'Public Utilities, Energy & Environment',
        'Food & Beverage/Catering': 'Restaurants, Food & Beverages',
        'Grocery Stores': 'Restaurants, Food & Beverages',
        'Restaurants': 'Restaurants, Food & Beverages',
        'Restaurants & Specialty Dining': 'Restaurants, Food & Beverages',
        'Antiques/Estate Sales/Consignments': 'Shopping & Specialty Retail',
        'Drug & Variety Stores': 'Shopping & Specialty Retail',
        'Gifts & Specialty Items': 'Shopping & Specialty Retail',
        'Hardware': 'Shopping & Specialty Retail',
        'Mail Services/Shipping': 'Shopping & Specialty Retail',
        'Country Clubs': 'Sports & Recreation',
        'Dance': 'Sports & Recreation',
        'Fitness': 'Sports & Recreation'
    }
    
    changes_made = 0
    
    for business in businesses:
        subcategory = business.get('subcategory', '')
        current_category = business.get('category', '')
        
        if subcategory in subcategory_to_category:
            correct_category = subcategory_to_category[subcategory]
            
            if current_category != correct_category:
                business['category'] = correct_category
                changes_made += 1
    
    # Save fixed data
    with open('businesses.json', 'w') as f:
        json.dump(businesses, f, indent=2)
    
    print(f"✅ Changed {changes_made} business categories")
    print(f"💾 Updated businesses.json")
    
    return changes_made

if __name__ == "__main__":
    changes = fix_categories_simple()
    print(f"\n🎉 DONE! Fixed {changes} categories for the Mayor")