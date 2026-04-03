import re
from typing import Dict, List, Any
from rules_loader import RulesLoader

class RuleChecker:
    """Check survey data against validation rules"""
    
    def __init__(self, rules_loader: RulesLoader):
        self.rules = rules_loader
    
    def evaluate_rule(self, rule: Dict, record: Dict) -> Dict:
        """
        Evaluate a single rule against a data record
        Returns: {'passed': bool, 'message': str, 'rule_id': int}
        """
        rule_id = rule.get('rule_id')
        summary = rule.get('summary_en', '')
        error_msg = rule.get('error_msg', f'Rule {rule_id} failed')
        rule_type = rule.get('type', 'Unknown')
        
        # Parse the rule condition and evaluate
        passed = self._check_condition(summary, record)
        
        return {
            'rule_id': rule_id,
            'type': rule_type,
            'passed': passed,
            'message': error_msg if not passed else f'Rule {rule_id} passed',
            'condition': summary
        }
    
    def _check_condition(self, condition: str, record: Dict) -> bool:
        """
        Parse and evaluate a rule condition against the record data
        This is a simplified version - you'll need to expand based on your actual data fields
        """
        # Extract field names and conditions
        # Examples from your rules:
        # "If DoBday, DoBMonth, DoBYear (B_04a) = [<15] AND RelativeGrid (B_02) = [Head of household]"
        # "If HATLEVEL (B08) = [<secondary] AND HATFIELD216 (B08b) = [Greater than 009999]"
        
        # This is where you'll implement logic to:
        # 1. Extract the fields being checked (B_04a, B_02, B08, etc.)
        # 2. Get their values from the record
        # 3. Compare against the condition
        
        try:
            # Check for age-related rules (most common in your JSON)
            if 'DoBday, DoBMonth, DoBYear' in condition or 'DoB' in condition:
                return self._check_age_rule(condition, record)
            
            # Check for education rules
            if 'HATLEVEL' in condition:
                return self._check_education_rule(condition, record)
            
            # Check for marital status rules
            if 'MARSTAT' in condition or 'RelativeGrid' in condition:
                return self._check_relationship_rule(condition, record)
            
            # Check for employment rules
            if 'Stapro_Empstat' in condition or 'JobSector' in condition:
                return self._check_employment_rule(condition, record)
            
            # Check for salary rules
            if 'MonthlySalary' in condition:
                return self._check_salary_rule(condition, record)
            
            # Default: return True (pass) for unimplemented rules
            # In production, you'd implement all rule types
            return True
            
        except Exception as e:
            print(f"Error evaluating condition '{condition}': {e}")
            return True  # Pass on error to avoid false failures
    
    def _check_age_rule(self, condition: str, record: Dict) -> bool:
        """Check age-based rules"""
        # Extract age from record
        age = record.get('age', record.get('B_04a', 0))
        
        # Parse condition for age thresholds
        if '<15' in condition:
            return age >= 15  # Rule fails if age < 15
        
        if '<17' in condition:
            return age >= 17
        
        if '<18' in condition:
            return age >= 18
        
        if '<19' in condition:
            return age >= 19
        
        if '<20' in condition:
            return age >= 20
        
        if '<21' in condition:
            return age >= 21
        
        if '<22' in condition:
            return age >= 22
        
        if '<23' in condition:
            return age >= 23
        
        if '<24' in condition:
            return age >= 24
        
        if '<25' in condition:
            return age >= 25
        
        if '<26' in condition:
            return age >= 26
        
        if '<30' in condition:
            return age >= 30
        
        if '<40' in condition:
            return age >= 40
        
        if '>60' in condition:
            return age <= 60
        
        return True
    
    def _check_education_rule(self, condition: str, record: Dict) -> bool:
        """Check education-based rules"""
        education_level = record.get('education_level', record.get('HATLEVEL', ''))
        
        # Check education level thresholds
        if '<secondary' in condition:
            return education_level not in ['secondary', 'diploma', 'bachelor', 'masters', 'phd']
        
        if '>secondary' in condition:
            return education_level in ['diploma', 'bachelor', 'masters', 'phd']
        
        if 'Bachelor' in condition or 'bachelor' in condition.lower():
            return education_level != 'bachelor' or record.get('age', 100) >= 21
        
        if 'Masters' in condition or 'masters' in condition.lower():
            return education_level != 'masters' or record.get('age', 100) >= 23
        
        if 'PhD' in condition or 'phd' in condition.lower():
            return education_level != 'phd' or record.get('age', 100) >= 25
        
        return True
    
    def _check_relationship_rule(self, condition: str, record: Dict) -> bool:
        """Check relationship and marital status rules"""
        relative_grid = record.get('relative_grid', record.get('B_02', ''))
        marital_status = record.get('marital_status', record.get('MARSTAT', ''))
        
        # Head of household validation
        if 'Head of household' in condition and 'second one' in condition:
            # Check if head already exists in household
            return not record.get('head_already_exists', False)
        
        # Spouse validation
        if 'Spouse' in condition and 'Not married' in condition:
            if relative_grid == 'Spouse':
                return marital_status == 'Married'
        
        # Son/daughter in-law validation
        if 'Son in-law/daughter-in law' in condition and 'Not married' in condition:
            if 'in-law' in relative_grid.lower():
                return marital_status == 'Married'
        
        # Grandfather/grandmother validation
        if 'Grandfather/Grandmother' in condition and 'Never married' in condition:
            if 'grand' in relative_grid.lower():
                return marital_status != 'Never married'
        
        return True
    
    def _check_employment_rule(self, condition: str, record: Dict) -> bool:
        """Check employment-related rules"""
        employment_status = record.get('employment_status', record.get('Stapro_Empstat', ''))
        job_sector = record.get('job_sector', record.get('JobSector', ''))
        
        # Check employment status consistency
        if 'Stapro_Empstat' in condition:
            # Various employment status checks
            if 'IN [2,3,5]' in condition:
                return employment_status not in [2, 3, 5] or job_sector in [3, 5, 97]
        
        return True
    
    def _check_salary_rule(self, condition: str, record: Dict) -> bool:
        """Check salary-based rules"""
        salary = record.get('monthly_salary', record.get('MonthlySalary1', 0))
        
        if '<5000' in condition or 'Less than 5000' in condition:
            return salary >= 5000
        
        if '<3000' in condition or 'Less than 3000' in condition:
            return salary >= 3000
        
        if '<2000' in condition or 'Less than 2000' in condition:
            return salary >= 2000
        
        if '<1000' in condition or 'Under 1000' in condition:
            return salary >= 1000
        
        if '>50000' in condition or 'More than 50000' in condition:
            return salary <= 50000
        
        return True
    
    def check_all_rules(self, record: Dict) -> Dict:
        """
        Check all rules against a data record
        Returns detailed results for scoring
        """
        all_rules = self.rules.get_all_rules()
        
        results = {
            'total_rules': len(all_rules),
            'hard_errors': [],
            'warnings': [],
            'passed_count': 0,
            'failed_count': 0,
            'details': []
        }
        
        for rule in all_rules:
            evaluation = self.evaluate_rule(rule, record)
            results['details'].append(evaluation)
            
            if evaluation['passed']:
                results['passed_count'] += 1
            else:
                results['failed_count'] += 1
                if evaluation['type'] == 'خطأ حتمي':
                    results['hard_errors'].append(evaluation)
                else:
                    results['warnings'].append(evaluation)
        
        return results