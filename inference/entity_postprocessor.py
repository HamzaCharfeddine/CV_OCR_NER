"""
Entity Post-Processor for Named Entity Recognition
"""
import re
import json
from typing import List, Dict, Any
from collections import defaultdict


class EntityPostProcessor:
    """
    Post-processes NER entities using general-purpose algorithms:
    1. Text normalization (whitespace, special characters)
    2. Email pattern extraction (regex)
    3. Exact duplicate removal (set-based)
    4. Longest-match deduplication (string matching)
    """
    
    # Standard patterns
    EMAIL_PATTERN = re.compile(r'\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b')
    YEAR_PATTERN = re.compile(r'\b(19|20)\d{2}\b')
    
    def __init__(self):
        pass
    
    def normalize_text(self, text: str) -> str:
        """
        Normalize text using standard cleaning operations:
        - Collapse multiple whitespace to single space
        - Remove leading/trailing whitespace
        - Remove leading/trailing punctuation
        """
        if not text:
            return ""
        
        # Normalize whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Strip whitespace and common punctuation
        text = text.strip(' \t\n\r,./\\|;:@-')
        
        return text
    
    def extract_email(self, text: str) -> tuple:
        """
        Extract email using regex pattern matching.
        Returns: (email, remaining_text) or (None, original_text)
        """
        match = self.EMAIL_PATTERN.search(text)
        if match:
            email = match.group(0)
            remaining = text.replace(email, '').strip()
            return email, remaining
        return None, text
    
    def is_valid_email(self, text: str) -> bool:
        """Validate email format using regex"""
        return bool(self.EMAIL_PATTERN.fullmatch(text.strip()))
    
    def extract_year(self, text: str) -> str:
        """Extract 4-digit year (19xx or 20xx) if present"""
        match = self.YEAR_PATTERN.search(text)
        return match.group(0) if match else text
    
    def remove_exact_duplicates(self, items: List[Dict]) -> List[Dict]:
        """
        Remove exact duplicate dictionaries using set-based comparison.
        
        Algorithm:
        1. Convert each dict to sorted tuple (hashable)
        2. Track seen tuples in a set
        3. Keep only first occurrence of each unique tuple
        
        Time complexity: O(n * m log m) where n=items, m=avg keys per dict
        """
        if not items:
            return []
        
        unique = []
        seen = set()
        
        for item in items:
            # Create hashable representation
            item_tuple = tuple(sorted(item.items()))
            
            if item_tuple not in seen:
                seen.add(item_tuple)
                unique.append(item)
        
        return unique
    
    def deduplicate_by_longest(self, strings: List[str]) -> List[str]:
        """
        Remove duplicate strings, keeping longest version.
        
        Algorithm:
        1. For each string, check against existing unique strings
        2. If exact match (case-insensitive) → skip
        3. If substring of existing → skip (existing is longer)
        4. If existing is substring → replace (current is longer)
        5. Otherwise → add as new unique string
        
        Time complexity: O(n²) where n=number of strings
        """
        if not strings:
            return []
        
        unique = []
        
        for current in strings:
            current_normalized = current.lower().strip()
            
            found_duplicate = False
            for i, existing in enumerate(unique):
                existing_normalized = existing.lower().strip()
                
                # Exact match
                if current_normalized == existing_normalized:
                    found_duplicate = True
                    break
                
                # Current is substring of existing (existing is longer)
                if current_normalized in existing_normalized:
                    found_duplicate = True
                    break
                
                # Existing is substring of current (current is longer)
                if existing_normalized in current_normalized:
                    unique[i] = current  # Replace with longer version
                    found_duplicate = True
                    break
            
            if not found_duplicate:
                unique.append(current)
        
        return unique
    
    def group_entities_by_type(self, entities: List[Dict]) -> Dict[str, List[str]]:
        """
        Group entities by type and apply basic cleaning.
        
        Process:
        1. Extract emails from text fields (pattern matching)
        2. Normalize all text (whitespace, punctuation)
        3. Filter empty strings
        4. Group by entity type
        """
        grouped = defaultdict(list)
        
        for entity in entities:
            text = entity['text']
            entity_type = entity['entity']
            
            # Skip empty text
            if not text or not text.strip():
                continue
            
            # Extract email if present in non-email fields
            if entity_type in ['Designation', 'Companies worked at', 'Name']:
                email, remaining = self.extract_email(text)
                if email:
                    grouped['Email Address'].append(email)
                    text = remaining
                    if not text or len(text) < 2:
                        continue
            
            # Normalize text
            text = self.normalize_text(text)
            
            # Skip if empty after normalization
            if not text:
                continue
            
            grouped[entity_type].append(text)
        
        return grouped
    
    def structure_cv_data(self, grouped_entities: Dict[str, List[str]]) -> Dict[str, Any]:
        """
        Structure grouped entities into CV format.
        
        Structure:
        - Personal info: single values (name, email, location)
        - Education: list of {degree, institution, year} mappings
        - Experience: list of {position, company, duration} mappings
        - Skills: list of strings
        
        Matching strategy: Index-based alignment
        """
        cv_data = {
            'personal_info': {
                'name': None,
                'email': None,
                'location': None
            },
            'education': [],
            'experience': [],
            'skills': []
        }
        
        # Personal Information - take first valid entry
        if grouped_entities['Name']:
            names = self.deduplicate_by_longest(grouped_entities['Name'])
            # Prefer multi-word names (first + last)
            multi_word = [n for n in names if ' ' in n]
            cv_data['personal_info']['name'] = multi_word[0] if multi_word else names[0]
        
        if grouped_entities['Email Address']:
            valid_emails = [e for e in grouped_entities['Email Address'] 
                          if self.is_valid_email(e)]
            cv_data['personal_info']['email'] = valid_emails[0] if valid_emails else None
        
        if grouped_entities['Location']:
            locations = self.deduplicate_by_longest(grouped_entities['Location'])
            cv_data['personal_info']['location'] = ', '.join(locations[:2])
        
        # Education - index-based matching
        degrees = grouped_entities['Degree']
        institutions = grouped_entities['College Name']
        years = grouped_entities['Graduation Year']
        
        max_edu = max(len(degrees), len(institutions), len(years)) \
                  if (degrees or institutions or years) else 0
        
        temp_education = []
        for i in range(max_edu):
            entry = {}
            
            if i < len(degrees):
                entry['degree'] = degrees[i]
            
            if i < len(institutions):
                entry['institution'] = institutions[i]
            
            if i < len(years):
                entry['graduation_year'] = self.extract_year(years[i])
            
            if entry:  # Only add non-empty entries
                temp_education.append(entry)
        
        # Remove exact duplicates
        cv_data['education'] = self.remove_exact_duplicates(temp_education)
        
        # Experience - index-based matching
        positions = grouped_entities['Designation']
        companies = grouped_entities['Companies worked at']
        durations = grouped_entities['Years of Experience']
        
        max_exp = max(len(positions), len(companies)) \
                 if (positions or companies) else 0
        
        temp_experience = []
        for i in range(max_exp):
            entry = {}
            
            if i < len(positions):
                entry['position'] = positions[i]
            
            if i < len(companies):
                entry['company'] = companies[i]
            
            if i < len(durations):
                entry['duration'] = durations[i]
            
            if entry:
                temp_experience.append(entry)
        
        # Remove exact duplicates
        cv_data['experience'] = self.remove_exact_duplicates(temp_experience)
        
        # Skills - deduplicate only
        cv_data['skills'] = self.deduplicate_by_longest(grouped_entities['Skills'])
        
        return cv_data
    
    def process_entities(self, raw_entities: List[Dict]) -> Dict[str, Any]:
        """
        Main processing pipeline.
        
        Steps:
        1. Group entities by type with basic cleaning
        2. Structure into CV format
        3. Apply deduplication
        
        Returns: Structured CV data dictionary
        """
        # Step 1: Group and clean
        grouped = self.group_entities_by_type(raw_entities)
        
        # Step 2: Structure
        structured = self.structure_cv_data(grouped)
        
        return structured
    
    def to_json(self, cv_data: Dict[str, Any], indent: int = 2) -> str:
        """Convert structured data to JSON string"""
        return json.dumps(cv_data, indent=indent, ensure_ascii=False)
