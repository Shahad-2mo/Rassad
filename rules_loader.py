import json
from typing import Dict, List, Any

class RulesLoader:
    """Load and manage validation rules from JSON file"""
    
    def __init__(self, rules_file_path: str):
        self.rules_file_path = rules_file_path
        self.rules = self.load_rules()
        self.hard_errors = []
        self.warnings = []
        self.separate_rules_by_type()
    
    def load_rules(self) -> List[Dict]:
        """Load rules from JSON file (returns a list, not dict)"""
        try:
            with open(self.rules_file_path, 'r', encoding='utf-8') as f:
                rules = json.load(f)
            print(f"✅ Loaded {len(rules)} rules from {self.rules_file_path}")
            return rules
        except FileNotFoundError:
            print(f"❌ Rules file not found: {self.rules_file_path}")
            return []
        except json.JSONDecodeError as e:
            print(f"❌ Error parsing JSON: {e}")
            return []
    
    def separate_rules_by_type(self):
        """Separate hard errors from warnings"""
        self.hard_errors = [r for r in self.rules if r.get('type') == 'خطأ حتمي']
        self.warnings = [r for r in self.rules if r.get('type') == 'تحذير']
        print(f"   - {len(self.hard_errors)} hard error rules")
        print(f"   - {len(self.warnings)} warning rules")
    
    def get_all_rules(self) -> List[Dict]:
        """Get all rules"""
        return self.rules
    
    def get_hard_errors(self) -> List[Dict]:
        """Get only hard error rules"""
        return self.hard_errors
    
    def get_warnings(self) -> List[Dict]:
        """Get only warning rules"""
        return self.warnings
    
    def get_rule_by_id(self, rule_id: int) -> Dict:
        """Get a specific rule by ID"""
        for rule in self.rules:
            if rule.get('rule_id') == rule_id:
                return rule
        return None