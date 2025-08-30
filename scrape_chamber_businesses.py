import requests
from bs4 import BeautifulSoup
import json
import time
import re
from typing import List, Dict

class ChamberScraperFromScratch:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        self.base_url = "https://business.svcoc.org"
    
    def extract_business_from_panel(self, business_panel, category: str, subcategory: str) -> Dict:
        """Extract business info from a business panel"""
        business = {
            'name': '',
            'phone': '',
            'email': '',
            'website': '',
            'address': '',
            'detail_url': '',
            'category': category,
            'subcategory': subcategory
        }
        
        try:
            # Get business name
            name_elem = business_panel.find('h3') or business_panel.find('h2') or business_panel.find('a', href=lambda x: x and '/Details/' in x)
            if name_elem:
                business['name'] = name_elem.get_text().strip()
            
            # Get detail URL
            detail_link = business_panel.find('a', href=lambda x: x and '/Details/' in x)
            if detail_link:
                detail_url = detail_link.get('href')
                if detail_url.startswith('//'):
                    detail_url = f"https:{detail_url}"
                elif not detail_url.startswith('http'):
                    detail_url = f"{self.base_url}{detail_url}"
                business['detail_url'] = detail_url
            
            # Get phone number
            phone_link = business_panel.find('a', href=lambda x: x and x.startswith('tel:'))
            if phone_link:
                phone_text = phone_link.get_text().strip()
                phone_clean = re.sub(r'[^\d\(\)\-\.\s]', '', phone_text)
                business['phone'] = phone_clean
            else:
                panel_text = business_panel.get_text()
                phone_patterns = [
                    r'(\(\d{3}\)\s*\d{3}-\d{4})',
                    r'(\d{3}-\d{3}-\d{4})',
                    r'(\d{3}\.\d{3}\.\d{4})',
                    r'(\d{3}\s+\d{3}\s+\d{4})',
                    r'(\(\d{3}\)\s*\d{3}\s*\d{4})'
                ]
                for pattern in phone_patterns:
                    phone_match = re.search(pattern, panel_text)
                    if phone_match and '408-736-4971' not in phone_match.group(1):
                        business['phone'] = phone_match.group(1)
                        break
            
            # Get email
            email_link = business_panel.find('a', string=re.compile('Send Email', re.I))
            if email_link:
                business['email'] = 'Send Email Available'
            
            contact_link = business_panel.find('a', href=lambda x: x and 'Contact' in x)
            if contact_link and not business['email']:
                business['email'] = 'Contact Available'
            
            panel_text = business_panel.get_text()
            email_match = re.search(r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', panel_text)
            if email_match:
                business['email'] = email_match.group(1)
            
            # Get website
            website_link = business_panel.find('a', string=re.compile('Visit Website', re.I))
            if website_link and website_link.get('href'):
                href = website_link.get('href')
                if href.startswith('http'):
                    business['website'] = href
            
            if not business['website']:
                all_links = business_panel.find_all('a', href=True)
                for link in all_links:
                    href = link.get('href')
                    if (href and href.startswith('http') and 
                        'svcoc.org' not in href and 
                        'google.com/maps' not in href and
                        'mailto:' not in href):
                        business['website'] = href
                        break
            
            if not business['website']:
                url_pattern = r'(https?://[^\s]+|www\.[^\s]+)'
                url_match = re.search(url_pattern, panel_text)
                if url_match:
                    url = url_match.group(1)
                    if 'svcoc.org' not in url:
                        business['website'] = url
            
            # Get address
            maps_link = business_panel.find('a', href=lambda x: x and 'google.com/maps' in x)
            if maps_link:
                address_text = maps_link.get_text().strip()
                if address_text and len(address_text) > 10:
                    business['address'] = address_text
            
            if not business['address']:
                panel_text = business_panel.get_text()
                address_patterns = [
                    r'(\d+[^,\n]*,\s*[^,\n]*,\s*CA\s*\d{5})',
                    r'(\d+[^,\n]*(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Way|Lane)[^,\n]*)',
                ]
                for pattern in address_patterns:
                    addr_match = re.search(pattern, panel_text)
                    if addr_match:
                        business['address'] = addr_match.group(1).strip()
                        break
            
            return business
            
        except Exception as e:
            print(f"  Error extracting business: {e}")
            return business
    
    def scrape_businesses_from_category(self, category_info: Dict) -> List[Dict]:
        """Scrape all businesses from a category/subcategory page"""
        businesses = []
        
        try:
            response = self.session.get(category_info['url'])
            soup = BeautifulSoup(response.content, 'html.parser')
            
            business_panels = soup.find_all('div', class_=lambda x: x and ('card' in x.lower() or 'member' in x.lower() or 'business' in x.lower() or 'listing' in x.lower()))
            
            if not business_panels:
                all_divs = soup.find_all('div')
                business_panels = []
                for div in all_divs:
                    detail_link = div.find('a', href=lambda x: x and '/Details/' in x)
                    if detail_link:
                        business_panels.append(div)
            
            if not business_panels:
                potential_panels = soup.find_all('div')
                for panel in potential_panels:
                    panel_text = panel.get_text()
                    has_phone = re.search(r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', panel_text)
                    has_email = panel.find('a', string=re.compile('Send Email', re.I))
                    has_website = panel.find('a', string=re.compile('Visit Website', re.I))
                    
                    if has_phone or has_email or has_website:
                        business_panels.append(panel)
            
            print(f"   Found {len(business_panels)} potential business panels")
            
            for panel in business_panels:
                business = self.extract_business_from_panel(
                    panel, 
                    category_info['category'], 
                    category_info['subcategory']
                )
                
                if business['name'] and len(business['name']) > 2:
                    businesses.append(business)
            
            return businesses
            
        except Exception as e:
            print(f"  Error scraping category: {e}")
            return []
    
    def get_manual_subcategory_urls(self) -> List[str]:
        """Return the manually provided subcategory URLs"""
        return [
            "https://business.svcoc.org/activememberdirectory/Search/advertising-media-203632?cid=203656",
            "https://business.svcoc.org/activememberdirectory/Search/advertising-media-203632?cid=203657",
            "https://business.svcoc.org/activememberdirectory/Search/advertising-media-203632?cid=203658",
            "https://business.svcoc.org/activememberdirectory/Search/advertising-media-203632?cid=203660",
            "https://business.svcoc.org/activememberdirectory/Search/advertising-media-203632?cid=203662",
            "https://business.svcoc.org/activememberdirectory/Search/advertising-media-203632?cid=242152",
            "https://business.svcoc.org/activememberdirectory/Search/arts-culture-entertainment-203634?cid=203666",
            "https://business.svcoc.org/activememberdirectory/Search/arts-culture-entertainment-203634?cid=203667",
            "https://business.svcoc.org/activememberdirectory/Search/arts-culture-entertainment-203634?cid=203669",
            "https://business.svcoc.org/activememberdirectory/Search/automotive-marine-203635?cid=203670",
            "https://business.svcoc.org/activememberdirectory/Search/automotive-marine-203635?cid=203671",
            "https://business.svcoc.org/activememberdirectory/Search/business-professional-services-203637?cid=220336",
            "https://business.svcoc.org/activememberdirectory/Search/business-professional-services-203637?cid=203675",
            "https://business.svcoc.org/activememberdirectory/Search/business-professional-services-203637?cid=203668",
            "https://business.svcoc.org/activememberdirectory/Search/business-professional-services-203637?cid=203676",
            "https://business.svcoc.org/activememberdirectory/Search/business-professional-services-203637?cid=220338",
            "https://business.svcoc.org/activememberdirectory/Search/business-professional-services-203637?cid=220339",
            "https://business.svcoc.org/activememberdirectory/Search/business-professional-services-203637?cid=220337",
            "https://business.svcoc.org/activememberdirectory/Search/developers-construction-contractors-203636?cid=203672",
            "https://business.svcoc.org/activememberdirectory/Search/developers-construction-contractors-203636?cid=203673",
            "https://business.svcoc.org/activememberdirectory/Search/developers-construction-contractors-203636?cid=203674",
            "https://business.svcoc.org/activememberdirectory/Search/family-community-civic-organizations-203639?cid=203679",
            "https://business.svcoc.org/activememberdirectory/Search/finance-investments-insurance-203640?cid=203680",
            "https://business.svcoc.org/activememberdirectory/Search/finance-investments-insurance-203640?cid=203683",
            "https://business.svcoc.org/activememberdirectory/Search/finance-investments-insurance-203640?cid=203681",
            "https://business.svcoc.org/activememberdirectory/Search/finance-investments-insurance-203640?cid=203682",
            "https://business.svcoc.org/activememberdirectory/Search/government-education-individuals-203641?cid=203686",
            "https://business.svcoc.org/activememberdirectory/Search/government-education-individuals-203641?cid=203687",
            "https://business.svcoc.org/activememberdirectory/Search/health-care-203642?cid=203688",
            "https://business.svcoc.org/activememberdirectory/Search/health-care-203642?cid=203689",
            "https://business.svcoc.org/activememberdirectory/Search/health-care-203642?cid=465976",
            "https://business.svcoc.org/activememberdirectory/Search/health-care-203642?cid=203690",
            "https://business.svcoc.org/activememberdirectory/Search/health-care-203642?cid=203691",
            "https://business.svcoc.org/activememberdirectory/Search/health-care-203642?cid=203692",
            "https://business.svcoc.org/activememberdirectory/Search/health-care-203642?cid=203693",
            "https://business.svcoc.org/activememberdirectory/Search/health-care-203642?cid=203694",
            "https://business.svcoc.org/activememberdirectory/Search/health-care-203642?cid=203695",
            "https://business.svcoc.org/activememberdirectory/Search/home-garden-203643?cid=203696",
            "https://business.svcoc.org/activememberdirectory/Search/home-garden-203643?cid=203697",
            "https://business.svcoc.org/activememberdirectory/Search/home-garden-203643?cid=203698",
            "https://business.svcoc.org/activememberdirectory/Search/home-garden-203643?cid=203699",
            "https://business.svcoc.org/activememberdirectory/Search/legal-203644?cid=203700",
            "https://business.svcoc.org/activememberdirectory/Search/legal-203644?cid=203702",
            "https://business.svcoc.org/activememberdirectory/Search/lodging-travel-203645?cid=203704",
            "https://business.svcoc.org/activememberdirectory/Search/lodging-travel-203645?cid=203706",
            "https://business.svcoc.org/activememberdirectory/Search/manufacturing-production-wholesale-203646?cid=203707",
            "https://business.svcoc.org/activememberdirectory/Search/personal-services-care-203647?cid=203714",
            "https://business.svcoc.org/activememberdirectory/Search/personal-services-care-203647?cid=203709",
            "https://business.svcoc.org/activememberdirectory/Search/personal-services-care-203647?cid=203710",
            "https://business.svcoc.org/activememberdirectory/Search/personal-services-care-203647?cid=203711",
            "https://business.svcoc.org/activememberdirectory/Search/personal-services-care-203647?cid=203716",
            "https://business.svcoc.org/activememberdirectory/Search/personal-services-care-203647?cid=203717",
            "https://business.svcoc.org/activememberdirectory/Search/pets-veterinary-203648?cid=203718",
            "https://business.svcoc.org/activememberdirectory/Search/pets-veterinary-203648?cid=203719",
            "https://business.svcoc.org/activememberdirectory/Search/public-utilities-energy-environment-203649?cid=203720",
            "https://business.svcoc.org/activememberdirectory/Search/restaurants-food-beverages-203652?cid=203726",
            "https://business.svcoc.org/activememberdirectory/Search/restaurants-food-beverages-203652?cid=203727",
            "https://business.svcoc.org/activememberdirectory/Search/restaurants-food-beverages-203652?cid=203729",
            "https://business.svcoc.org/activememberdirectory/Search/restaurants-food-beverages-203652?cid=203730",
            "https://business.svcoc.org/activememberdirectory/Search/shopping-specialty-retail-203653?cid=203731",
            "https://business.svcoc.org/activememberdirectory/Search/shopping-specialty-retail-203653?cid=203735",
            "https://business.svcoc.org/activememberdirectory/Search/shopping-specialty-retail-203653?cid=203737",
            "https://business.svcoc.org/activememberdirectory/Search/shopping-specialty-retail-203653?cid=203738",
            "https://business.svcoc.org/activememberdirectory/Search/shopping-specialty-retail-203653?cid=203740",
            "https://business.svcoc.org/activememberdirectory/Search/sports-recreation-203654?cid=203744",
            "https://business.svcoc.org/activememberdirectory/Search/sports-recreation-203654?cid=203745",
            "https://business.svcoc.org/activememberdirectory/Search/sports-recreation-203654?cid=203746"
        ]
    
    def scrape_all_manual_subcategories(self) -> Dict[str, str]:
        """Scrape all manually provided subcategory URLs"""
        business_subcategory_map = {}
        
        print(f"\n🔸 STEP 2: Scraping manual subcategory URLs")
        subcategory_urls = self.get_manual_subcategory_urls()
        
        print(f"Processing {len(subcategory_urls)} subcategory URLs...")
        
        for i, url in enumerate(subcategory_urls):
            print(f"\n📋 {i+1}/{len(subcategory_urls)}: {url}")
            
            try:
                response = self.session.get(url)
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Map CID numbers to actual subcategory names
                cid_to_subcategory = {
                    # Advertising & Media
                    '203656': 'Advertising/Promotions',
                    '203657': 'Graphic Design', 
                    '203658': 'Marketing',
                    '203660': 'Printing & Typesetting Services',
                    '203662': 'Signs & Banners',
                    '242152': 'Website Design',
                    
                    # Arts, Culture & Entertainment
                    '203666': 'Art Galleries',
                    '203667': 'Artists, Arts & Crafts',
                    '203669': 'Entertainment',
                    
                    # Automotive & Marine
                    '203670': 'Automotive',
                    '203671': 'Marine Charters, Sales & Service',
                    
                    # Business & Professional Services
                    '220336': 'Biotech',
                    '203675': 'Consultants',
                    '203668': 'Event Planning',
                    '203676': 'Human Resource Services',
                    '220338': 'IT',
                    '220339': 'Photography',
                    '220337': 'Technology',
                    
                    # Developers, Construction & Contractors
                    '203672': 'Architectural Design & Building',
                    '203673': 'Construction Management',
                    '203674': 'Contractors',
                    
                    # Family, Community & Civic Organizations
                    '203679': 'Community Organizations',
                    
                    # Finance, Investments & Insurance
                    '203680': 'Accountants',
                    '203683': 'Banks & Credit Unions',
                    '203681': 'Financial & Investment Services',
                    '203682': 'Insurance',
                    
                    # Government, Education & Individuals
                    '203686': 'Education',
                    '203687': 'Government',
                    
                    # Health Care
                    '203688': 'Assisted Living',
                    '203689': 'Chiropractors',
                    '465976': 'CPR & First Aid Classes',
                    '203690': 'Dental',
                    '203691': 'Holistic Health',
                    '203692': 'Hospitals & Clinics',
                    '203693': 'Medical Supply',
                    '203694': 'Medical, Dental & Nursing Care',
                    '203695': 'Optical Services',
                    
                    # Home & Garden
                    '203696': 'Carpets & Interiors',
                    '203697': 'Home Furnishings',
                    '203698': 'Interior Design',
                    '203699': 'Landscaping',
                    
                    # Legal
                    '203700': 'Attorneys',
                    '203702': 'Tax Preparation',
                    
                    # Lodging & Travel
                    '203704': 'Hotels/Motels',
                    '203706': 'Travel Agencies',
                    
                    # Manufacturing, Production & Wholesale
                    '203707': 'Manufacturing & Production',
                    
                    # Personal Services & Care
                    '203714': 'Beauty Salons/Spas',
                    '203709': 'Childcare',
                    '203710': 'Cleaning Services',
                    '203711': 'Counseling',
                    '203716': 'Personal Services',
                    '203717': 'Security Services',
                    
                    # Pets & Veterinary
                    '203718': 'Pets',
                    '203719': 'Veterinarians',
                    
                    # Public Utilities, Energy & Environment
                    '203720': 'Utilities',
                    
                    # Restaurants, Food & Beverages
                    '203726': 'Food & Beverage/Catering',
                    '203727': 'Grocery Stores',
                    '203729': 'Restaurants',
                    '203730': 'Restaurants & Specialty Dining',
                    
                    # Shopping & Specialty Retail
                    '203731': 'Antiques/Estate Sales/Consignments',
                    '203735': 'Drug & Variety Stores',
                    '203737': 'Gifts & Specialty Items',
                    '203738': 'Hardware',
                    '203740': 'Mail Services/Shipping',
                    
                    # Sports & Recreation
                    '203744': 'Country Clubs',
                    '203745': 'Dance',
                    '203746': 'Fitness'
                }
                
                # Extract CID from URL
                cid_match = re.search(r'cid=(\d+)', url)
                if cid_match:
                    cid = cid_match.group(1)
                    subcategory_name = cid_to_subcategory.get(cid, f"Unknown-CID-{cid}")
                else:
                    subcategory_name = f"No-CID-Found-{i+1}"
                
                print(f"    Subcategory: {subcategory_name}")
                
                # Get businesses
                cat_info = {
                    'category': 'Chamber Members',
                    'subcategory': subcategory_name,
                    'url': url
                }
                
                businesses = self.scrape_businesses_from_category(cat_info)
                
                # Map businesses to subcategory
                for business in businesses:
                    business_name = business.get('name', '').strip()
                    if business_name:
                        business_subcategory_map[business_name] = subcategory_name
                
                print(f"    Found {len(businesses)} businesses")
                
            except Exception as e:
                print(f"    Error: {e}")
            
            time.sleep(0.3)
        
        return business_subcategory_map
    
    def scrape_all_chamber_businesses(self) -> List[Dict]:
        """Main function"""
        print("🏢 Starting Chamber Business Scraper for Mayor of Sunnyvale")
        print("=" * 60)
        
        # Main categories
        main_categories = [
            {"name": "Advertising & Media", "url": "https://business.svcoc.org/activememberdirectory/Search/advertising-media-203632"},
            {"name": "Agriculture, Fishing & Forestry", "url": "https://business.svcoc.org/activememberdirectory/Search/agriculture-fishing-forestry-203633"},
            {"name": "Arts, Culture & Entertainment", "url": "https://business.svcoc.org/activememberdirectory/Search/arts-culture-entertainment-203634"},
            {"name": "Automotive & Marine", "url": "https://business.svcoc.org/activememberdirectory/Search/automotive-marine-203635"},
            {"name": "Business & Professional Services", "url": "https://business.svcoc.org/activememberdirectory/Search/business-professional-services-203637"},
            {"name": "Computers & Telecommunications", "url": "https://business.svcoc.org/activememberdirectory/Search/computers-telecommunications-203638"},
            {"name": "Developers, Construction & Contractors", "url": "https://business.svcoc.org/activememberdirectory/Search/developers-construction-contractors-203639"},
            {"name": "Family, Community & Civic Organizations", "url": "https://business.svcoc.org/activememberdirectory/Search/family-community-civic-organizations-203640"},
            {"name": "Finance, Investments & Insurance", "url": "https://business.svcoc.org/activememberdirectory/Search/finance-investments-insurance-203641"},
            {"name": "General Memberships", "url": "https://business.svcoc.org/activememberdirectory/Search/general-memberships-203642"},
            {"name": "Government, Education & Individuals", "url": "https://business.svcoc.org/activememberdirectory/Search/government-education-individuals-203643"},
            {"name": "Health Care", "url": "https://business.svcoc.org/activememberdirectory/Search/health-care-203644"},
            {"name": "Home & Garden", "url": "https://business.svcoc.org/activememberdirectory/Search/home-garden-203645"},
            {"name": "Legal", "url": "https://business.svcoc.org/activememberdirectory/Search/legal-203646"},
            {"name": "Lodging & Travel", "url": "https://business.svcoc.org/activememberdirectory/Search/lodging-travel-203647"},
            {"name": "Manufacturing, Production & Wholesale", "url": "https://business.svcoc.org/activememberdirectory/Search/manufacturing-production-wholesale-203648"},
            {"name": "NonProfit", "url": "https://business.svcoc.org/activememberdirectory/Search/nonprofit-203649"},
            {"name": "Personal Services & Care", "url": "https://business.svcoc.org/activememberdirectory/Search/personal-services-care-203650"},
            {"name": "Pets & Veterinary", "url": "https://business.svcoc.org/activememberdirectory/Search/pets-veterinary-203651"},
            {"name": "Public Utilities, Energy & Environment", "url": "https://business.svcoc.org/activememberdirectory/Search/public-utilities-energy-environment-203652"},
            {"name": "Real Estate, Moving & Storage", "url": "https://business.svcoc.org/activememberdirectory/Search/real-estate-moving-storage-203653"},
            {"name": "Religious Organizations", "url": "https://business.svcoc.org/activememberdirectory/Search/religious-organizations-203654"},
            {"name": "Restaurants, Food & Beverages", "url": "https://business.svcoc.org/activememberdirectory/Search/restaurants-food-beverages-203655"},
            {"name": "Shopping & Specialty Retail", "url": "https://business.svcoc.org/activememberdirectory/Search/shopping-specialty-retail-203656"},
            {"name": "Sports & Recreation", "url": "https://business.svcoc.org/activememberdirectory/Search/sports-recreation-203657"},
            {"name": "Transportation", "url": "https://business.svcoc.org/activememberdirectory/Search/transportation-203658"}
        ]
        
        all_businesses = []
        
        # STEP 1: Get all businesses
        print("\n🔸 STEP 1: Scraping main categories")
        for i, main_cat in enumerate(main_categories):
            print(f"\n📂 {i+1}/{len(main_categories)}: {main_cat['name']}")
            
            cat_info = {
                'category': main_cat['name'],
                'subcategory': '',
                'url': main_cat['url']
            }
            
            businesses = self.scrape_businesses_from_category(cat_info)
            
            if businesses:
                print(f"   ✅ Found {len(businesses)} businesses")
                all_businesses.extend(businesses)
            else:
                print(f"   📭 No businesses found")
            
            time.sleep(0.5)
        
        # STEP 2: Get subcategory mappings
        all_subcategory_maps = self.scrape_all_manual_subcategories()
        
        # STEP 3: Apply subcategory info
        print(f"\n🔸 STEP 3: Applying subcategory information")
        businesses_with_subcategories = 0
        for business in all_businesses:
            business_name = business.get('name', '').strip()
            if business_name in all_subcategory_maps:
                business['subcategory'] = all_subcategory_maps[business_name]
                businesses_with_subcategories += 1
        
        print(f"   ✅ Applied subcategory info to {businesses_with_subcategories} businesses")
        
        # Remove duplicates
        unique_businesses = {}
        for business in all_businesses:
            name = business['name'].strip()
            if name not in unique_businesses:
                unique_businesses[name] = business
            else:
                existing = unique_businesses[name]
                new_fields = sum(1 for field in ['phone', 'email', 'website', 'address', 'subcategory'] 
                               if business.get(field))
                existing_fields = sum(1 for field in ['phone', 'email', 'website', 'address', 'subcategory'] 
                                    if existing.get(field))
                if new_fields > existing_fields:
                    unique_businesses[name] = business
        
        final_businesses = list(unique_businesses.values())
        
        print(f"\n✅ COMPLETE: Found {len(final_businesses)} unique businesses")
        return final_businesses
    
    def save_businesses(self, businesses: List[Dict]):
        """Save to JSON"""
        with open('businesses.json', 'w', encoding='utf-8') as f:
            json.dump(businesses, f, indent=2, ensure_ascii=False)
        
        print(f"\n💾 Saved {len(businesses)} businesses to businesses.json")
        
        # Summary
        categories = {}
        subcategories = {}
        
        for business in businesses:
            cat = business.get('category', 'Unknown')
            subcat = business.get('subcategory', '')
            
            categories[cat] = categories.get(cat, 0) + 1
            if subcat:
                subcategories[subcat] = subcategories.get(subcat, 0) + 1
        
        print(f"\n📊 Businesses by Category:")
        for cat, count in sorted(categories.items(), key=lambda x: x[1], reverse=True):
            print(f"   {cat}: {count}")
        
        print(f"\n📋 Data Quality:")
        with_phone = sum(1 for b in businesses if b.get('phone'))
        with_email = sum(1 for b in businesses if b.get('email'))
        with_website = sum(1 for b in businesses if b.get('website'))
        with_address = sum(1 for b in businesses if b.get('address'))
        with_subcat = sum(1 for b in businesses if b.get('subcategory'))
        
        print(f"   With phone: {with_phone} ({with_phone/len(businesses)*100:.1f}%)")
        print(f"   With email: {with_email} ({with_email/len(businesses)*100:.1f}%)")
        print(f"   With website: {with_website} ({with_website/len(businesses)*100:.1f}%)")
        print(f"   With address: {with_address} ({with_address/len(businesses)*100:.1f}%)")
        print(f"   With subcategory: {with_subcat} ({with_subcat/len(businesses)*100:.1f}%)")

def main():
    scraper = ChamberScraperFromScratch()
    
    businesses = scraper.scrape_all_chamber_businesses()
    
    if businesses:
        scraper.save_businesses(businesses)
        print(f"\n🎉 SUCCESS! Ready for Mayor of Sunnyvale")
    else:
        print(f"\n❌ No businesses found")

if __name__ == "__main__":
    main()