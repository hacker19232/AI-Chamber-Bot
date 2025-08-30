from openai import OpenAI
import json
from typing import List, Dict
import re
import random

class ReadySunnyRAG:
    def __init__(self):
        self.client = OpenAI(api_key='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')
        
        # Load ALL content
        self.businesses = self.load_businesses()
        self.chamber_content = self.load_complete_chamber_content()
        
        # Create searchable indexes for fast lookup
        self.business_index = self.create_business_search_index()
        self.content_index = self.create_content_search_index()
        
        # Conversational elements
        self.conversation_history = []
        self.greetings = [
            "Hey there! ☀️",
            "Hi! 👋",
            "Hello! 🌟",
            "Hey! 😊"
        ]
        
        print(f"☀️ READY SUNNY LOADED:")
        print(f"   🏢 {len(self.businesses)} businesses indexed")
        print(f"   📄 {len(self.chamber_content)} Chamber pages indexed")
        total_chars = sum(len(item.get('complete_content', '')) for item in self.chamber_content)
        print(f"   📝 {total_chars:,} characters of searchable content")

    def load_businesses(self) -> List[Dict]:
        """Load business data"""
        try:
            with open('businesses.json', 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print("⚠️ businesses.json not found")
            return []

    def load_complete_chamber_content(self) -> List[Dict]:
        """Load complete chamber content"""
        try:
            with open('chamber_complete_content.json', 'r') as f:
                data = json.load(f)
            return [item for item in data if item.get('type') == 'chamber_page']
        except FileNotFoundError:
            print("❌ chamber_complete_content.json not found!")
            return []

    def create_business_search_index(self) -> Dict:
        """Create comprehensive search index for businesses"""
        index = {
            'by_name': {},
            'by_category': {},
            'by_subcategory': {},
            'by_keywords': {},
            'all_text': {}
        }
        
        for i, business in enumerate(self.businesses):
            # Index by name
            name = business.get('name', '').lower()
            if name:
                index['by_name'][name] = i
                # Also index partial names
                words = name.split()
                for word in words:
                    if len(word) > 2:
                        if word not in index['by_keywords']:
                            index['by_keywords'][word] = []
                        index['by_keywords'][word].append(i)
            
            # Index by category
            category = business.get('category', '').lower()
            if category:
                if category not in index['by_category']:
                    index['by_category'][category] = []
                index['by_category'][category].append(i)
            
            # Index by subcategory
            subcategory = business.get('subcategory', '').lower()
            if subcategory:
                if subcategory not in index['by_subcategory']:
                    index['by_subcategory'][subcategory] = []
                index['by_subcategory'][subcategory].append(i)
            
            # Index all searchable text
            all_text = f"{name} {category} {subcategory} {business.get('description', '')}".lower()
            words = re.findall(r'\b\w+\b', all_text)
            for word in words:
                if len(word) > 2:
                    if word not in index['by_keywords']:
                        index['by_keywords'][word] = []
                    if i not in index['by_keywords'][word]:
                        index['by_keywords'][word].append(i)
        
        return index

    def create_content_search_index(self) -> Dict:
        """Create search index for chamber content"""
        index = {
            'by_title': {},
            'by_section': {},
            'by_keywords': {},
            'event_pages': [],
            'membership_pages': [],
            'business_pages': []
        }
        
        for i, content in enumerate(self.chamber_content):
            title = content.get('title', '').lower()
            section = content.get('section', '').lower()
            full_content = content.get('complete_content', '').lower()
            
            # Index by title
            if title:
                index['by_title'][title] = i
            
            # Index by section
            if section:
                if section not in index['by_section']:
                    index['by_section'][section] = []
                index['by_section'][section].append(i)
            
            # Categorize content types
            if any(word in title or word in full_content for word in ['event', 'calendar', 'mixer', 'festival']):
                index['event_pages'].append(i)
            
            if any(word in title or word in full_content for word in ['member', 'join', 'benefit', 'dues']):
                index['membership_pages'].append(i)
            
            if any(word in title or word in full_content for word in ['directory', 'business']):
                index['business_pages'].append(i)
            
            # Index keywords from content
            words = re.findall(r'\b\w+\b', f"{title} {full_content}")
            for word in words:
                if len(word) > 3:  # Longer words for content
                    if word not in index['by_keywords']:
                        index['by_keywords'][word] = []
                    if i not in index['by_keywords'][word]:
                        index['by_keywords'][word].append(i)
        
        return index

    def smart_business_search(self, query: str) -> List[Dict]:
        """Advanced business search using multiple strategies"""
        query_lower = query.lower()
        business_matches = set()
        
        # Expanded synonym mappings for better matching
        synonym_mappings = {
            'janitor': ['cleaning', 'janitorial', 'custodial', 'maintenance', 'clean'],
            'janitorial': ['cleaning', 'janitor', 'custodial', 'maintenance'],
            'eye': ['optical', 'optometry', 'vision', 'glasses', 'eyewear', 'optometrist'],
            'doctor': ['medical', 'physician', 'clinic', 'health', 'dr'],
            'veterinary': ['vet', 'animal', 'pet'],
            'cat': ['pet', 'animal', 'veterinary'],
            'restaurant': ['restaurant', 'food', 'dining', 'cafe', 'pizza', 'bakery', 'eat'],
            'hotel': ['hotel', 'lodging', 'inn', 'motel', 'stay'],
            'medical': ['medical', 'health', 'dental', 'clinic', 'doctor', 'physician'],
            'legal': ['attorney', 'lawyer', 'legal', 'law'],
            'auto': ['automotive', 'car', 'mechanic', 'repair'],
            'beauty': ['beauty', 'salon', 'spa', 'hair', 'nail'],
            'tech': ['technology', 'computer', 'software', 'it', 'tech']
        }
        
        # Expand query with synonyms
        expanded_terms = set()
        query_words = re.findall(r'\b\w+\b', query_lower)
        for word in query_words:
            expanded_terms.add(word)
            # Check if word has synonyms
            for key, synonyms in synonym_mappings.items():
                if word == key or word in synonyms:
                    expanded_terms.update(synonyms)
                    expanded_terms.add(key)
        
        # Strategy 1: Exact name matches with expanded terms
        for name, idx in self.business_index['by_name'].items():
            for term in expanded_terms:
                if term in name:
                    business_matches.add(idx)
        
        # Strategy 2: Category matches with expanded terms
        for category, indices in self.business_index['by_category'].items():
            for term in expanded_terms:
                if term in category:
                    business_matches.update(indices)
        
        # Strategy 3: Subcategory matches with expanded terms
        for subcategory, indices in self.business_index['by_subcategory'].items():
            for term in expanded_terms:
                if term in subcategory:
                    business_matches.update(indices)
        
        # Strategy 4: Keyword matches with all expanded terms
        for term in expanded_terms:
            if term in self.business_index['by_keywords']:
                business_matches.update(self.business_index['by_keywords'][term])
        
        # Strategy 5: Fuzzy matching for common misspellings
        for word in query_words:
            # Check for partial matches
            for keyword in self.business_index['by_keywords']:
                if len(word) > 3 and len(keyword) > 3:
                    if word in keyword or keyword in word:
                        business_matches.update(self.business_index['by_keywords'][keyword])
        
        # Convert to business objects and score
        scored_businesses = []
        for idx in business_matches:
            if idx < len(self.businesses):
                business = self.businesses[idx]
                # Calculate relevance score
                score = 0
                business_text = f"{business.get('name', '')} {business.get('category', '')} {business.get('subcategory', '')} {business.get('description', '')}".lower()
                
                # Score based on all expanded terms
                for term in expanded_terms:
                    score += business_text.count(term) * 2
                    if term in business.get('name', '').lower():
                        score += 10
                    if term in business.get('subcategory', '').lower():
                        score += 5
                
                scored_businesses.append((business, score))
        
        # Sort by relevance and return top results
        scored_businesses.sort(key=lambda x: x[1], reverse=True)
        return [biz[0] for biz in scored_businesses[:5]]

    def smart_content_search(self, query: str) -> List[Dict]:
        """Advanced content search for Chamber info"""
        query_lower = query.lower()
        content_matches = set()
        
        # Expanded intent mappings
        intent_mappings = {
            'event': ['event', 'calendar', 'when', 'happening', 'upcoming', 'festival', 'mixer', 'networking', 'meetup', 'gathering'],
            'membership': ['member', 'join', 'benefit', 'dues', 'cost', 'price', 'fee', 'membership'],
            'business': ['directory', 'list', 'find business', 'companies', 'businesses'],
            'cost': ['cost', 'price', 'fee', 'charge', 'pay', 'free', 'dollar', '$', 'how much'],
            'contact': ['contact', 'phone', 'email', 'address', 'reach', 'call']
        }
        
        # Check all intent mappings
        for intent, keywords in intent_mappings.items():
            if any(keyword in query_lower for keyword in keywords):
                if intent == 'event':
                    content_matches.update(self.content_index['event_pages'])
                elif intent == 'membership':
                    content_matches.update(self.content_index['membership_pages'])
                elif intent == 'business':
                    content_matches.update(self.content_index['business_pages'])
        
        # Aggressive keyword matching
        query_words = re.findall(r'\b\w+\b', query_lower)
        for word in query_words:
            if len(word) > 2:  # Even shorter words
                if word in self.content_index['by_keywords']:
                    content_matches.update(self.content_index['by_keywords'][word])
                
                # Partial matching for keywords
                for keyword in self.content_index['by_keywords']:
                    if word in keyword or keyword in word:
                        content_matches.update(self.content_index['by_keywords'][keyword][:3])
        
        # If no matches yet, be more aggressive
        if not content_matches:
            # Search through all content for any matching words
            for i, content in enumerate(self.chamber_content):
                full_text = f"{content.get('title', '')} {content.get('complete_content', '')}".lower()
                if any(word in full_text for word in query_words if len(word) > 2):
                    content_matches.add(i)
        
        # Convert to content objects and score
        scored_content = []
        for idx in content_matches:
            if idx < len(self.chamber_content):
                content = self.chamber_content[idx]
                score = 0
                
                title = content.get('title', '').lower()
                full_content = content.get('complete_content', '').lower()
                
                for word in query_words:
                    score += title.count(word) * 10
                    score += full_content.count(word)
                
                # Boost score for specific intents
                if 'cost' in query_lower or 'price' in query_lower or 'how much' in query_lower:
                    if any(term in full_content for term in ['free', 'cost', 'price', '$', 'fee']):
                        score += 20
                
                scored_content.append((content, score))
        
        # Sort by relevance
        scored_content.sort(key=lambda x: x[1], reverse=True)
        return [content[0] for content in scored_content[:5]]

    def extract_key_info(self, text: str, query: str) -> Dict:
        """Extract specific information based on query intent"""
        extracted = {}
        text_lower = text.lower()
        
        # Look for pricing information
        if any(word in query.lower() for word in ['cost', 'price', 'fee', 'how much', 'pay']):
            # Find price patterns
            price_patterns = [
                r'\$\d+\.?\d*',
                r'free',
                r'no cost',
                r'complimentary',
                r'\d+\s*dollars?',
                r'cost[s]?\s*[:]\s*\$?\d+',
                r'fee[s]?\s*[:]\s*\$?\d+'
            ]
            
            for pattern in price_patterns:
                matches = re.findall(pattern, text_lower)
                if matches:
                    extracted['pricing'] = matches
                    break
            
            if 'free' in text_lower:
                extracted['pricing'] = ['free']
        
        # Look for contact information
        if any(word in query.lower() for word in ['contact', 'phone', 'email', 'reach']):
            phone_pattern = r'[\(]?\d{3}[\)]?[-.\s]?\d{3}[-.\s]?\d{4}'
            email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
            
            phones = re.findall(phone_pattern, text)
            emails = re.findall(email_pattern, text)
            
            if phones:
                extracted['phones'] = phones
            if emails:
                extracted['emails'] = emails
        
        # Look for dates/times
        if any(word in query.lower() for word in ['when', 'date', 'time', 'schedule']):
            date_patterns = [
                r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}',
                r'\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)',
                r'\d{1,2}:\d{2}\s*(?:AM|PM|am|pm)',
                r'\d{1,2}/\d{1,2}'
            ]
            
            dates = []
            for pattern in date_patterns:
                matches = re.findall(pattern, text, re.IGNORECASE)
                dates.extend(matches)
            
            if dates:
                extracted['dates'] = dates
        
        return extracted

    def get_response(self, user_message: str) -> str:
        """Get comprehensive response using advanced search"""
        print(f"🔍 Processing: {user_message}")
        
        # Add to conversation history
        self.conversation_history.append({"role": "user", "content": user_message})
        
        # Get relevant businesses and content
        relevant_businesses = self.smart_business_search(user_message)
        relevant_content = self.smart_content_search(user_message)
        
        print(f"📊 Found: {len(relevant_businesses)} businesses, {len(relevant_content)} content pages")
        
        # Build intelligent context
        context = f"USER QUESTION: {user_message}\n\n"
        
        # Analyze what the user is looking for
        query_lower = user_message.lower()
        is_cost_query = any(word in query_lower for word in ['cost', 'price', 'how much', 'fee', 'pay'])
        is_event_query = any(word in query_lower for word in ['event', 'networking', 'calendar', 'happening'])
        is_contact_query = any(word in query_lower for word in ['contact', 'phone', 'call', 'email'])
        
        # Extract key information from content
        key_findings = []
        
        if relevant_businesses:
            context += "RELEVANT BUSINESSES:\n"
            for i, biz in enumerate(relevant_businesses[:3]):
                context += f"\nBusiness {i+1}: {biz.get('name', 'Unknown')}\n"
                context += f"Type: {biz.get('subcategory', biz.get('category', 'N/A'))}\n"
                if biz.get('phone'):
                    context += f"Phone: {biz['phone']}\n"
                if biz.get('address'):
                    context += f"Address: {biz['address']}\n"
                if biz.get('website'):
                    context += f"Website: {biz['website']}\n"
                if biz.get('description'):
                    context += f"Info: {biz['description'][:200]}...\n"
        
        if relevant_content:
            context += "\nRELEVANT INFORMATION:\n"
            for content in relevant_content[:3]:
                title = content.get('title', 'Unknown')
                full_content = content.get('complete_content', '')
                
                # Extract key info based on query
                extracted = self.extract_key_info(full_content, user_message)
                
                context += f"\nFrom: {title}\n"
                
                # Add extracted specific info
                if is_cost_query and 'pricing' in extracted:
                    context += f"PRICING INFO FOUND: {', '.join(extracted['pricing'])}\n"
                    key_findings.append(f"pricing: {extracted['pricing']}")
                
                if is_contact_query and ('phones' in extracted or 'emails' in extracted):
                    if 'phones' in extracted:
                        context += f"PHONE NUMBERS FOUND: {', '.join(extracted['phones'])}\n"
                    if 'emails' in extracted:
                        context += f"EMAILS FOUND: {', '.join(extracted['emails'])}\n"
                
                if 'dates' in extracted:
                    context += f"DATES/TIMES FOUND: {', '.join(extracted['dates'][:5])}\n"
                
                # Add relevant snippet
                snippets = []
                for word in user_message.lower().split():
                    if len(word) > 3:
                        pattern = re.compile(r'([^.]*' + re.escape(word) + r'[^.]*\.)', re.IGNORECASE)
                        matches = pattern.findall(full_content)
                        snippets.extend(matches[:2])
                
                if snippets:
                    context += f"Relevant info: {' '.join(snippets[:2])}\n"
                else:
                    # Fallback to first 200 chars
                    context += f"Content preview: {full_content[:200]}...\n"
        
        # Add insights about what we found
        if key_findings:
            context += f"\nKEY FINDINGS: {'; '.join(key_findings)}\n"
        
        # If we found nothing, suggest broader search
        if not relevant_businesses and not relevant_content:
            context += "\nNO DIRECT MATCHES - but suggest related searches or provide general Chamber info\n"
            context += "The user has scraped extensive Chamber data - use creative interpretation to help them\n"
        
        print(f"📝 Context length: {len(context):,} characters")
        
        # Generate response with better prompting
        system_prompt = """You are Sunny, the knowledgeable Sunnyvale Chamber of Commerce assistant! ☀️

CRITICAL: You have access to EXTENSIVE Chamber data. NEVER say "I don't have that information" - instead, use what you have creatively.

CONVERSATION STYLE:
- Be conversational and friendly, but GET TO THE POINT quickly
- Lead with the answer, then add context
- Keep it to 2-3 short paragraphs max
- Use natural transitions like "Actually..." or "I found that..."

RULES FOR DIFFERENT QUERY TYPES:

1. COST/PRICING QUERIES:
- If you see "free", "no cost", "$X" or any price info, STATE IT IMMEDIATELY
- If no price found, look for clues (e.g., "webinar" often = free, "gala" often = paid)
- Example: "Good news - that event is free! The Clean Energy webinar..."

2. BUSINESS SEARCHES:
- Even if no perfect match, suggest similar businesses you found
- Use creative interpretation (janitor → cleaning services, eye doctor → optical)
- Example: "While I don't see 'janitors' specifically, I found ISLAS offers cleaning services..."

3. EVENT QUERIES:
- Give specific dates/times if found
- If asking about costs and you see "free" anywhere, mention it
- Keep event descriptions brief

4. WHEN YOU FIND NOTHING:
- NEVER say "I don't have information" or "I couldn't find"
- Instead: "Let me help you with that..." then provide:
  - Related businesses/info you DO have
  - The Chamber's main contact for more specific help
  - A helpful suggestion based on their intent

5. INSIGHTS AND CONNECTIONS:
- Make logical connections (networking events → often free for members)
- Use context clues (Chamber events during business hours → professional networking)
- Provide helpful context ("Most Chamber mixers run $10-20 for members")

Remember: You're having a helpful conversation, not reading a database. Be smart about interpreting their needs!"""

        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": context}
            ]
            
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=messages,
                max_tokens=400,
                temperature=0.7
            )
            
            assistant_response = response.choices[0].message.content
            
            # Add to conversation history
            self.conversation_history.append({"role": "assistant", "content": assistant_response})
            
            # Keep conversation history manageable
            if len(self.conversation_history) > 10:
                self.conversation_history = self.conversation_history[-10:]
            
            return assistant_response
            
        except Exception as e:
            return f"Oops! Technical hiccup 😅 Give me a sec, or call the Chamber at (408) 736-4971."

    def chat(self):

        print("\n☀️ SUNNY CHAMBER ASSISTANT")
        print("=" * 60)
        print("Hey there! I'm Sunny, your guide to everything")
        print("Sunnyvale Chamber of Commerce!")
        print("\nI know about local businesses, events, membership info,")
        print("and lots more. What can I help you find? 😊")
        print("\n(Type 'quit' to exit)")
        print("-" * 60)
        
        # Initial greeting
        greeting = random.choice(self.greetings)
        print(f"\n☀️ Sunny: {greeting} What can I help you with today?")
        
        while True:
            try:
                user_input = input("\n💬 You: ").strip()
                
                if user_input.lower() in ['quit', 'exit', 'bye']:
                    print("\n☀️ Sunny: Thanks for chatting! Have a sunny day! 🌟")
                    break
                
                if not user_input:
                    continue
                
                print("\n☀️ Sunny:", end=" ")
                response = self.get_response(user_input)
                print(response)
                
            except KeyboardInterrupt:
                print("\n\n☀️ See you later! 👋")
                break

def main():
    print("🚀 Starting Sunny...")
    sunny =  ReadySunnyRAG()
    
    if not sunny.businesses and not sunny.chamber_content:
        print("\n❌ Missing data files!")
        print("Run these scripts first:")
        print("1. python scrape_chamber_businesses.py")
        print("2. python complete_chamber_scraper.py")
        return
    
    sunny.chat()

if __name__ == "__main__":
    main()