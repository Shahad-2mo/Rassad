from typing import Dict, Any, List
from rules_loader import RulesLoader

class NLP_Scorer:
    def __init__(self, rules_loader: RulesLoader):
        self.rules = rules_loader
    
    def calculate_score(self, rule_results: Dict, record_id: int) -> Dict[str, Any]:
        """
        Calculate percentage of rules passed/violated
        """
        total_rules = rule_results['total_rules']
        passed_count = rule_results['passed_count']
        failed_count = rule_results['failed_count']
        
        # Calculate percentage of passed rules
        pass_percentage = round((passed_count / total_rules * 100), 2) if total_rules > 0 else 0
        
        # Calculate percentage of violated rules
        violation_percentage = round((failed_count / total_rules * 100), 2) if total_rules > 0 else 0
        
        # Determine rating based on violation percentage
        if violation_percentage <= 5:
            rating = 'excellent'
        elif violation_percentage <= 15:
            rating = 'good'
        elif violation_percentage <= 30:
            rating = 'fair'
        elif violation_percentage <= 50:
            rating = 'poor'
        else:
            rating = 'critical'
        
        return {
            'record_id': record_id,
            'total_rules': total_rules,
            'passed_count': passed_count,
            'failed_count': failed_count,
            'pass_percentage': pass_percentage,
            'violation_percentage': violation_percentage,
            'rating': rating,
            'failed_rules': {
                'hard_errors': [
                    {
                        'rule_id': err['rule_id'],
                        'message': err['message'],
                        'condition': err['condition']
                    }
                    for err in rule_results['hard_errors']
                ],
                'warnings': [
                    {
                        'rule_id': warn['rule_id'],
                        'message': warn['message'],
                        'condition': warn['condition']
                    }
                    for warn in rule_results['warnings']
                ]
            }
        }