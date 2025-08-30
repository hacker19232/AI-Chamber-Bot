import requests
from bs4 import BeautifulSoup
import json
import time
from urllib.parse import urljoin
import re

class SmartChamberScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        self.base_url = "https://business.svcoc.org"
        self.main_site = "https://www.svcoc.org"
    
    def clean_and_extract_content(self, soup):
        """Extract content, removing only obvious junk"""
        
        # Remove only the most obvious junk - be conservative
        for element in soup.find_all(['script', 'style', 'noscript']):
            element.decompose()
        
        # Try to find main content area first
        main_content = None
        content_selectors = [
            'main', '[role="main"]', '.main-content', '.content',
            '.page-content', '.post-content', '.entry-content',
            '#main', '#content', '#page-content', '.container'
        ]
        
        for selector in content_selectors:
            main_content = soup.select_one(selector)
            if main_content:
                print(f"    📍 Found content area: {selector}")
                break
        
        if not main_content:
            print(f"    📍 Using full body")
            main_content = soup.find('body') or soup
        
        return main_content
    
    def extract_business_listings(self, soup):
        """Extract structured business information from directory pages"""
        businesses = []
        
        # Look for business listing patterns - be much more aggressive
        # Try different container patterns
        possible_containers = [
            soup.find_all(['div', 'article', 'section'], class_=re.compile(r'(business|listing|member|company)', re.I)),
            soup.find_all('div', class_=re.compile(r'result', re.I)),
            soup.find_all(['div'], attrs={'id': re.compile(r'(business|member|result)', re.I)}),
            # Look for any div that contains both a heading AND contact info
            [div for div in soup.find_all('div') if div.find(['h1','h2','h3','h4','h5']) and re.search(r'\d{3}', div.get_text())],
            # Look for table rows with business data
            soup.find_all('tr'),
            # Look for any element with business-like text patterns
            [elem for elem in soup.find_all(['div', 'li']) if re.search(r'(real estate|restaurant|dental|medical|law|consulting)', elem.get_text().lower())]
        ]
        
        print(f"    🔍 Trying {len(possible_containers)} different container patterns")
        
        for container_list in possible_containers:
            if not container_list:
                continue
                
            print(f"    📦 Found {len(container_list)} potential containers")
            
            for container in container_list:
                business = {}
                container_text = container.get_text()
                
                # Extract business name - try multiple approaches
                name_elem = (container.find(['h1', 'h2', 'h3', 'h4', 'h5']) or
                           container.find(class_=re.compile(r'(name|title|company)', re.I)) or
                           container.find('strong') or
                           container.find('b'))
                
                if name_elem:
                    name = name_elem.get_text().strip()
                    # Skip if it's obviously navigation or junk
                    if len(name) > 3 and not any(skip in name.lower() for skip in ['home', 'about', 'contact', 'search', 'login']):
                        business['name'] = name
                
                # Extract contact info from anywhere in the container
                phone_pattern = r'(\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4})'
                phone_matches = re.findall(phone_pattern, container_text)
                if phone_matches:
                    business['phone'] = phone_matches[0]
                
                # Extract email
                email_pattern = r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})'
                email_matches = re.findall(email_pattern, container_text)
                if email_matches:
                    business['email'] = email_matches[0]
                
                # Extract address - look for street address patterns
                address_pattern = r'(\d+\s+[A-Za-z\s]+(Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Way|Court|Ct|Circle|Cir|Plaza|Pl)[^,\n]*(?:,\s*[A-Za-z\s]+)?(?:,\s*[A-Z]{2})?\s*\d{5}?)'
                address_matches = re.findall(address_pattern, container_text, re.IGNORECASE)
                if address_matches:
                    business['address'] = address_matches[0][0] if isinstance(address_matches[0], tuple) else address_matches[0]
                
                # Get description from remaining text
                paragraphs = container.find_all('p')
                descriptions = []
                for p in paragraphs:
                    desc_text = p.get_text().strip()
                    if len(desc_text) > 20 and not re.search(r'(\d{3}[-.\s]?\d{3}[-.\s]?\d{4}|@)', desc_text):
                        descriptions.append(desc_text)
                
                if descriptions:
                    business['description'] = ' '.join(descriptions[:2])  # First two paragraphs
                
                # Only keep if we have a name and at least one other piece of info
                if business.get('name') and (business.get('phone') or business.get('email') or business.get('address')):
                    businesses.append(business)
                    print(f"    🏢 Found business: {business['name']}")
        
        # Remove duplicates based on name
        seen_names = set()
        unique_businesses = []
        for business in businesses:
            name = business.get('name', '').lower()
            if name not in seen_names:
                seen_names.add(name)
                unique_businesses.append(business)
        
        return unique_businesses
    
    def extract_events(self, soup):
        """Extract event information"""
        events = []
        
        event_containers = soup.find_all(['div', 'article', 'section'], 
                                       class_=re.compile(r'(event|calendar|meeting)', re.I))
        
        for container in event_containers:
            event = {}
            
            # Extract event name
            name_elem = container.find(['h1', 'h2', 'h3', 'h4'])
            if name_elem:
                event['name'] = name_elem.get_text().strip()
            
            # Extract date/time
            date_elem = container.find(class_=re.compile(r'(date|time|when)', re.I))
            if date_elem:
                event['date'] = date_elem.get_text().strip()
            
            # Extract location
            location_elem = container.find(class_=re.compile(r'(location|where|venue)', re.I))
            if location_elem:
                event['location'] = location_elem.get_text().strip()
            
            if event.get('name'):
                events.append(event)
        
        return events
    
    def extract_meaningful_content(self, soup, url):
        """Extract content with better debugging"""
        
        # Clean the soup first
        main_content = self.clean_and_extract_content(soup)
        
        # Get all text for debugging
        all_text = main_content.get_text(separator=' ', strip=True)
        print(f"    📊 Total text length: {len(all_text)}")
        print(f"    🔤 First 200 chars: {all_text[:200]}...")
        
        # Determine page type and extract accordingly
        url_lower = url.lower()
        
        if 'directory' in url_lower or 'member' in url_lower:
            # Business directory page
            businesses = self.extract_business_listings(main_content)
            if businesses:
                print(f"    🏢 Found {len(businesses)} businesses")
                return {
                    'type': 'business_directory',
                    'businesses': businesses,
                    'business_count': len(businesses)
                }
        
        elif 'event' in url_lower or 'calendar' in url_lower:
            # Events page
            events = self.extract_events(main_content)
            if events:
                print(f"    📅 Found {len(events)} events")
                return {
                    'type': 'events',
                    'events': events,
                    'event_count': len(events)
                }
        
        # For other pages, extract key structured content
        content = {}
        
        # Extract main heading
        h1 = main_content.find('h1')
        if h1:
            content['main_heading'] = h1.get_text().strip()
            print(f"    📰 Main heading: {content['main_heading']}")
        
        # Extract ALL paragraphs first, then filter
        paragraphs = []
        for p in main_content.find_all('p'):
            text = p.get_text().strip()
            if len(text) > 20:  # Much more lenient
                paragraphs.append(text)
        
        print(f"    📝 Found {len(paragraphs)} paragraphs")
        if paragraphs:
            content['paragraphs'] = paragraphs[:10]  # Take first 10
        
        # Extract contact information
        contact_info = {}
        
        # Phone numbers
        phone_pattern = r'(\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4})'
        phones = re.findall(phone_pattern, all_text)
        if phones:
            contact_info['phones'] = list(set(phones))
            print(f"    📞 Found phones: {contact_info['phones']}")
        
        # Email addresses
        email_pattern = r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})'
        emails = re.findall(email_pattern, all_text)
        if emails:
            contact_info['emails'] = list(set(emails))
            print(f"    📧 Found emails: {contact_info['emails']}")
        
        if contact_info:
            content['contact_info'] = contact_info
        
        # Extract ALL lists, be less picky
        all_lists = []
        for ul in main_content.find_all(['ul', 'ol']):
            items = []
            for li in ul.find_all('li'):
                item_text = li.get_text().strip()
                if len(item_text) > 5:  # Very lenient
                    items.append(item_text)
            
            if len(items) > 0:
                all_lists.append(items)
        
        if all_lists:
            content['lists'] = all_lists
            print(f"    📋 Found {len(all_lists)} lists")
        
        # If we have ANY content, return it
        if content:
            print(f"    ✅ Extracted content with {len(content)} sections")
            return content
        else:
            print(f"    ❌ No content extracted")
            # Debug: show what we actually found
            print(f"    🐛 Raw text sample: {all_text[:500]}")
            return None
    
    def scrape_page_intelligently(self, page_info):
        """Scrape a page and extract only meaningful content"""
        url = page_info['url']
        
        try:
            print(f"  🎯 Analyzing: {url}")
            response = self.session.get(url, timeout=15)
            
            if response.status_code != 200:
                return None
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Get page title
            title_elem = soup.find('title')
            title = title_elem.get_text().strip() if title_elem else page_info['link_text']
            
            # Extract meaningful content
            meaningful_content = self.extract_meaningful_content(soup, url)
            
            if not meaningful_content:
                print(f"    ⚠️ No meaningful content found")
                return None
            
            # Determine section
            section = "General"
            url_lower = url.lower()
            if 'member' in url_lower or 'join' in url_lower:
                section = "Membership"
            elif 'about' in url_lower or 'board' in url_lower:
                section = "About"
            elif 'event' in url_lower or 'calendar' in url_lower:
                section = "Events"
            elif 'directory' in url_lower or 'business' in url_lower:
                section = "Business Directory"
            elif 'explore' in url_lower or 'dining' in url_lower:
                section = "Explore Sunnyvale"
            
            result = {
                'type': 'chamber_page',
                'section': section,
                'title': title,
                'url': url,
                'content': meaningful_content,
                'link_text': page_info['link_text'],
                'scraped_at': time.strftime('%Y-%m-%d %H:%M:%S')
            }
            
            return result
            
        except Exception as e:
            print(f"    ❌ Error scraping {url}: {e}")
            return None
    
    def discover_pages(self):
        """Discover pages more intelligently"""
        pages = []
        
        # Key starting points
        start_urls = [
            "https://www.svcoc.org/",
            "https://business.svcoc.org/",
            "https://business.svcoc.org/activememberdirectory",
            "https://business.svcoc.org/networkingevents"
        ]
        
        discovered = set()
        
        for start_url in start_urls:
            try:
                response = self.session.get(start_url, timeout=10)
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Find links that are likely to have meaningful content
                links = soup.find_all('a', href=True)
                
                for link in links:
                    href = link.get('href')
                    text = link.get_text().strip()
                    
                    # Make absolute URL
                    if href.startswith('/'):
                        full_url = urljoin(start_url, href)
                    elif href.startswith('http'):
                        full_url = href
                    else:
                        continue
                    
                    # Filter for meaningful pages
                    if (full_url not in discovered and 
                        'svcoc.org' in full_url and
                        len(text) > 3 and
                        not any(skip in full_url.lower() for skip in [
                            'mailto:', 'tel:', '#', 'javascript:', '.pdf', '.jpg', '.png',
                            'login', 'logout', 'register', 'search'
                        ]) and
                        not any(skip in text.lower() for skip in [
                            'login', 'logout', 'register', 'search', 'email', 'phone'
                        ])):
                        
                        discovered.add(full_url)
                        pages.append({
                            'url': full_url,
                            'link_text': text,
                            'found_on': start_url
                        })
                
                time.sleep(1)
                
            except Exception as e:
                print(f"Error discovering from {start_url}: {e}")
        
        return pages
    
    def scrape_intelligently(self):
        """Main scraping function - extract only meaningful content"""
        print("🧠 SMART CHAMBER CONTENT SCRAPER")
        print("="*50)
        print("Extracting ONLY meaningful content, skipping UI junk!")
        
        # Discover pages
        pages = self.discover_pages()
        print(f"🔍 Found {len(pages)} pages to analyze")
        
        meaningful_content = []
        
        for i, page_info in enumerate(pages):
            print(f"\n📄 {i+1}/{len(pages)}: {page_info['link_text'][:50]}...")
            
            content = self.scrape_page_intelligently(page_info)
            if content:
                meaningful_content.append(content)
                print(f"    ✅ Extracted meaningful content!")
            else:
                print(f"    ⚠️ No meaningful content")
            
            time.sleep(1)
        
        # Save the good stuff
        with open('chamber_meaningful_content.json', 'w', encoding='utf-8') as f:
            json.dump(meaningful_content, f, indent=2, ensure_ascii=False)
        
        print(f"\n✅ INTELLIGENT SCRAPING COMPLETE!")
        print(f"   📊 Meaningful pages: {len(meaningful_content)}")
        print(f"   💾 Saved to: chamber_meaningful_content.json")
        
        # Show what we actually got
        for content in meaningful_content:
            print(f"\n📋 {content['title'][:60]}")
            print(f"   Section: {content['section']}")
            if content['content'].get('type') == 'business_directory':
                print(f"   Found {content['content']['business_count']} businesses")
            elif content['content'].get('type') == 'events':
                print(f"   Found {content['content']['event_count']} events")
            elif content['content'].get('key_content'):
                print(f"   Found {len(content['content']['key_content'])} key paragraphs")
            if content['content'].get('contact_info'):
                print(f"   Contact info: {list(content['content']['contact_info'].keys())}")

def main():
    scraper = SmartChamberScraper()
    scraper.scrape_intelligently()

if __name__ == "__main__":
    main()